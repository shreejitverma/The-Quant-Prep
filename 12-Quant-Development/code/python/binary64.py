"""Integer-only rounding oracle for finite binary64 fixtures."""


def round_binary64_integer(i: int) -> int:
    """Round an integer to the nearest IEEE 754 binary64 (ties to even), using integer arithmetic only."""
    if i == 0:
        return 0
    sign = -1 if i < 0 else 1
    m = abs(i)
    bits = m.bit_length()
    if bits <= 53:
        return i
    shift = bits - 53
    q = m >> shift
    rem = m & ((1 << shift) - 1)
    half = 1 << (shift - 1)
    if rem > half or (rem == half and (q & 1)):
        q += 1
    return sign * (q << shift)
