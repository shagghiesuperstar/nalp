"""NMN-1: Neuralese Math Notation. Binary prefix-notation token stream for agent-to-agent messages.
One byte = one token. Arity is fixed per op, so no parentheses are needed (except LIST..END for variadics).
Table + text glyphs are the shared dictionary; its hash (table_hash()) is exchanged at session open."""
import struct, hashlib, math

# 0x00-0x3F: math / logic operators  (glyph, arity)   arity -1 = variadic (use LIST ... END)
MATH = [('∀',2),('∃',2),('¬',1),('∧',2),('∨',2),('⇒',2),('⇔',2),('=',2),('≠',2),('<',2),('>',2),('≤',2),('≥',2),('∈',2),('∉',2),('⊂',2),
        ('⊆',2),('∪',2),('∩',2),('∅',0),('+',2),('−',2),('×',2),('÷',2),('^',2),('√',1),('Σ',-1),('Π',-1),('∂',2),('∇',1),('∫',3),('∘',2),
        ('→',2),('↦',2),('⊤',0),('⊥',0),('≈',2),('∝',2),('‖',1),('·',2),('⊕',2),('⊗',2),('argmax',2),('argmin',2),('min',-1),('max',-1),('mean',-1),('len',1),
        ('P',1),('E',1),('|',2),('σ',1),('Δ',2),('ι',2),('λ',2),('@',2),('#',1),('~',1),('∴',2),('∵',2),('?v',0),('ε',0),('π',0),('e',0)]
# 0x40-0x7F: speech acts / structure
ACTS = [('⊢',1),('?',1),('▷',1),('✓',1),('✗',1),('≔',2),('↗',1),('ƒ',-1),('⇐',1),('⚠',1),('■',0),('⏎',0),('⌛',1),('⛔',0),('⟲',1),('⌘',2)]
ACTS += [('act%02X' % (0x40 + i), -1) for i in range(len(ACTS), 64)]
OPS = MATH + ACTS
assert len(MATH) == 64 and len(OPS) == 128
GLYPH = [g for g, a in OPS]; ARITY = [a for g, a in OPS]; BYGLYPH = {g: i for i, g in enumerate(GLYPH)}
assert len(BYGLYPH) == 128
REG0, INT0 = 0x80, 0xC0
VARINT, F16, F32, Q8VEC, DREF, BYTES, SYM16 = 0xE0, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6
LIST, END, MDEF, MCALL, ESC = 0xF0, 0xF1, 0xF2, 0xF3, 0xFF

def table_hash(): return hashlib.sha256(('|'.join('%s:%d' % o for o in OPS) + 'NMN1').encode()).digest()[:4]

class R(int):  "register reference R0..R63"
class Sym(int): "16-bit dictionary symbol id (application dictionary, hash-pinned)"
class Vec:
    def __init__(self, v): self.v = list(v)

def _zz(n): return (n << 1) ^ (n >> 63) if n < 0 else n << 1
def _varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        if n: out.append(b | 0x80)
        else: out.append(b); return bytes(out)
def _rvarint(b, i):
    n = 0; sh = 0
    while True:
        x = b[i]; i += 1; n |= (x & 0x7F) << sh; sh += 7
        if not x & 0x80: return n, i

def encode(node, out=None, macros=None):
    """node: (op_glyph, *args) | int | R | Sym | float | bytes | Vec | list -> LIST"""
    o = bytearray() if out is None else out
    if isinstance(node, tuple):
        g = node[0]; i = BYGLYPH[g]; ar = ARITY[i]; args = node[1:]
        if ar >= 0 and len(args) != ar: raise ValueError('arity %s needs %d got %d' % (g, ar, len(args)))
        o.append(i)
        if ar < 0: o.append(LIST)
        for a in args: encode(a, o)
        if ar < 0: o.append(END)
    elif isinstance(node, R): o.append(REG0 + int(node))
    elif isinstance(node, Sym): o += bytes([SYM16]) + int(node).to_bytes(2, 'big')
    elif isinstance(node, bool): o += bytes([OPS.index(('⊤', 0)) if node else OPS.index(('⊥', 0))])
    elif isinstance(node, int):
        if -16 <= node <= 15: o.append(INT0 + node + 16)
        else: o.append(VARINT); o += _varint(_zz(node))
    elif isinstance(node, float):
        h = struct.pack('>e', node) if abs(node) < 65000 else None
        if h is not None and struct.unpack('>e', h)[0] == node: o.append(F16); o += h
        else: o.append(F32); o += struct.pack('>f', node)
    elif isinstance(node, (bytes, bytearray)): o.append(BYTES); o += _varint(len(node)); o += node
    elif isinstance(node, Vec):
        m = max(abs(x) for x in node.v) or 1.0; sc = m / 127
        o.append(Q8VEC); o += _varint(len(node.v)); o += struct.pack('>e', sc)
        o += bytes((max(-127, min(127, round(x / sc))) & 0xFF) for x in node.v)
    elif isinstance(node, list):
        o.append(LIST)
        for a in node: encode(a, o)
        o.append(END)
    else: raise TypeError(type(node))
    return bytes(o)

def decode(b, i=0):
    """-> (node, next_index)"""
    x = b[i]; i += 1
    if x < 128:
        ar = ARITY[x]; g = GLYPH[x]
        if ar < 0:
            assert b[i] == LIST; i += 1; args = []
            while b[i] != END: n, i = decode(b, i); args.append(n)
            return (g, *args), i + 1
        args = []
        for _ in range(ar): n, i = decode(b, i); args.append(n)
        return (g, *args), i
    if x < INT0: return R(x - REG0), i
    if x < 0xE0: return x - INT0 - 16, i
    if x == VARINT: n, i = _rvarint(b, i); return (n >> 1) ^ -(n & 1), i
    if x == F16: return struct.unpack('>e', bytes(b[i:i+2]))[0], i + 2
    if x == F32: return struct.unpack('>f', bytes(b[i:i+4]))[0], i + 4
    if x == SYM16: return Sym(int.from_bytes(b[i:i+2], 'big')), i + 2
    if x == BYTES: n, i = _rvarint(b, i); return bytes(b[i:i+n]), i + n
    if x == Q8VEC:
        n, i = _rvarint(b, i); sc = struct.unpack('>e', bytes(b[i:i+2]))[0]; i += 2
        v = [((q - 256) if q > 127 else q) * sc for q in b[i:i+n]]; return Vec(v), i + n
    if x == LIST:
        out = []
        while b[i] != END: n, i = decode(b, i); out.append(n)
        return out, i + 1
    raise ValueError('bad token 0x%02X at %d' % (x, i - 1))

def decode_all(b):
    i = 0; out = []
    while i < len(b): n, i = decode(b, i); out.append(n)
    return out

def to_text(n):
    if isinstance(n, tuple): return '(' + ' '.join([n[0]] + [to_text(a) for a in n[1:]]) + ')'
    if isinstance(n, R): return 'r%d' % int(n)
    if isinstance(n, Sym): return '#%d' % int(n)
    if isinstance(n, Vec): return '⟨%d⟩' % len(n.v)
    if isinstance(n, list): return '[' + ' '.join(to_text(a) for a in n) + ']'
    if isinstance(n, bytes): return '0x' + n.hex()
    return repr(n)
