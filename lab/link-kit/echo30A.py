"""NALP Echo 2.1. Two public random test codes only. No pairing or agent payload."""

import hashlib
import json
import math
import os
from pathlib import Path
import platform
import secrets
import signal
import subprocess
import sys
import tempfile
import struct
import time


ROLE = "A"
HERE = Path(__file__).resolve().parent
CMD = sys.argv[1:] if __name__ == "__main__" else []
SECONDS = 78
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")

def require(condition, label):
    if not condition:
        raise ValueError(label)

def digest(x):
    return hashlib.sha256(x).digest()

def put(label, value):
    path = HERE / (label + ".tmp-" + secrets.token_hex(6))
    with path.open("x", encoding="ascii") as f:
        json.dump(value, f, ensure_ascii=True, separators=(",", ":"))
    os.replace(path, HERE / label)

def get(label):
    try:
        with (HERE / label).open(encoding="ascii") as f:
            return json.loads(f.read(3072))
    except FileNotFoundError:
        return {}


def locked(minor):
    """Wheel hashes for regular, non-free-threaded ARM64 macOS CPython."""
    require(9<=minor<=14, "unsupported Python")
    wheels = [
        "reedsolo==1.7.0 --hash=sha256:2b6a3e402a1ee3e1eea3f932f81e6c0b7bbc615588074dca1dbbcdeb055002bd",
        "sounddevice==0.5.6 --hash=sha256:e3aef00ad8b1d1740eb66d9a7671eab88a4d2b8fa4ab33498d742e63b65c309c",
        {
            9:"cffi==2.0.0 --hash=sha256:de8dad4425a6ca6e4e5e297b27b5c824ecc7581910bf9aee86cb6835e6812aa7",
            10:"cffi==2.1.1 --hash=sha256:ca82be1a1d406ecfe1d25dc16cb33488e5a16bf4438c9fb590484ea29d92478b",
            11:"cffi==2.1.1 --hash=sha256:398aff33cee2767e3e781d2554c54bd0dff386bb437581e0d8011fde1a942ec1",
            12:"cffi==2.1.1 --hash=sha256:f81b3b8f3d4e343550fa4baa0e479bba9f2d29ce9c2e9b51d1ce1718d7442fcf",
            13:"cffi==2.1.1 --hash=sha256:19ee6127ee34de7d83ce3d371ebc5ed91addbdcc39f9ab15ce4eb35a4e534971",
            14:"cffi==2.1.1 --hash=sha256:661c298b4821edebead0c91edd2b00374d67ad7c5a1f7a91d4442633b79d6a72",
        }[minor],
        {
            9:"numpy==2.0.2 --hash=sha256:2b2955fa6f11907cf7a70dab0d0755159bca87755e831e47932367fc8f2f2d0b",
            10:"numpy==2.2.6 --hash=sha256:37e990a01ae6ec7fe7fa1c26c55ecb672dd98b19c3d0e1d1f326fa13cb38d163",
            11:"numpy==2.4.6 --hash=sha256:4cfe66903cc32a9921a6733d96b19bb6abf310397581bbad89c228f5abaf0ee8",
            12:"numpy==2.5.5 --hash=sha256:a3856a97e48ed8371c680fb04120b99fbcc29f2076ebe6dc3deb34f77947c5ca",
            13:"numpy==2.5.5 --hash=sha256:e0cf407a83118faf0463ade48a4533982f1737c7c58aac29e08855f7d9ad2977",
            14:"numpy==2.5.5 --hash=sha256:229743571f901a082f031f511dc4f926b4b4a714075d98b1ff2af62d836365ac",
        }[minor],
        {
            9:"pycparser==2.23 --hash=sha256:e5c6e8d3fbad53479cab09ac03729e0a9faf2bee3db8208a550daf5af81a5934",
            10:"pycparser==3.11 --hash=sha256:51d5a8ba2be0bbe440b99d2112604c95bbbc3c2748a64260186c541e1729cd80",
            11:"pycparser==3.12 --hash=sha256:a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e",
        }[min(minor,11)],
    ]
    return "\n".join(wheels)+"\n"

def local_mac():
    import sysconfig
    require(sys.platform=="darwin" and platform.machine()=="arm64" and os.geteuid()!=0,
            "use an unprivileged local native Apple Silicon Mac terminal")
    require(not sysconfig.get_config_var("Py_GIL_DISABLED"), "standard CPython required")
    require(HERE.stat().st_uid == os.geteuid() and not (HERE.stat().st_mode & 0o077),
            "extract into a new private directory")
    require(sys.implementation.name=="cpython" and (3,9,2) <= sys.version_info[:3] < (3,15,0),
            "native CPython 3.9.2 through 3.14 required; prefer 3.11-3.14")

def prepare():
    import venv
    local_mac()
    p = HERE/"env"
    require(not p.exists(), "use a fresh private directory, not an existing environment")
    print("Preparing isolated, hash-locked environment. No audio.", flush=True)
    lock = HERE / "wheel-lock.txt"
    with lock.open("x", encoding="ascii") as f:
        f.write(locked(sys.version_info.minor))
    venv.create(p, with_pip=True, symlinks=True)
    py = str(p/"bin"/"python")
    env = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", HOME=str(HERE), PIP_CONFIG_FILE=os.devnull)
    pip = [py,"-I","-m","pip","--isolated","--disable-pip-version-check","--no-input"]
    subprocess.run(pip + ["install","-q","--no-cache-dir","--index-url","https://pypi.org/simple",
                   "--only-binary=:all:","--require-hashes","--no-deps","--timeout","30",
                   "--retries","1","-r",str(lock)], env=env, check=True, timeout=150)
    subprocess.run(pip+["check"], env=env, check=True, timeout=25)

    put("prepared", {"build":digest((HERE/"echo21.py").read_bytes()).hex()})
    print("PREPARED", ROLE, HERE, flush=True)


if __name__=="__main__":
    os.umask(0o077)
    try:
        require(CMD in (["prepare"],["check"],["preflight"],["probe"],["stop"]),"prepare | check | preflight | probe | stop")
        if CMD==["prepare"]:
            if not (HERE/"prepared").exists():prepare()
            py=str(HERE/"env"/"bin"/"python")
            os.execv(py,[py,"-I",str(HERE/"echo21.py"),"probe"])
        if CMD==["stop"]:
            put("stop",{"stop":True})
            sys.exit(0)
        if CMD!=["check"]:
            local_mac()
            require(Path(sys.prefix).resolve()==(HERE/"env").resolve() and
                    get("prepared").get("build")==digest(Path(__file__).read_bytes()).hex(),"use verified env and build")
    except Exception as exc:
        sys.exit("BLOCKED: "+str(exc))

import numpy as np

from reedsolo import RSCodec, ReedSolomonError

# Air interface. All timings are in samples except explicitly named seconds/ms.
FS, HOP, N, CP = 48000, 256, 1024, 768
SYM, PRE, TAIL = N+CP, 1536, 256
DF = FS/N
BINS = np.arange(394,426)
PILOT = np.arange(1,32,4)
DATA = np.delete(np.arange(32), PILOT)
ALL = (1<<24)-1
LEVEL = .105
TONE_H, TONE_S = 386, 388
TONELEN = 4096
TAG = 12
ECC = {n:RSCodec(n) for n in (8,16)}

def nbytes(i, trial):
    # Legacy length table only. Echo sends 3, 0 or 1, no keys or authentication.
    return (42,53,15 if trial else 19,12 if trial else 16,20,16,40,36,
            12,14,22 if trial else 14,12,12,18,18)[i]

def fast_allowed(i):
    return i in (3,4,5,8,9,10,11,12,13,14)

def lanes(mask):
    if not mask:
        return DATA
    return DATA[np.array([(mask>>i)&1 for i in range(24)],bool)]

def layout(i, trial, mask):
    require(0<=i<=14 and 0<=mask<=ALL and (not mask or fast_allowed(i)), "invalid rate")
    n = nbytes(i,trial)
    parity = 8 if mask else 16
    nd = len(lanes(mask))
    require(nd>=16, "not enough lanes")
    ns = math.ceil(8*(n+parity)/((2 if mask else 1)*nd))
    return n,parity,ns

def pn(n, label):
    return np.unpackbits(np.frombuffer(hashlib.shake_256(label).digest((n+7)//8),np.uint8))[:n]

def signbits(v):
    return 1.-2.*v.astype(float)

def qpsk(bits):
    z = signbits(bits)
    return (z[...,::2]+1j*z[...,1::2]) / math.sqrt(2.)

# Differential Hadamard row = 4-bit stage ID and 1 rate bit. No serial header.
ORDER = np.array([11,6,16,31,0,22,2,14,18,10,7,23,26,12,19,3,
                  25,4,21,29,9,5,24,13,28,8,1,17,27,20,30,15])
WALSH = np.array([[(-1.)**(bin(i & j).count("1")) for j in ORDER] for i in range(32)])
TRAIN = qpsk(pn(64,b"duet-training"))
PVAL = qpsk(pn(64*16,b"duet-pilots").reshape(-1,16))
T = np.arange(PRE)/FS
CHIRP = np.exp(2j*np.pi*DF*(394*T + .5*31*T*T*FS/PRE))*np.sqrt(np.hanning(PRE))
CH_NORM = np.sum(CHIRP.real**2)
PREAMBLE = CHIRP.real * math.sqrt(PRE/CH_NORM)

def gate(x):
    # Smooth digital band edges. Physical output and by-products still need measurement.
    L = 1 << (len(x)+2047).bit_length()
    f = np.fft.rfftfreq(L,1/FS)
    g = np.clip(np.minimum((f-18315)/110, (20000-f)/66),0,1)
    X = np.fft.rfft(np.pad(x,(768,0)),n=L)
    y = np.fft.irfft(X*(.5-.5*np.cos(np.pi*g)), n=L)[768:768+len(x)]
    edge = np.sin(np.linspace(0,np.pi/2,224))**2
    y[:224] *= edge
    y[-224:] *= edge[::-1]
    return y * (LEVEL/max(.1,np.max(np.abs(y))))

def modulate(i, p, trial, mask=0):
    n,parity,ns = layout(i,trial,mask)
    require(len(p) == n, "wrong stage length")
    band = lanes(mask)
    bps = 2 if mask else 1
    row = i + (16 if mask else 0)
    coded = ECC[parity].encode(p)
    b = np.unpackbits(np.frombuffer(coded,np.uint8))
    bits = pn(ns*len(band)*bps,b"whiten"+bytes([row]))
    bits[:len(b)] ^= b
    # Keep a faded carrier confined to a few RS bytes, not a new byte
    # every OFDM symbol. Adjacent weak carriers share byte boundaries.
    bits = bits.reshape(len(band),ns,bps).transpose(1,0,2).reshape(ns,-1)
    z = np.zeros((ns+2,N//2+1),complex)
    z[0,BINS] = TRAIN
    z[1,BINS] = TRAIN * WALSH[row]
    z[2:,BINS[PILOT]] = PVAL[:ns]
    z[2:,BINS[band]] = qpsk(bits) if mask else signbits(bits)
    w = np.fft.irfft(z,n=N,axis=1) * (N/8)
    w = np.concatenate([w[:,-CP:],w],axis=1)
    return gate(np.concatenate([PREAMBLE,w.ravel(),np.zeros(TAIL)]))


def spectra(x,ns):
    # Start inside the cyclic prefix so modest clock offset remains tolerable.
    pos = PRE+CP-56
    y = np.lib.stride_tricks.sliding_window_view(x,N)[pos:pos+ns*SYM:SYM]
    return np.fft.rfft(y,n=N,axis=1)[:,BINS]

def identify(x):
    y,u = spectra(x,2)
    a = y*np.conj(TRAIN)
    b = u*np.conj(TRAIN)
    corr = b*np.conj(a)
    floor = max(float(np.median(np.abs(corr)))*.18,1.e-17)
    v = corr / (np.abs(corr)+floor)
    score = np.abs(WALSH@v) / (np.sum(np.abs(v))+1.e-15)
    ix = int(np.argmax(score))
    if score[ix]<.57 or ix%16>14 or (ix>=16 and not fast_allowed(ix%16)):
        return None
    b *= WALSH[ix]
    b *= np.exp(-1j*np.angle(np.sum(b*np.conj(a))))
    H = .5*(a+b)
    err = np.abs(a-b)**2*.25
    snr = np.abs(H)**2 / (.5*err + .5*np.median(err)+1.e-18)
    ok = snr[DATA] > 24.
    mask = sum(1<<j for j,f in enumerate(ok) if f)
    if int(ok.sum())<16 or int(np.sum(snr[PILOT]>10))<4:
        mask = 0
    return ix%16, ix>=16, H, snr, mask

def decode_wave(x, info, trial, mask):
    i,fast,H,snr,_ = info
    if not fast:
        mask = 0
    if fast and (not mask or bin(mask).count("1")<16):
        return None
    n,parity,ns = layout(i,trial,mask)
    Y = spectra(x,ns+2)[2:]
    if len(Y)!=ns:
        return None
    # Robust common phase and residual linear phase from the eight pilots.
    G = Y*np.conj(H)/(np.abs(H)**2 + 1.e-18)
    r = G[:,PILOT]*np.conj(PVAL[:ns])
    w = np.clip(snr[PILOT],.05,30.)
    center = np.average(PILOT,weights=w)
    k = PILOT - center
    phi = np.angle((r*w).sum(axis=1))
    d = np.angle(r*np.exp(-1j*phi[:,None]))
    slope = np.sum(d*(w*k),axis=1)/np.sum(w*k*k)
    band = lanes(mask)
    q = G[:,band]*np.exp(-1j*(phi[:,None]+slope[:,None]*(band-center)))
    raw = np.stack((q.real,q.imag),axis=2) if fast else q.real[:,:,None]
    raw = raw.transpose(1,0,2)
    bits = raw.ravel()<0
    nb = (n+parity)*8
    coded = np.packbits(bits[:nb]^pn(nb,b"whiten"+bytes([i+16*fast]))).tobytes()
    # Confidence-guided erasure retries are local. They do not bypass the
    # transcript tag, and cannot authorize a turn on their own.
    margin=np.abs(raw)*np.minimum(snr[band,None,None],1000.)
    confidence=margin.ravel()[:nb].reshape(-1,8).min(axis=1)
    order=np.argsort(confidence).tolist()
    for count in (0,parity//2,parity-2):
        try:
            return bytes(ECC[parity].decode(coded,erase_pos=order[:count])[0])
        except (ReedSolomonError,IndexError,ValueError,ZeroDivisionError):
            pass
    return None



# Matched filtering uses in-band energy only. Each endpoint retains <1 second of PCM.
FIR_N = 513
LAG = (FIR_N-1)//2
q = np.arange(-LAG,LAG+1)
low,high = 18340/FS,20070/FS
BPF = (2*high*np.sinc(2*high*q) - 2*low*np.sinc(2*low*q))*np.hanning(FIR_N)
WINDOW = PRE+3*HOP
FFT_MATCH = 4096
MATCH = np.fft.fft(np.conj(CHIRP[::-1]),FFT_MATCH)
CAPACITY = 240*HOP
ALIGN = sorted(range(-512,513,8), key=abs)
ALIGN_PAD = 512

class Detector:
    def __init__(self):
        self.storage = np.zeros(CAPACITY*2)
        self.pos = 0
        self.history = np.zeros(FIR_N-1)
        self.ignore = 0
        self.reset()

    def reset(self):
        self.start = self.info = None
        self.shift = 0

    def tail(self,n):
        p = self.pos % CAPACITY + CAPACITY
        return self.storage[p-n:p]

    def feed(self,mic):
        combined = np.concatenate((self.history,mic))
        self.history = combined[HOP:].copy()
        block = np.convolve(combined,BPF,"valid")
        p = self.pos%CAPACITY
        # CAPACITY must be a whole number of hops for double-mapped writes.
        self.storage[p:p+HOP] = block
        self.storage[p+CAPACITY:p+CAPACITY+HOP] = block
        self.pos += HOP

    def push(self,mic,radio,block_sync):
        self.feed(mic)
        if block_sync:
            self.ignore = self.pos + int(.045*FS)
            self.reset()
            return
        if self.start is None:
            if self.pos < self.ignore+PRE+HOP:
                return
            s = self.tail(WINDOW)
            z = np.fft.ifft(np.fft.fft(s,FFT_MATCH)*MATCH)[PRE-1:WINDOW]
            e = np.concatenate(([0.],np.cumsum(s*s)))
            score = np.abs(z)/np.sqrt((e[PRE:]-e[:-PRE])*CH_NORM + 1.e-18)
            j = int(np.argmax(score))
            if j>len(score)-HOP or score[j]<.42:
                return
            base = self.pos-WINDOW+j
            if base < self.ignore:
                return
            self.start=base
        age = self.pos-self.start
        if age>CAPACITY-HOP:
            self.reset()
            return
        if age < PRE+2*SYM+ALIGN_PAD:
            return
        buff = self.tail(age)
        if self.info is None:
            for d in ALIGN:
                n = age-d
                if n < PRE+2*SYM or n > CAPACITY-HOP:
                    continue
                x = buff if not d else self.tail(n)
                inf = identify(x)
                if inf is None:
                    continue
                kk,ff = inf[:2]
                if (ff and not radio.s.rx_mask) or not radio.expect(kk):
                    continue
                self.info = inf
                self.shift = d
                break
            if self.info is None:
                radio.bad_headers += 1
                self.reset()
                return
            k,f = self.info[:2]
            used = radio.s.rx_mask if f else 0
            self.required = PRE + SYM*(2+layout(k,radio.s.trial,used)[2])
            if radio.header(k):
                self.reset()
                self.ignore = self.pos + TONELEN
                return
        if age < self.required+ALIGN_PAD:
            return
        k = self.info[0]
        tally = {}
        for d in [self.shift]+[z for z in ALIGN if z != self.shift]:
            n = age-d
            if n < self.required or n > CAPACITY-HOP:
                continue
            x = buff if not d else self.tail(n)
            inf = self.info if d == self.shift else identify(x)
            if inf is None or inf[0] != k or inf[1] != self.info[1]:
                continue
            p = decode_wave(x,inf,radio.s.trial,radio.s.rx_mask)
            if p is None:
                continue
            tally[p] = tally.get(p,0)+1
        done = False
        for p,_n in sorted(tally.items(), key=lambda kv:-kv[1]):
            try:
                radio.received(k,p,self.info[4])
            except (ValueError,IndexError):
                continue
            if getattr(radio,"values",None):
                done = True
                break
        self.ignore = self.pos
        self.reset()
        if not done:
            radio.bad_fec += 1



class Cancelled(Exception):
    pass

def stopping():
    return (HERE/"stop").exists()

class Panel:
    def __init__(self):
        self.job=None
        self.action=None

    def close(self):
        if self.job is not None:
            job,self.job=self.job,None
            if job.poll() is None:
                job.terminate()
                try:
                    job.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    job.kill()
                    job.wait(timeout=1)
            job.stdout.close()

    def show(self,message,action=None,seconds=110):
        if self.job is not None:self.poll()
        self.close()
        self.action=action
        buttons='{"Stop", "'+action+'"}' if action else '{"Stop"}'
        # Only local literal strings and the numeric SAS reach this script.
        require('"' not in message and '\\' not in message, "unexpected display string")
        script=('activate\nset d to display dialog "'+message+'" with title "NALP Echo 2.1 / '+
                ROLE+'" buttons '+buttons+' default button "Stop" giving up after '+
                str(seconds)+'\nif (gave up of d) then return "Stop"\nreturn button returned of d\n')
        self.job=subprocess.Popen(["/usr/bin/osascript","-"],stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.job.stdin.write(script.encode("ascii"))
        self.job.stdin.close()

    def poll(self):
        if stopping(): raise Cancelled("local stop")
        if self.job.poll() is None: return False
        answer=self.job.stdout.read(128).decode("ascii","replace").strip()
        require(self.job.returncode==0, "local dialog unavailable or dismissed")
        if not self.action or answer!=self.action: raise Cancelled("operator stop or timeout")
        return True

    def ask(self,message,action,seconds):
        self.show(message,action,seconds)
        try:
            while not self.poll():
                time.sleep(.08)
        finally:
            self.close()

def volume_job():
    return subprocess.Popen(["/usr/bin/osascript","-e","set v to get volume settings",
          "-e","if (output muted of v) then return (1000 + (output volume of v))","-e","return output volume of v"],
          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL)

def read_level(job):
    try:
        data=job.communicate(timeout=3)[0].strip()
    except subprocess.TimeoutExpired:
        job.kill()
        job.wait(timeout=1)
        raise ValueError("volume read timed out")
    require(job.returncode==0 and data.isdigit(), "cannot read output volume")
    return int(data)

class CoreRoute:
    """Read-only CoreAudio check. Never reroute, set volume, or change sample rate."""
    def __init__(self):
        import ctypes as ct
        self.ct=ct
        api=ct.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        self.prop=api.AudioObjectGetPropertyData
        self.prop.argtypes=(ct.c_uint32,ct.c_void_p,ct.c_uint32,ct.c_void_p,ct.c_void_p,ct.c_void_p)
        self.prop.restype=ct.c_int32
        self.ids=self.route()

    def read(self,device,selector,real=False):
        c=self.ct
        u=c.c_uint32
        address=(u*3)(int.from_bytes(selector,"big"),0x676c6f62,0)  # global, main
        val=c.c_double() if real else u()
        n=u(c.sizeof(val))
        err=self.prop(device,c.byref(address),0,None,c.byref(n),c.byref(val))
        require(not err and n.value==c.sizeof(val),"CoreAudio property unavailable")
        return val.value

    def route(self):
        return self.read(1,b"dIn "),self.read(1,b"dOut")

    def check(self):
        require(self.route()==self.ids, "audio route changed")
        for device in self.ids:
            require(self.read(device,b"tran")==0x626c746e,"built-in audio only")
            rate=self.read(device,b"nsrt",True)
            require(rate==FS,f"device {device}: {rate} Hz, expected 48000")

def audio_devices(sd):
    pair=[]
    for kind,word,n,verify in (("input","microphone",1,sd.check_input_settings),
                               ("output","speakers",2,sd.check_output_settings)):
        dev=sd.query_devices(kind=kind)
        label=dev["name"].lower()
        api=sd.query_hostapis(dev["hostapi"])["name"]
        require("macbook" in label and word in label and api=="Core Audio",
                "expected default MacBook Pro Microphone and MacBook Pro Speakers in Core Audio")
        verify(device=dev["index"],channels=n,samplerate=FS,dtype="float32")
        pair.append(dev["index"])
    return tuple(pair)

# Alternating UTC slots. A short frame first, then both original key-frame
# lengths. Sending never requires a successful receive. No clock server.
SLOT=3
TOTAL=SECONDS*FS
def owner(slot):
    return "AB"[slot%2]

def pattern(slot,code,echo):
    require(10000000<=code<=99999999 and (echo==0 or 10000000<=echo<=99999999),"test code")
    head=struct.pack(">II",code,echo)
    kind=(3,0,1)[(slot//2)%3]
    fill=hashlib.shake_256(b"Echo21"+struct.pack(">Q",slot)+head).digest(nbytes(kind,True)-8)
    return kind,head+fill

def db(x):
    return round(10*math.log10(max(float(x),1e-15)),2)

def metrics(x):
    w=np.hanning(N)
    v=x[:len(x)//N*N].reshape(-1,N)
    p=2*np.abs(np.fft.rfft(v*w,axis=1)[:,BINS])**2/(N*np.dot(w,w))
    levels=p.sum(axis=1)
    base,high=np.percentile(levels,[20,92])
    return dict(floor_dbfs=db(base),p92_dbfs=db(high),
                contrast_db=round(db(high)-db(base),1),
                peak_hz=float(BINS[np.argmax(p.mean(axis=0))]*DF) if high>max(2*base,1e-14) else None)

class Listen:
    trial=True
    rx_mask=0
    def __init__(self,slot,x):
        self.s=self
        self.d=Detector()
        self.slot=slot
        self.bad_headers=self.bad_fec=self.invalid=0
        self.values=None
        self.diag=metrics(x)
        self.diag.update(slot=slot,shape=(3,0,1)[(slot//2)%3])
        for i in range(0,len(x)-HOP+1,HOP):
            self.d.push(x[i:i+HOP],self,False)
            if self.values:break
        self.diag.update(header_misses=self.bad_headers,fec_misses=self.bad_fec,
                         invalid=self.invalid,exact=bool(self.values))
    def expect(self,k):
        return k==self.diag["shape"]
    def header(self,k):
        block=self.d.tail(self.d.pos-self.d.start)
        a,b=spectra(block,2)
        freq=np.angle(np.sum(b*np.conj(a)*WALSH[k]))*FS/(2*np.pi*SYM)
        self.diag.update(offset_ms=round(1000*(self.d.start-LAG)/FS-600,2),
                         phase_hz_wrapped=round(float(freq),2),
                         training_candidates=bin(self.d.info[4]).count("1"))
        return False
    def received(self,k,p,mask):
        try:
            a,b=struct.unpack(">II",p[:8])
            require(pattern(self.slot,a,b)==(k,p),"not the expected public frame")
            self.values=a,b
        except (ValueError,struct.error):
            self.invalid+=1

class Link:
    def __init__(self,role):
        self.role=role
        self.own=secrets.randbelow(90000000)+10000000
        self.peer=0
        self.echoed=False
        self.sent_echo=0
        self.tx=self.rx=self.extra=0
        self.log=[]
    def frame(self,slot):
        require(owner(slot)==self.role,"role")
        kind,p=pattern(slot,self.own,self.peer)
        return modulate(kind,p,True).astype(np.float32)
    def sent(self,slot):
        self.tx+=1
        if self.peer:self.sent_echo+=1
        if self.echoed:self.extra+=1
        self.log.append(dict(slot=slot,tx=True,echo=bool(self.peer)))
    def listen(self,slot,x):
        require(owner(slot)!=self.role,"own slot")
        r=Listen(slot,x)
        self.log.append(r.diag)
        if r.values:
            code,echo=r.values
            require(code!=self.own and self.peer in (0,code),"code collision or peer changed")
            require(echo in (0,self.own),"peer is echoing another test")
            self.rx+=1
            self.peer=code
            if echo==self.own and self.tx:self.echoed=True
    def status(self):
        return dict(role=self.role,local_code=self.own,received_code=self.peer or None,
                    sent=self.tx,decoded=self.rx,echo_sent=self.sent_echo,own_code_returned=self.echoed)
    def display(self):
        return ("Mac %s    My code: %08d    Received: %s\nSent: %d    Decoded: %d    My code returned: %s" %
                (self.role,self.own,self.peer or "waiting",self.tx,self.rx,"YES" if self.echoed else "not yet"))

def check():
    rng=np.random.default_rng(2341)
    for delay in (-.32,.288,.4):
        a,b=Link("A"),Link("B")
        a.own,b.own=16234567,87654321
        for slot in range(10):
            sender,receiver=(a,b) if slot%2==0 else (b,a)
            x=rng.normal(0,.0002,int(2.4*FS))
            y=sender.frame(slot)
            sender.sent(slot)
            p=round((.6+delay)*FS)
            if slot!=1:x[p:p+len(y)]+=.18*y
            receiver.listen(slot,x)
            if slot==1:require(not a.peer,"missing frame accepted")
        require(a.rx==4 and b.rx==5 and a.echoed and b.echoed and
                a.peer==b.own and b.peer==a.own,"simulation")
    print(json.dumps(dict(software="OK",role=ROLE,hardware="UNTESTED",profile="Echo21")))

class Audio:
    def __init__(self):
        self.tx=np.zeros(TOTAL,np.float32)
        self.rx=np.zeros(5*FS,np.float32)
        self.pos=0
        self.failed=False
        self.flags=0
        self.flag_bits=0
        self.flag_pos=[]
        self.halt=False
    def callback(self,indata,outdata,frames,stamp,flags):
        outdata.fill(0)
        if self.halt or self.failed:return
        if flags:
            self.flags+=1
            bits=0
            for i,name in enumerate(("input_underflow","input_overflow",
                                     "output_underflow","output_overflow","priming_output")):
                if getattr(flags,name,False):bits|=1<<i
            self.flag_bits|=bits
            if len(self.flag_pos)<64:self.flag_pos.append((int(self.pos),bits))
        if self.pos+frames>TOTAL or frames>FS:
            self.failed=True
            return
        k=self.pos
        j=k%len(self.rx)
        n=min(frames,len(self.rx)-j)
        self.rx[j:j+n]=indata[:n,0]
        if n<frames:self.rx[:frames-n]=indata[n:,0]
        outdata[:,0]=self.tx[k:k+frames]
        outdata[:,1]=self.tx[k:k+frames]
        self.pos=k+frames
    def window(self,lo,hi):
        require(0<=lo<hi<=self.pos and self.pos-lo<4*FS,"capture gap")
        j=lo%len(self.rx)
        n=hi-lo
        if j+n<=len(self.rx):return self.rx[j:j+n].copy()
        return np.r_[self.rx[j:],self.rx[:j+n-len(self.rx)]]

def guards(sd):
    route=CoreRoute()
    level=read_level(volume_job())
    rates=[route.read(d,b"nsrt",True) for d in route.ids]
    print(json.dumps(dict(role=ROLE,rates=rates,volume=level%1000,muted=level>=1000)),flush=True)
    require(1<=level<=20,"unmute and set output between 1 and 20 percent")
    route.check()
    return route,audio_devices(sd),level

def run(sd):
    import fcntl
    lock=(HERE/"active").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    route,devices,level=guards(sd)
    p=Panel()
    a=Audio()
    link=Link(ROLE)
    path=Path(tempfile.mkdtemp(dir=HERE,prefix="run-"))/"report.json"
    report=dict(profile="Echo21",state="INCOMPLETE",hearing="NOT_ASSESSED",path=str(path),
                volume=level,events=link.log)
    job=None
    def show(msg):
        print(msg,flush=True)
        p.show(msg+"\nStop BOTH Macs if audible or uncomfortable.")
    try:
        show(link.display()+"\nStarting automatically in 5 seconds. Built-in mic and speakers, 18.47 to 19.93 kHz.")
        for _ in range(50):
            time.sleep(.1)
            p.poll()
        route.check()
        require(read_level(volume_job())==level,"output level changed")
        cfg=sd.CoreAudioSettings(change_device_parameters=False,fail_if_conversion_required=True)
        with sd.Stream(device=devices,channels=(1,2),samplerate=FS,dtype="float32",blocksize=0,
                       latency="low",extra_settings=(cfg,cfg),callback=a.callback) as stream:
            origin=time.time()-a.pos/FS
            start=last=time.monotonic()
            report.update(start_unix_ms=round(origin*1000),
                          reported_io_ms=[round(z*1000,2) for z in stream.latency])
            require(stream.samplerate==FS,"unexpected stream rate")
            slot=math.ceil((origin+1.5)/SLOT)
            target=round((slot*SLOT-origin)*FS)
            queued=False
            end=None
            checked=0
            show(link.display()+"\nListening. Automatic alternating 3-second slots.")
            while True:
                p.poll()
                now=time.monotonic()
                require(stream.active and not a.failed,"audio stream stopped or buffers dropped")
                require(now-start<SECONDS,"audio timeout")
                route.check()
                k=a.pos
                if k>checked:
                    require(np.max(np.abs(a.window(checked,k)))<.995,"microphone clipped")
                    checked=k
                if job is None and now-last>=1.5:
                    job=volume_job()
                    last=now
                if job is not None:
                    require(now-last<2.5,"volume guard timeout")
                    if job.poll() is not None:
                        require(read_level(job)==level,"volume or mute changed")
                        job=None
                if end is not None:
                    if k>=end:break
                elif target>74*FS:
                    break
                elif owner(slot)==ROLE:
                    if not queued:
                        y=link.frame(slot)
                        require(a.pos<target-FS//5,"missed transmit schedule")
                        a.tx[target:target+len(y)]=y
                        queued=True
                    if k>=target+FS:
                        link.sent(slot)
                        if link.extra>=2:end=k+FS//2
                        if link.tx<=2 or link.echoed or link.tx%3==0:
                            show(link.display()+"\nBurst sent. Listening for return.")
                        queued=False
                        slot+=1
                        target+=SLOT*FS
                elif k>=target+round(1.8*FS):
                    x=a.window(target-round(.6*FS),target+round(1.8*FS))
                    prior=(link.peer,link.echoed)
                    link.listen(slot,x)
                    print(json.dumps(link.log[-1]),flush=True)
                    if prior!=(link.peer,link.echoed):
                        show(link.display()+"\nVerified received frame. Echo scheduled.")
                    slot+=1
                    target+=SLOT*FS
                time.sleep(.04)
            a.halt=True
            p.poll()
        if link.echoed and link.sent_echo and link.extra>=1:
            report["state"]="LOCAL_ECHO_OK"
        elif link.peer:
            report["state"]="RECEIVED_ONLY"
        else:
            report["state"]="NO_DECODE"
    except (Exception,KeyboardInterrupt) as exc:
        report.update(state="STOPPED" if isinstance(exc,(Cancelled,KeyboardInterrupt)) else "FAIL",
                      reason=str(exc)[:180] or type(exc).__name__)
    finally:
        a.halt=True
        a.rx.fill(0)
        p.close()
        if job is not None:
            if job.poll() is None:job.kill()
            job.communicate(timeout=2)
        report.update(**link.status(),callback_flags=a.flags,captured_s=round(a.pos/FS,3))
        payload=json.dumps(report,separators=(",",":"),allow_nan=False)
        with path.open("x") as f:f.write(payload)
        print(payload,flush=True)
        lock.close()
    if report["state"] not in ("STOPPED","FAIL"):
        try:
            p.show(link.display()+"\nAudio OFF. "+report["state"],"Done",8)
            while not p.poll():time.sleep(.1)
        except Exception:pass
        finally:p.close()
    return 0 if report["state"]=="LOCAL_ECHO_OK" else 1

if __name__=="__main__":
    try:
        if CMD==["check"]:check()
        else:
            import sounddevice as sd
            if CMD==["preflight"]:guards(sd)
            else:
                def halt(*args):raise Cancelled("local signal")
                signal.signal(signal.SIGTERM,halt)
                sys.exit(run(sd))
    except Exception as exc:
        sys.exit("BLOCKED: "+str(exc)[:200])
