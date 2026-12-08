"""The GDS 8-byte REAL, exactly per the specification:
  byte 0      sign in bit 7, exponent in bits 6..0 (base 16, biased 64)
  bytes 1..7  56-bit mantissa
  value = (-1)^sign * (mantissa / 2^56) * 16^(exponent - 64)
"""


def decode(b):
    sign = -1 if (b[0] & 0x80) else 1
    exponent = (b[0] & 0x7F) - 64
    mantissa = int.from_bytes(b[1:8], 'big')
    return sign * (mantissa / (1 << 56)) * (16.0 ** exponent)


def encode(value):
    if value == 0:
        return b'\x00' * 8
    sign = 0x80 if value < 0 else 0x00
    value = abs(value)
    exponent = 0
    # Normalise into [1, 16): the mantissa is a fraction in [1/16, 1),
    # which is the same thing with the exponent one higher.
    while value >= 16.0:
        value /= 16.0
        exponent += 1
    while value < 1.0:
        value *= 16.0
        exponent -= 1
    mantissa = int(round(value * (1 << 56)))
    if mantissa >= (1 << 56):
        mantissa >>= 4
        exponent += 1
    return bytes([sign | ((exponent + 64) & 0x7F)]) + mantissa.to_bytes(7, 'big')


print('the worked example from the specification:')
b = bytes.fromhex('4110000000000000')
print('  1.0 ->', b.hex(), '-> decoded', decode(b),
      'MATCH' if decode(b) == 1.0 else 'NO')

print()
print('the reference values:')
for name, hx, want in (('0.001', '3e4189374bc6a7f0', 0.001),
                       ('1e-9', '3944b82fa09b5a54', 1e-9),
                       ('1000', '000003e8000003e8', 1000.0)):
    b = bytes.fromhex(hx)
    d = decode(b)
    ok = abs(d - want) / want < 1e-12 if want else d == 0
    print('  %-8s %s -> %-14g want %-10g %s' % (
        name, hx, d, want, 'MATCH' if ok else 'NO'))

print()
print('round trip:')
ok = True
for v in [1e-3, 1e-9, 100.0, 0.5, 150.0, 140.0, 3.4, 0.6, 334.88, -12.5, 0.0, 1.0]:
    b = encode(v)
    d = decode(b)
    good = (v == 0 and d == 0) or (v != 0 and abs(d - v) / abs(v) < 1e-12)
    ok &= good
    print('  %-10s %s -> %-14g %s' % (v, b.hex(), d, 'OK' if good else 'WRONG'))
print('ALL OK' if ok else 'MISMATCH')
