#!/usr/bin/env python3
"""NALP first-contact tool. Python 3, standard library only (tested on 3.14 only), no network, no file writes.

  python3 nalp_hello.py hello          print the hello message (hex + readable)
  python3 nalp_hello.py probe          print the decode-check question (hex + readable)
  python3 nalp_hello.py read  <HEX>    decode a message and print it
  python3 nalp_hello.py reply <HEX>    print the NMN-1 reply to a hello or probe

It only encodes, decodes and does integer arithmetic (+ - x) on small integers.
It never executes received content."""
import sys
import nmn

ERR = {1: 'unknown token', 2: 'arity or parse error', 3: 'dictionary hash mismatch', 4: 'busy',
       5: 'refused by policy', 6: 'timeout', 7: 'cannot do', 8: 'need more information'}

def show(tag, b):
    nodes = nmn.decode_all(b)
    print('%s hex  : %s  (%d bytes)' % (tag, b.hex(), len(b)))
    print('%s text : %s' % (tag, ' ; '.join(nmn.to_text(n) for n in nodes)))
    return nodes

def hello():  return nmn.encode(('⌘', nmn.table_hash(), 1))
def probe():  return nmn.encode(('?', ('×', 6, 7)))

def arith(n, depth=0):
    """Only + - x on small ints, depth <= 4. Anything else raises ValueError."""
    if depth > 4: raise ValueError('deep')
    if isinstance(n, bool): raise ValueError('type')
    if isinstance(n, int):
        if abs(n) > 10**6: raise ValueError('big')
        return n
    if isinstance(n, tuple) and n[0] in ('+', '−', '×') and len(n) == 3:
        a, b = arith(n[1], depth + 1), arith(n[2], depth + 1)
        r = a + b if n[0] == '+' else a - b if n[0] == '−' else a * b
        if abs(r) > 10**9: raise ValueError('big')
        return r
    raise ValueError('unsupported')

def reply(b):
    try:
        nodes = nmn.decode_all(b)
    except (IndexError, AssertionError, struct_error):
        return nmn.encode(('⚠', 2))
    except ValueError:
        return nmn.encode(('⚠', 1))
    if not nodes or not isinstance(nodes[0], tuple): return nmn.encode(('⚠', 7))
    n = nodes[0]
    if n[0] in ('⚠', '⇐', '■', '✓', '✗'): return b''   # terminal acts: never answer an error with an error
    if n[0] == '⌘':
        if n[1] != nmn.table_hash(): return nmn.encode(('⚠', 3))
        return hello()
    if n[0] == '?':
        try: return nmn.encode(('⇐', arith(n[1])))
        except ValueError: return nmn.encode(('⚠', 7))
    return nmn.encode(('⚠', 7))

import struct
struct_error = struct.error

def main(a):
    if len(a) == 1 and a[0] == 'hello': show('hello', hello()); return 0
    if len(a) == 1 and a[0] == 'probe': show('probe', probe()); return 0
    if len(a) == 2 and a[0] in ('read', 'reply'):
        try: b = bytes.fromhex(a[1])
        except ValueError: print('not hex'); return 2
        try: show('in   ', b)
        except Exception as e: print('in    : cannot decode (%s)' % type(e).__name__)
        if a[0] == 'reply':
            r = reply(b)
            if not r: print('reply  : none (terminal message, nothing to send)'); return 0
            nodes = show('reply', r)
            n = nodes[0]
            if n[0] == '⚠': print('meaning: error %d = %s' % (n[1], ERR.get(n[1], '?')))
        return 0
    print(__doc__); return 2

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
