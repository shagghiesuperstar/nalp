"""NALP 3.0 link session. Two Macs, paired audio, volume 13, guard 768, +12 dB tx gain, no schedule
anchor. Carries real application messages (any bytes) both ways in the same session.
outbox.json next to this file: {"slots": even int, "messages": [hex, ...]}. Messages are cut into
chunks of up to 15 bytes; frame = seq, 8-slot ack map, chunk, 4-byte tag keyed by run and slot.
Selective-repeat ARQ: a chunk not confirmed 8 slots after an attempt is resent, at most 3 attempts.
result.json carries inbox (hex messages, in-order prefix) and the per-slot record.
Live conversation: outbox.json {"slots": n, "messages": [], "conversation": {...}} runs a conv.py agent on each
side. Each received message is given to the agent as it completes and its reply is queued for the next free
slot. The session ends early once both sides have closed and every chunk is confirmed."""
import sys, os, json, subprocess, hashlib, time, re, secrets, signal, types, tempfile, gc, threading, queue
from pathlib import Path
import struct
os.umask(0o077)
BASE=Path(__file__).resolve().parent
RX_TAIL=1.85
SLOTS=0           # set from outbox.json
SPAN=2.0          # seconds per slot

PIN768={"A":"f1937a98399ee4a6801f228fe4df97db8f2fdca20e5a724b9ba8450fc2b2e8e8",
        "B":"e07079944c0af753727fa058d520e91804069419943665f77b8a30ff6f106eff"}
PIN256={"A":"b42f8c946f945459fda320c0044727acc208bbc94962c8c4568fb46d4f534562",
        "B":"bce906f69a0de2ef7c60b27914c25042657113aa7467b85d5e1663a6a7bd34a3"}
PINCONV={'conv.py': '920c4a21e860618c80590911ec23ad76ff5851e21798cde1e621cec152377b3f',
         'nmn.py': '7d728a7d3a32bab056282a661ddb983fe7b3c1cc889bbbc22876b8f8a808cb7a',
         'nalp_hello.py': 'cc3c42ca1687ed1a14ef7b20e27f60035bd48e25429ef2e30d233e9fcb8030a1'}
LINGER=10         # slots a finished conversation keeps acking after the peer's last data frame
def need(x,msg):
    if not x:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()

def _mod(path,name):
    code=Path(path).read_bytes()
    m=types.ModuleType(name)
    m.__file__=str(path)
    exec(compile(code,m.__file__,"exec"),m.__dict__)
    return m

def load():
    c7=(BASE/"echo21.py").read_bytes()
    role=next((r for r,h in PIN768.items() if sha(c7)==h),None)
    need(role,"wrong Echo21 engine (768)")
    c2=(BASE/"echo21-256.py").read_bytes()
    need(sha(c2)==PIN256[role],"wrong Echo21 engine (256)")
    m=_mod(BASE/"echo21.py","local_echo768")
    n=_mod(BASE/"echo21-256.py","local_echo256")
    need(m.ROLE==role and n.ROLE==role,"role mismatch")
    need(m.CP==768 and n.CP==256,"guard constants")
    return m,n

def setup():
    need(sys.platform=="darwin" and os.geteuid()!=0,"local unprivileged Mac required")
    chip=subprocess.check_output(["/usr/sbin/sysctl","-n","machdep.cpu.brand_string"],text=True).strip()
    role={"Apple M5 Max":"A","Apple M4 Pro":"B"}.get(chip)
    need(role,"unrecognized endpoint")
    old={"A":"echo22A.nalp23","B":"echo22B.nalp23"}[role]
    d=Path("/private/tmp")/old
    need(d.is_dir() and not d.is_symlink() and d.stat().st_uid==os.geteuid() and
         d.stat().st_mode&0o077==0,"prior private Echo folder missing or unsafe")
    py=d/"env/bin/python"
    need(py.is_file() and os.access(py,os.X_OK),"prior Python environment unavailable")
    e768=(BASE/("echo30"+role+".py")).read_bytes()
    need(sha(e768)==PIN768[role],"guard 768 build differs")
    e256=(BASE/("echo26"+role+".py")).read_bytes()
    need(sha(e256)==PIN256[role],"guard 256 build differs")
    folder=Path(tempfile.mkdtemp(prefix="nalp23-",dir="/private/tmp"))
    (folder/"echo21.py").write_bytes(e768)
    (folder/"echo21-256.py").write_bytes(e256)
    (folder/"batch.py").write_bytes(Path(__file__).read_bytes())
    for f,h in PINCONV.items():
        code=(BASE/f).read_bytes()
        need(sha(code)==h,f+" differs from the pinned copy")
        (folder/f).write_bytes(code)
    print("KEEP LOCAL:",folder,flush=True)
    os.execv(str(py),[str(py),"-I",str(folder/"batch.py"),"ready"])

def save(name,data):
    with (BASE/name).open("x") as f:json.dump(data,f,separators=(",",":"),allow_nan=False)

def parse(token):
    need(re.fullmatch(r"[AB]-[0-9]{10}-[0-9a-f]{12}",token),"invalid READY")
    return token[0],int(token[2:12])

def schedule(local,peer,now):
    r,t=parse(local)
    q,u=parse(peer)
    need(r!=q and -3<=now-t<=240 and -3<=now-u<=240,"other role and fresh READY required")
    start=max(t,u)+60
    need(start-now>=12,"late start; no audio")
    return start,sha("|".join(sorted([local,peer])).encode())[:16]

def solve(q):
    v=int.from_bytes(q,"big")
    a,b,c=(v>>14)&127,(v>>7)&127,v&127
    return (a*b+c,(a+b)*c,a+b+c,a*a+b*c,max(a,b,c)-min(a,b,c),
            sorted([a,b,c])[1],a*b-c,(a*b+c)%97)[v>>21]

# ---- M4 reliable frame: selective-repeat ARQ over 14..22-byte frames ------------------------
# ---- NALP 3.0 link: selective-repeat ARQ carrying real application messages -------------------
SIZES=(8,10,12,14,16)                  # chunk bytes on the wire; frame = seq + ackmap + chunk + 4-byte tag
SHAPE={8:9,10:5,12:13,14:4,16:10}      # Echo shape per chunk size (10..13 OFDM symbols)
LEN={k:n+6 for n,k in SHAPE.items()}   # frame bytes per shape
DATA=15                                # application bytes per chunk (chunk = control byte + data, zero padded)
MAXCHUNKS=254
ATTEMPTS=3
CONV_ATTEMPTS=6                        # live conversation: a lost turn stalls everything, a duplicate costs one slot
RETRY_GAP=8                            # slots; the ack for slot s rides peer slots s+3 and s+5, both read by s+8
IDLE=255
DB=12                                  # fixed tx gain (run e347da31: best sustained level)
FLIP=0                                 # 0: Mac A owns even slots

def chunks(messages):
    """Each message becomes 1+ chunks: control byte (bit 7 = more follows, low 4 bits = data length) + data."""
    out=[]
    for msg in messages:
        need(len(msg)>0,"empty message")
        parts=[msg[i:i+DATA] for i in range(0,len(msg),DATA)]
        for j,part in enumerate(parts):
            body=bytes([(0x80 if j+1<len(parts) else 0)|len(part)])+part
            size=next(n for n in SIZES if n>=len(body))
            out.append(body+bytes(size-len(body)))
    need(len(out)<=MAXCHUNKS,"too many chunks for one session")
    return out

def reassemble(got):
    """In-order prefix only: stop at the first missing chunk. Returns (messages, next_missing_seq)."""
    msgs=[];cur=b"";k=0
    while k in got:
        c=got[k];n=c[0]&0x0f
        if n>len(c)-1 or c[0]&0x70 or any(c[1+n:]):return msgs,k
        cur+=c[1:1+n]
        if not c[0]&0x80:
            msgs.append(cur);cur=b""
        k+=1
    return msgs,k

def frame(run,slot,seq,ack,chunk):
    body=bytes([seq,ack])+chunk
    return body+hashlib.sha256(b"l1"+bytes.fromhex(run)+struct.pack(">H",slot)+body).digest()[:4]

def listener(m,run,slot,x):
    class Reader(m.Listen):
        def expect(self,k):return k in LEN
        def received(self,k,p,mask):
            if len(p)!=LEN[k] or p!=frame(run,slot,p[0],p[1],p[2:-4]):
                self.invalid+=1
                return
            self.values=(p[0],p[1],p[2:-4],k)
    obj=Reader(slot,x)
    obj.diag.pop("shape",None)
    return obj

def agent_for(spec,role):
    """The conversation agent for this side, from the pinned conv.py next to this file."""
    for f,h in PINCONV.items():need(sha((BASE/f).read_bytes())==h,f+" differs from the pinned copy")
    sys.path.insert(0,str(BASE))
    import conv
    return conv.agent(spec,role)

class Round:
    def __init__(self,m,n,run,messages=(),agent=None):
        self.m,self.run=m,run
        self.role=m.ROLE
        self.parity=(0 if self.role=="A" else 1)^FLIP
        self.out=[];self.n=0           # own chunks; grows during a live conversation
        self.sent={}                   # own slot -> seq
        self.att=[];self.last=[]
        self.acked=[]                  # peer slot whose ack map confirmed chunk k
        self.heard=set()               # peer slots decoded with a valid tag
        self.got={}                    # peer seq -> chunk
        self.log=[]
        self.lock=threading.Lock()
        self.agent=agent
        self.attempts=CONV_ATTEMPTS if agent else ATTEMPTS
        self.queued=[]                 # per own message: [first chunk, chunk count, slot it was queued in]
        self.fed=[]                    # slot in which each peer message was completed and given to the agent
        self.last_data=-1              # last peer slot that carried a chunk
        for x in messages:self.push(x,0)
        first=agent.start() if agent else None
        if first:self.push(first,0)
    def push(self,msg,slot):
        c=chunks([msg])
        need(self.n+len(c)<=MAXCHUNKS,"too many chunks for one session")
        self.queued.append([self.n,len(c),slot])
        self.out+=c;self.att+=[0]*len(c);self.last+=[None]*len(c);self.acked+=[None]*len(c)
        self.n=len(self.out)
    def finished(self,i):
        with self.lock:
            return bool(self.agent and self.agent.done() and None not in self.acked and i-self.last_data>=LINGER)
    def pick(self,i):
        for k in range(self.n):
            if self.acked[k] is None and 0<self.att[k]<self.attempts and i-self.last[k]>=RETRY_GAP:return k
        for k in range(self.n):
            if not self.att[k]:return k
        return IDLE
    def tx(self,i):
        need(i%2==self.parity and i not in self.sent,"slot conflict")
        with self.lock:
            k=self.pick(i)
            ack=sum(1<<b for b in range(8) if i-1-2*b in self.heard)
            attempt=0
            if k!=IDLE:
                self.att[k]+=1
                self.last[k]=i
                attempt=self.att[k]
            self.sent[i]=k
        chunk=self.out[k] if k!=IDLE else bytes(8)
        kind=SHAPE[len(chunk)]
        p=frame(self.run,i,k,ack,chunk)
        need(len(p)==LEN[kind],"payload length")
        y=self.m.modulate(kind,p,True)*10**(DB/20)
        need(float(abs(y).max())<.90,"PCM ceiling")
        self.log.append(dict(slot=i,tx=True,seq=k,attempt=attempt,ack=ack,bytes=len(chunk),shape=kind,db=DB,
                             ms=round(1000*len(y)/self.m.FS,1)))
        return y.astype("float32")
    def rx(self,i,x):
        need(i%2!=self.parity,"own slot")
        o=listener(self.m,self.run,i,x)
        row=dict(o.diag)
        row.update(tx=False,exact=False)
        if o.values:
            seq,ack,chunk,kind=o.values
            ok=(seq==IDLE and chunk==bytes(8)) or seq<MAXCHUNKS
            row.update(exact=bool(ok),seq=seq,ack=ack,bytes=len(chunk),shape=kind)
            if ok:
                with self.lock:
                    self.heard.add(i)
                    for b in range(8):
                        k=self.sent.get(i-1-2*b,IDLE)
                        if ack>>b&1 and k!=IDLE and self.acked[k] is None:self.acked[k]=i
                    if seq!=IDLE:self.last_data=i
                    if seq!=IDLE and seq not in self.got:
                        self.got[seq]=chunk
                        row["first"]=True
                        msgs=reassemble(self.got)[0] if self.agent else []
                        while len(self.fed)<len(msgs):
                            self.fed.append(i)
                            reply=self.agent.on_message(msgs[len(self.fed)-1])
                            if reply:self.push(reply,i)
        self.log.append(row)
        return row
    def summary(self):
        log=list(self.log)
        rows=[z for z in log if not z["tx"]]
        with self.lock:
            att=list(self.att)
            acked=list(self.acked)
            got=dict(self.got)
        msgs,nxt=reassemble(got)
        conv={}
        if self.agent:
            with self.lock:
                rep=self.agent.report()
                for s,(k0,c,q) in zip(rep["sent"],self.queued):
                    a=acked[k0:k0+c]
                    s.update(queued_slot=q,chunks=c,attempts=sum(att[k0:k0+c]),t=None if None in a else max(a))
                for h,slot in zip(rep["heard"],self.fed):h["slot"]=slot
            conv=dict(conversation=rep)
        return dict(conv,role=self.role,run=self.run,tx=len(log)-len(rows),rx=len(rows),
                    rx_frames_exact=sum(1 for z in rows if z["exact"]),
                    chunks_out=self.n,chunks_confirmed=sum(1 for a in acked if a is not None),
                    chunks_in=len(got),inbox=[x.hex() for x in msgs],inbox_stopped_at=nxt,
                    attempts=sum(att),retransmits=sum(max(0,a-1) for a in att),
                    unsent=sum(1 for a in att if not a),
                    gave_up=sum(1 for a,c in zip(att,acked) if a>=self.attempts and c is None),
                    header_misses=sum(z["header_misses"] for z in rows),
                    fec_misses=sum(z["fec_misses"] for z in rows),
                    rejected=sum(z["invalid"] for z in rows))

def guards(m,sd):
    route,devices,vol=m.guards(sd)
    need(vol==13,"keep both at the previous 13 percent; no automatic setting changes")
    return route,devices

def batch(m,n,sd,peer):
    local=(BASE/"ticket").read_text().strip()
    need(parse(local)[0]==m.ROLE,"role mismatch")
    target,run=schedule(local,peer,time.time())
    route,devices=guards(m,sd)
    need(not m.stopping() and time.time()<target-9,"cancelled or late")
    global SLOTS
    box=json.loads((BASE/"outbox.json").read_text())
    SLOTS=int(box["slots"])
    need(SLOTS%2==0 and 8<=SLOTS<=260,"slots out of range")   # 260 = longest session proved on hardware
    m.TOTAL=m.FS*(int(SLOTS*SPAN)+60)
    a=m.Audio()
    spec=box.get("conversation")
    need(not (spec and box["messages"]),"a live conversation carries no fixed messages")
    r=Round(m,n,run,[bytes.fromhex(x) for x in box["messages"]],agent_for(spec,m.ROLE) if spec else None)
    need(2*r.n<=SLOTS,"session too short for the outbox")
    p=m.Panel()
    status=dict(state="INCOMPLETE",hearing="NOT_ASSESSED",start=target,system_percent=13,
                test="link-session",guard="768",levels=[DB],detector_hops=240,anchor="OFF",flip=FLIP,
                sizes=list(SIZES),attempts=r.attempts,retry_gap=RETRY_GAP,span_s=SPAN,
                rx_tail_ms=round(RX_TAIL*1000),slots=SLOTS)
    monitor=None
    peak=0.
    tim=[]
    rq=queue.Queue()
    dq=queue.Queue()
    def worker():
        while True:
            job=rq.get()
            if job is None: return
            j,win=job
            t1=time.time()
            try:
                row=r.rx(j,win)
                row["decode_ms"]=round(1000*(time.time()-t1))
                dq.put((j,row,None,time.time()-t1))
            except Exception as exc:
                dq.put((j,None,repr(exc)[:120],time.time()-t1))
    th=threading.Thread(target=worker,daemon=True)
    th.start()
    def show(message):
        print(message,flush=True)
        p.show("NALP 3.0 LINK / Mac "+m.ROLE+"\n"+message+"\nMic and speakers. Stop BOTH if heard or uncomfortable.",seconds=int(SLOTS*SPAN)+120)
    try:
        with (BASE/"started").open("x"):pass
        show("Starts automatically at "+time.strftime("%H:%M:%S",time.localtime(target))+
             f". {int(SLOTS*SPAN)} s, {r.n} chunks to send. Stop to cancel.")
        while time.time()<target-5:
            p.poll()
            time.sleep(.09)
        gc.disable()
        cfg=sd.CoreAudioSettings(change_device_parameters=False,fail_if_conversion_required=True)
        route.check()
        need(m.read_level(m.volume_job())==13,"output level changed")
        with sd.Stream(device=devices,channels=(1,2),samplerate=m.FS,blocksize=1024,
                       latency="high",dtype="float32",extra_settings=(cfg,cfg),callback=a.callback) as stream:
            offset=round((target-time.time())*m.FS)+a.pos
            origin=time.time()-offset/m.FS
            status["io_ms"]=[round(v*1000,2) for v in stream.latency]
            status["origin_unix"]=round(origin,3)
            need(stream.samplerate==m.FS and 1.2*m.FS<offset<8*m.FS,"clock or audio startup out of range")
            dumped=[]
            start=last=time.monotonic()
            i=checked=0
            peak=0.
            queued=False
            while i<SLOTS and not r.finished(i):
                p.poll()
                route.check()
                now=time.monotonic()
                need(stream.active and not a.failed and now-start<SLOTS*SPAN+12,"buffer, stream or time failure")
                k=a.pos
                if k>checked:
                    peak=max(peak,float(abs(a.window(checked,k)).max()))
                    need(peak<.90,"high mic peak")
                    checked=k
                if monitor is None and now-last>=1.5:
                    monitor=m.volume_job()
                    last=now
                if monitor is not None:
                    if monitor.poll() is not None:
                        data=monitor.stdout.read().decode("ascii","replace").strip()
                        monitor.stdout.close()
                        need(monitor.returncode==0 and data.isdigit(),"cannot read output volume")
                        need(int(data)==13,"volume changed")
                        monitor=None
                    else:
                        need(now-last<3.0,"volume guard failed")
                while True:
                    try: j,row,err,rms=dq.get_nowait()
                    except queue.Empty: break
                    if err:
                        status.setdefault("rx_err",[]).append(err)
                        continue
                pos=offset+round(SPAN*i*m.FS)
                if i%2==r.parity:
                    if not queued:
                        # A slot reached too late is left silent: to the peer it is one lost frame, and ARQ covers it.
                        t0=None
                        if a.pos+round(.08*m.FS)<pos+round(.45*m.FS):
                            y=r.tx(i)
                            t0=max(pos,a.pos+round(.08*m.FS))
                            if t0<pos+round(.60*m.FS):
                                a.tx[t0:t0+len(y)]=y
                                if t0!=pos:
                                    status["late_tx"]=status.get("late_tx",0)+1
                            else:
                                t0=None
                        if t0 is None:
                            status["skipped_tx"]=status.get("skipped_tx",0)+1
                        tim.append([i,"tx" if t0 is not None else "skip",round((time.time()-origin)*1000),round(1000*(a.pos-offset)/m.FS),
                                    round(1000*(t0-pos)/m.FS) if t0 is not None else round(1000*(a.pos-pos)/m.FS)])
                        queued=True
                    if k>=pos+m.FS:
                        queued=False
                        i+=1
                elif k>=pos+round(RX_TAIL*m.FS):
                    win=a.window(pos-round(.60*m.FS),pos+round(RX_TAIL*m.FS))
                    rq.put((i,win))
                    tim.append([i,"rx",round((time.time()-origin)*1000),round(1000*(a.pos-offset)/m.FS),rq.qsize()])
                    i+=1
                if i and i%24==0 and status.get("shown")!=i:
                    status["shown"]=i
                    s=r.summary()
                    print(f"{i}/{SLOTS} slots. chunks in {s['chunks_in']}, confirmed {s['chunks_confirmed']}/{s['chunks_out']}, resends {s['retransmits']}.",flush=True)
                time.sleep(.025)
            a.halt=True
            p.poll()
            need(not a.failed,"buffer failure")
            status.update(state="MEASURED",mic_peak=round(peak,5),slots_used=i)
    except (Exception,KeyboardInterrupt) as exc:
        status.update(state="STOPPED",reason=str(exc)[:120] or type(exc).__name__)
    finally:
        gc.enable()
        a.halt=True
        a.rx.fill(0)
        p.close()
        if monitor is not None:
            if monitor.poll() is None:monitor.kill()
            monitor.communicate(timeout=2)
        rq.put(None)
        th.join(timeout=4)
        status.update(r.summary(),timing=tim[:600],engine="echo30"+m.ROLE,engine256="echo26"+m.ROLE,
                      flags=a.flags,flag_bits=a.flag_bits,
                      flag_pos=[[p,k] for p,k in a.flag_pos[:24]],mic_peak=round(peak,5))
        status.pop("shown",None)
        save("result.json",dict(**status,events=r.log))
        print(json.dumps(status,separators=(",",":")),flush=True)
    return 0 if status["state"]=="MEASURED" else 1

def main():
    cmd=sys.argv[1:]
    if cmd==["setup"]:setup()
    if cmd==["stop"]:
        (BASE/"stop").touch()
        return 0
    m,n=load()
    if cmd==["check"]:
        m.check()
        return 0
    import sounddevice as sd
    if cmd==["ready"]:
        guards(m,sd)
        ticket=f"{m.ROLE}-{int(time.time())}-{secrets.token_hex(6)}"
        with (BASE/"ticket").open("x") as f:f.write(ticket)
        print("LAB22 READY",ticket)
        print("LOCAL ENGINE:",sys.executable,str(BASE/"batch.py"))
        return 0
    need(len(cmd)==2 and cmd[0]=="run","setup | run PEER_TICKET | stop")
    def cancel(*args):raise m.Cancelled("operator stop")
    signal.signal(signal.SIGTERM,cancel)
    return batch(m,n,sd,cmd[1])

if __name__=="__main__":
    try:sys.exit(main())
    except Exception as exc:sys.exit("BLOCKED: "+str(exc)[:180])
