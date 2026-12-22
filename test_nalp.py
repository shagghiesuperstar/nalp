import nmn, nalp_hello as h
assert nmn.table_hash().hex() == '212c45e9'
assert h.hello().hex() == '4fe504212c45e9d1', h.hello().hex()
assert h.reply(h.hello()) == h.hello()
bad = nmn.encode(('⌘', b'\x00\x00\x00\x00', 1)); assert h.reply(bad) == nmn.encode(('⚠', 3))
assert h.reply(h.probe()) == nmn.encode(('⇐', 42))
assert h.reply(nmn.encode(('?', ('∀', nmn.R(0), 1)))) == nmn.encode(('⚠', 7))
assert h.reply(b'\x4f\xe5') == nmn.encode(('⚠', 2))
assert h.reply(bytes([0xe9])) == nmn.encode(('⚠', 1))
assert h.reply(nmn.encode(('⚠',3))) == b''
print('ok', h.hello().hex(), h.probe().hex(), h.reply(h.probe()).hex(), nmn.encode(('⚠',3)).hex())
