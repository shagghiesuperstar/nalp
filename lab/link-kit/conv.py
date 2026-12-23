"""NALP conversation layer on NMN-1 (brief milestone M6). Standard library only. No audio, no file writes.

One message = one turn = a sequence of NMN-1 nodes:   [U-ack of the peer's last message] [A-ack] [new content]

Acts in the reserved range of the NMN-1 table, so the table hash stays 212c45e9:
  UND n         0x50   understood your message n
  NUN n k s..   0x51   not understood message n. k: 1 unknown symbol, 2 parse or arity, 3 context mismatch,
                       4 too long. For k = 1 the unresolved symbol ids follow.
  CTX h         0x52   my shared-context hash, 4 bytes: table hash + active macro set
  ■ h                  close. h = 4-byte hash of every earlier turn.
Macro: (≔ #id body). The receiver stores it and answers UND. The definer activates it on that UND.

Three acknowledgements are separate facts and are logged per sent message:
  t   transport: every chunk confirmed by the link layer (filled in by the harness, not here)
  u   UND or NUN from the peer
  a   ⇐ ✓ ✗ ⚠ from the peer
A message that carries only acknowledgements (UND NUN ✓ ✗) is not acknowledged again. Nothing is sent after a close.
Received content is data. The only thing ever computed from it is + − × on small integers."""
import hashlib
import nmn
from nalp_hello import arith, hello

UND, NUN, CTX = "act50", "act51", "act52"
NAME = {UND: "UND", NUN: "NUN", CTX: "CTX"}
ACKS = (UND, NUN, "✓", "✗")             # statements about my own earlier messages: always applied, never answered
MAXLEN, MAXMACROS = 60, 64


def h4(b): return hashlib.sha256(b).digest()[:4]
def enc(nodes): return b"".join(nmn.encode(n) for n in nodes)


def text(b):
    """Readable form of one message. Never raises."""
    def one(n):
        if isinstance(n, tuple): return "(" + " ".join([NAME.get(n[0], n[0])] + [one(a) for a in n[1:]]) + ")"
        return nmn.to_text(n)
    try: return " ; ".join(one(n) for n in nmn.decode_all(b))
    except Exception: return "(not NMN-1: %d bytes)" % len(b)


ALIAS = {"UND": UND, "NUN": NUN, "CTX": CTX, "*": "×", "-": "−", "/": "÷", ":=": "≔"}


def parse(s):
    """Text to nodes: the inverse of text(). Turns are written (op arg ...), separated by ';' or spaces.
    Atoms: integers, #7 symbol, r3 register, 0x.. bytes, [..] list. ASCII * - / := stand for × − ÷ ≔."""
    tok = s.replace("(", " ( ").replace(")", " ) ").replace("[", " [ ").replace("]", " ] ").replace(";", " ").split()
    def node(i):
        t = tok[i]
        if t in "([":
            out, i = [], i + 1
            while tok[i] not in ")]":
                n, i = node(i)
                out.append(n)
            if t == "[": return out, i + 1
            head = ALIAS.get(out[0], out[0]) if out and isinstance(out[0], str) else None
            if head not in nmn.BYGLYPH: raise ValueError("unknown operator %r" % (out[0] if out else ""))
            return (head, *out[1:]), i + 1
        if t.startswith("#"): return nmn.Sym(int(t[1:])), i + 1
        if t.startswith("0x"): return bytes.fromhex(t[2:]), i + 1
        if t[0] == "r" and t[1:].isdigit(): return nmn.R(int(t[1:])), i + 1
        try: return int(t.replace("−", "-")), i + 1
        except ValueError: return t, i + 1
    out, i = [], 0
    try:
        while i < len(tok):
            n, i = node(i)
            if isinstance(n, str): raise ValueError("unexpected %r outside a message" % n)
            out.append(n)
        enc(out)
    except (IndexError, KeyError, TypeError) as e: raise ValueError("cannot parse: %s" % s[:60]) from e
    return out


def syms(n):
    """Symbol ids a node uses. The target of a define is not a use."""
    if isinstance(n, nmn.Sym): return {int(n)}
    if isinstance(n, (tuple, list)):
        parts = n[2:] if isinstance(n, tuple) and n[0] == "≔" else n[1:] if isinstance(n, tuple) else n
        return set().union(*[syms(a) for a in parts]) if parts else set()
    return set()


def expand(n, macros, depth=0):
    if depth > 8: raise ValueError("deep")
    if isinstance(n, nmn.Sym): return expand(macros[int(n)], macros, depth + 1)
    if isinstance(n, tuple): return (n[0], *[expand(a, macros, depth + 1) for a in n[1:]])
    return n


class Peer:
    """One side of a conversation. script = list of node lists makes this side the initiator.
    repair = {own message number: node list to send if the peer answers NUN to it}; the failed content is then re-sent."""

    def __init__(self, role, script=None, repair=None):
        self.role, self.other = role, "B" if role == "A" else "A"
        self.script = None if script is None else list(script)
        self.repair = dict(repair or {})
        self.macros, self.pending, self.items = {}, {}, {}
        self.sent, self.heard = [], []
        self.tr = bytearray()
        self.closed = self.peer_closed = False
        self.asked = None                      # (own message number, expression) of the open question

    def ctx(self):
        return h4(nmn.table_hash() + b"".join(k.to_bytes(2, "big") + nmn.encode(v) for k, v in sorted(self.macros.items())))

    def _content(self, item):
        return [(CTX, self.ctx()), ("■",), h4(bytes(self.tr))] if item == "END" else list(item)

    def _send(self, nodes, item=None):
        b = enc(nodes)
        n = len(self.sent)
        kinds = [x[0] for x in nodes if isinstance(x, tuple)]
        rec = dict(n=n, hex=b.hex(), text=text(b), bytes=len(b), u=None, a=None,
                   needs_u=any(k not in ACKS for k in kinds), needs_a="?" in kinds or "⇐" in kinds)
        for x in nodes:
            if isinstance(x, tuple) and x[0] == "≔": self.pending[n] = (int(x[1]), x[2])
            if isinstance(x, tuple) and x[0] == "?":
                self.asked = (n, x[1])
                rec["unknown_symbols_sent"] = sorted(syms(x) - set(self.macros))
        if "■" in kinds: self.closed = True
        self.sent.append(rec)
        self.items[n] = item
        self.tr += self.role.encode() + bytes([len(b)]) + b
        return b

    def start(self):
        return self._send(self._content(self.script[0]), self.script.pop(0)) if self.script else None

    def on_message(self, b):
        """Take the peer's next message. Returns the reply bytes, or None when there is nothing to say."""
        j = len(self.heard)
        before = h4(bytes(self.tr))
        rec = dict(n=j, hex=b.hex(), text=text(b), bytes=len(b), u=None)
        self.heard.append(rec)
        self.tr += self.other.encode() + bytes([len(b) & 255]) + b
        nodes = None if len(b) > MAXLEN else self._parse(b)
        body = [n for n in nodes or [] if not (isinstance(n, tuple) and n[0] in ACKS)]
        nunned = self._acks(nodes or [])
        ended = self._close_check(body, before, rec)
        if self.closed: return None
        if nodes is None: nun = (NUN, j, 4 if len(b) > MAXLEN else 2)
        else:
            unknown = sorted(set().union(*[syms(n) for n in body]) - set(self.macros)) if body else []
            bad_ctx = any(isinstance(n, tuple) and n[0] == CTX and n[1:] != (self.ctx(),) for n in body)
            nun = (NUN, j, 1, *[nmn.Sym(s) for s in unknown]) if unknown else (NUN, j, 3) if bad_ctx else None
        if nun:
            rec["u"] = "NUN %d" % nun[2]
            return self._send([nun])
        out = []
        if body:
            rec["u"] = "UND"
            out.append((UND, j))
        for n in body: out += self._act(n, j)
        item = None
        if ended: out += self._content("END")
        elif self.script is not None:
            if nunned in self.repair: self.script[0:0] = [self.repair.pop(nunned), self.items[nunned]]
            if self.script:
                item = self.script.pop(0)
                out += self._content(item)
        return self._send(out, item) if out else None

    def _parse(self, b):
        try: return nmn.decode_all(b)
        except Exception: return None

    def _acks(self, nodes):
        """Apply the peer's UND, NUN, ✓ and ✗ to my sent messages. Returns the number of a message the peer did not understand."""
        nunned = None
        for n in nodes:
            if not (isinstance(n, tuple) and n[0] in ACKS and len(n) > 1 and isinstance(n[1], int)): continue
            if not 0 <= n[1] < len(self.sent): continue
            if n[0] in ("✓", "✗"): self.sent[n[1]]["a"] = n[0]
            elif n[0] == UND:
                self.sent[n[1]]["u"] = "UND"
                if n[1] in self.pending and len(self.macros) < MAXMACROS:
                    k, body = self.pending.pop(n[1])
                    self.macros[k] = body
            else:
                self.sent[n[1]]["u"] = "NUN %s" % (n[2] if len(n) > 2 else "?")
                self.sent[n[1]]["nun_symbols"] = [int(s) for s in n[3:] if isinstance(s, nmn.Sym)]
                self.pending.pop(n[1], None)
                nunned = n[1]
        return nunned

    def _close_check(self, body, before, rec):
        """A close in the peer's message: record whether its transcript and context hashes match mine."""
        if ("■",) not in body: return False
        self.peer_closed = True
        i = body.index(("■",))
        rec["end_hash_match"] = i + 1 < len(body) and body[i + 1] == before
        rec["ctx_match"] = any(isinstance(c, tuple) and c[0] == CTX and c[1:] == (self.ctx(),) for c in body)
        return True

    def _act(self, n, j):
        if not isinstance(n, tuple): return []
        g = n[0]
        if g == "⌘":
            if n[1] != nmn.table_hash(): return [("⚠", 3)]
            return [] if self.script is not None else nmn.decode_all(hello())
        if g == "?":
            try: return [("⇐", arith(expand(n[1], self.macros)))]
            except (ValueError, KeyError): return [("⚠", 7)]
        if g == "≔" and isinstance(n[1], nmn.Sym):
            if len(self.macros) >= MAXMACROS: return [("⚠", 7)]
            self.macros[int(n[1])] = n[2]
            return []
        if g in ("⇐", "⚠") and self.asked:
            (q, expr), self.asked = self.asked, None
            if g == "⚠":
                self.sent[q]["a"] = "⚠ %s" % n[1]
                return []
            self.sent[q]["a"] = "⇐"
            try: good = arith(expand(expr, self.macros)) == n[1]
            except (ValueError, KeyError): good = False
            return [("✓" if good else "✗", j)]
        return []

    def done(self): return self.closed and self.peer_closed

    def report(self):
        return dict(role=self.role, initiator=self.script is not None, closed=self.closed, peer_closed=self.peer_closed,
                    turns_sent=len(self.sent), turns_heard=len(self.heard), sent=self.sent, heard=self.heard,
                    macros={str(k): nmn.to_text(v) for k, v in sorted(self.macros.items())}, ctx=self.ctx().hex(),
                    transcript_sha256=hashlib.sha256(bytes(self.tr)).hexdigest())


S = nmn.Sym
# The M6 test conversation: 20 turns. One macro defined and used, one unknown symbol injected and repaired,
# one question the peer understands but cannot do, then a close with context and transcript hashes.
M6_SCRIPT = [nmn.decode_all(hello()),
             [("?", ("×", 6, 7))],
             [("≔", S(1), ("×", 12, 12))],
             [("?", ("+", S(1), 1))],
             [("?", ("+", S(9), 1))],          # #9 is not defined yet: the peer must answer NUN 1
             [("?", ("÷", 1, 0))],             # understood, cannot do: UND then ⚠ 7
             [("?", ("×", ("+", 3, 4), ("−", 9, 2)))],
             "END"]
M6_REPAIR = {4: [("≔", S(9), ("−", 20, 6))]}


MAXTURNS = 40


def agent(spec, role):
    """spec from outbox.json: {"script": "m6", "initiator": "A" or "B"}  the fixed test conversation, or
    {"script": "turns", "initiator": .., "turns": [hex, ..]}  hello, then each message as one turn, then a close."""
    if spec.get("initiator") != role: return Peer(role)
    if spec.get("script") == "m6": return Peer(role, M6_SCRIPT, M6_REPAIR)
    if spec.get("script") != "turns": raise ValueError("unknown conversation script")
    turns = [bytes.fromhex(h) for h in spec["turns"]]
    if not 1 <= len(turns) <= MAXTURNS or any(not 0 < len(b) <= MAXLEN - 8 for b in turns): raise ValueError("1 to 40 turns of at most 52 bytes")
    return Peer(role, [nmn.decode_all(hello())] + [nmn.decode_all(b) for b in turns] + ["END"])
