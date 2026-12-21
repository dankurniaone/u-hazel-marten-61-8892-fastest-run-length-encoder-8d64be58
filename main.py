from os import environ, listdir

# Tables for turning a run count into text. Counts run 1 to 16 here:
# 16 is a marker for "16 or more", handled apart below. FIRSTM maps a
# count to its digit, or to a marker byte for counts of 10 and up.
# VALUET keeps only the counts of 10 and up, so their exact values can
# be put back after the marker split.
_firstm = bytearray(256)
_firstm[1:10] = b"123456789"
_firstm[10:17] = b"\x01" * 7
FIRSTM = bytes(_firstm)
_valuet = bytearray(256)
for _v in range(10, 17):
    _valuet[_v] = _v
VALUET = bytes(_valuet)
DIG2 = [str(_i).encode() for _i in range(16)]
DELETE09 = bytes(range(10))
ONES15 = b"\x01" * 15

BLOCK = 8192
_consts = {}


def consts(n):
    # Patterns with one byte per letter: 0x01, 0x80 and 0x7f in every
    # lane, the top lane filled with 0xff, and a run of "1" bytes for
    # the no-repeat shortcut. Cached per length, since most blocks
    # share the full block length.
    c = _consts.get(n)
    if c is None:
        ones = int.from_bytes(b"\x01" * n, "little")
        high = ones << 7
        c = (ones, high, high - ones, 255 << (8 * n - 8), b"1" * n)
        _consts[n] = c
    return c


def encode_block(data, probe=True):
    """Run-length encode lowercase bytes, a3b2c1 style.

    The block is read as one big integer, one byte per letter. Byte i
    of Y = X ^ (X << 8) is the xor of two neighbouring letters, so it
    is zero exactly where a run continues. Letters are a to z, so a
    nonzero byte of Y is at most 27 (the first byte aside), and adding
    0x7f per lane sets the high bit exactly at run starts, with no
    carry between lanes. From there a few big-integer operations work
    on every lane at once: they mark run starts, count each run by
    doubling a cap up to 16, and keep only the letter at each start
    and the count at each end. Deleting the zero bytes left behind
    gives the pieces in order.

    Counts of 10 and up leave a marker byte in the digit stream. The
    output is split on the markers and rejoined with the real counts,
    which are few. A run of 16 or more is one of those markers; its
    exact length comes from the stretch of continuation bytes. When
    long runs fill much of a block, they are cut out first and only
    the short-run stretches between them go through the machinery.
    """
    n = len(data)
    if n == 0:
        return b""
    x = int.from_bytes(data, "little")
    y = x ^ (x << 8)
    if y < 128:
        # Only the first byte of Y is nonzero: a single run.
        return data[:1] + str(n).encode()
    ones, high, pat, top, ones_b = consts(n)
    starts = ((y + pat) & high) >> 7
    cont = ones - starts
    if not cont:
        # No letter repeats its neighbour, so every count is 1.
        out = bytearray(2 * n)
        out[0::2] = data
        out[1::2] = ones_b
        return bytes(out)
    # a1 has byte 1 where the run ending there is longer than 2, a2
    # where it is longer than 4, and so on. Each is the previous one
    # ANDed with a shifted copy of itself.
    a1 = cont & (cont << 8)
    a2 = a1 & (a1 << 16) if a1 else 0
    a3 = a2 & (a2 << 32) if a2 else 0
    patch = None
    if probe and a3 and a3 & (a3 << 64):
        # Some run is longer than 16. Find the long runs from the
        # continuation bytes: a run of 16 or more shows as 15 or
        # more 1 bytes in a row.
        cbytes = cont.to_bytes(n, "little")
        stretches = []
        pos = 0
        total_long = 0
        while True:
            idx = cbytes.find(ONES15, pos)
            if idx < 0:
                break
            end = cbytes.find(b"\x00", idx)
            if end < 0:
                end = n
            stretches.append((idx - 1, end))
            total_long += end - idx + 1
            pos = end
        if total_long * 8 > n:
            parts = []
            prev = 0
            for s, e in stretches:
                if s > prev:
                    parts.append(encode_block(data[prev:s], False))
                parts.append(data[s:s + 1] + str(e - s).encode())
                prev = e
            if prev < n:
                parts.append(encode_block(data[prev:], False))
            return b"".join(parts)
        patch = [str(e - s).encode() for s, e in stretches]
    # Length of the run ending at each byte, capped at 16. Each step
    # doubles the cap: where the run is longer than the cap, add the
    # capped length from that many places back. Byte values stay at
    # most 16, so no addition carries into the next lane.
    lengths = ones + cont
    if a1:
        lengths += (lengths << 16) & (a1 * 127)
        if a2:
            lengths += (lengths << 32) & (a2 * 127)
            if a3:
                lengths += (lengths << 64) & (a3 * 127)
    start255 = starts * 255
    letters = (x & start255).to_bytes(n, "little").translate(
        None, delete=b"\x00")
    masked = (lengths & ((start255 >> 8) | top)).to_bytes(n, "little")
    digits = masked.translate(FIRSTM, delete=b"\x00")
    out = bytearray(2 * len(letters))
    out[0::2] = letters
    out[1::2] = digits
    if not a3:
        # No run is longer than 8, so every count is one digit and
        # there are no markers to fill in.
        return bytes(out)
    values = masked.translate(VALUET, delete=DELETE09)
    if not values:
        return bytes(out)
    if patch is None and 16 in values:
        # Runs of exactly 16, or longer ones in a block where cutting
        # them out was not worth it. Same stretch search as above.
        cbytes = cont.to_bytes(n, "little")
        patch = []
        pos = 0
        while True:
            idx = cbytes.find(ONES15, pos)
            if idx < 0:
                break
            end = cbytes.find(b"\x00", idx)
            if end < 0:
                end = n
            patch.append(str(end - idx + 1).encode())
            pos = end
    parts = bytes(out).split(b"\x01")
    strs = []
    pi = 0
    for v in values:
        if v < 16:
            strs.append(DIG2[v])
        else:
            strs.append(patch[pi])
            pi += 1
    joined = [None] * (2 * len(parts) - 1)
    joined[0::2] = parts
    joined[1::2] = strs
    return b"".join(joined)


def encode(data):
    n = len(data)
    if n > 4096:
        # One run for the whole line is common enough to check for.
        # Sample a few spots first so the full compare only runs when
        # it has a chance of matching.
        c = data[0]
        if (data[-1] == c and data[n // 2] == c and data[n // 4] == c
                and data[3 * n // 4] == c and data[n // 8] == c
                and data[7 * n // 8] == c
                and data == data[:1] * n):
            return data[:1] + str(n).encode()
    if n <= BLOCK:
        return encode_block(data)
    # Work in blocks so the big integers stay cache-sized and the
    # allocator reuses the same pages block after block. A run cut by
    # a block boundary is merged back together: the last piece of
    # each block is held back until the next block shows whether its
    # first run is the same letter.
    parts = []
    pending = None
    block = encode_block
    for pos in range(0, n, BLOCK):
        out = block(data[pos:pos + BLOCK])
        i = 1
        while i < len(out) and 48 <= out[i] <= 57:
            i += 1
        if pending is not None and pending[0] == out[:1]:
            pending = (out[:1], pending[1] + int(out[1:i]))
            out = out[i:]
            if not out:
                continue
            parts.append(pending[0] + str(pending[1]).encode())
            pending = None
        elif pending is not None:
            parts.append(pending[0] + str(pending[1]).encode())
            pending = None
        j = len(out)
        while j > 0 and 48 <= out[j - 1] <= 57:
            j -= 1
        if j == 1:
            pending = (out[:1], int(out[1:]))
        else:
            parts.append(out[:j - 1])
            pending = (out[j - 1:j], int(out[j:]))
    if pending is not None:
        parts.append(pending[0] + str(pending[1]).encode())
    return b"".join(parts)


in_dir = environ.get("MAKEFUN_INPUT_DIR", "/input")
out_dir = environ.get("MAKEFUN_OUTPUT_DIR", "/output")
name = listdir(in_dir)[0]
with open(in_dir + "/" + name, "rb") as f:
    data = f.read().rstrip(b"\r\n")
out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
with open(out_dir + "/" + out_name, "wb") as f:
    f.write(encode(data))
