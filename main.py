from os import environ, listdir

# Digit tables indexed by a run count (1..99). Built with slice
# assignments so startup stays cheap. A zero byte marks a slot that
# gets deleted later, for counts with fewer digits.
_first = bytearray(256)
_first[1:10] = b"123456789"
for _d in range(1, 10):
    _first[_d * 10:_d * 10 + 10] = bytes((48 + _d,)) * 10
_second = bytearray(256)
_second[10:100] = b"0123456789" * 9
_digit = bytearray(256)
_digit[1:10] = b"123456789"
_ge10 = bytearray(256)
_ge10[10:100] = b"\x01" * 90
FIRST, SECOND, DIGIT, GE10 = _first, _second, _digit, _ge10


def encode_block(data, probe=True):
    """Run-length encode lowercase bytes, a3b2c1 style.

    The line is treated as one big integer, one byte per letter.
    Byte i of Y = X ^ (X << 8) is zero exactly where a run
    continues, and nonzero where a run starts. From that, whole
    lines are handled with a few big-integer operations (SWAR:
    many byte lanes at once) instead of a Python loop per letter
    or per run.
    """
    n = len(data)
    if n == 0:
        return b""
    x = int.from_bytes(data, "little")
    y = x ^ (x << 8)
    if y < 128:
        # Only the first byte of Y is nonzero: a single run.
        return data[:1] + str(n).encode()
    ones = int.from_bytes(b"\x01" * n, "little")
    high = ones << 7
    if (y - ones) & ~y & high == 0:
        # No zero byte in Y, so no letter repeats its neighbour.
        out = bytearray(2 * n)
        out[0::2] = data
        out[1::2] = b"1" * n
        return bytes(out)
    if probe:
        # Runs longer than 99 are cut out and written on their own.
        # The rest then has counts that fit the tables above.
        ybytes = y.to_bytes(n + 1, "little")[:n]
        if b"\x00" * 99 in ybytes:
            mask = ybytes.translate(b"\x00" + b"\x01" * 255)
            parts = []
            pos = 0
            while True:
                idx = mask.find(b"\x00" * 99, pos)
                if idx < 0:
                    break
                start = idx - 1
                end = mask.find(b"\x01", idx)
                if end < 0:
                    end = n
                if start > pos:
                    parts.append(encode_block(data[pos:start], False))
                parts.append(data[start:start + 1]
                             + str(end - start).encode())
                pos = end
            if pos < n:
                parts.append(encode_block(data[pos:], False))
            return b"".join(parts)
    # Spread each nonzero byte of Y up to its high bit, then shift
    # down: A has byte 1 at every run start, 0 elsewhere. Z is the
    # opposite, 1 where a run continues.
    y |= y << 1
    y |= y << 2
    y |= y << 4
    starts = (y & high) >> 7
    cont = ones - starts
    # B byte i is the length of the run ending at i, capped at 2
    # to begin with. W byte i is 1 where that run is longer than
    # the current cap C. Each step doubles the cap: where W is 1,
    # add the capped length from C places back. Byte values stay
    # under 128, so no addition carries into the next byte lane.
    lengths = ones + cont
    longer = cont & (cont << 8)
    cap = 2
    while longer:
        lengths += (lengths << (8 * cap)) & (longer * 127)
        if cap == 64:
            break
        longer &= longer << (8 * cap)
        cap *= 2
    # Keep the letter at each run start and the count at each run
    # end, zero everything else, then delete the zero bytes.
    start255 = starts * 255
    letters = (x & start255).to_bytes(n, "little").translate(
        None, delete=b"\x00")
    end255 = (start255 >> 8) | (255 << (8 * n - 8))
    counts = (lengths & end255).to_bytes(n, "little").translate(
        None, delete=b"\x00")
    runs = len(letters)
    if b"\x01" in counts.translate(GE10):
        out = bytearray(3 * runs)
        out[0::3] = letters
        out[1::3] = counts.translate(FIRST)
        out[2::3] = counts.translate(SECOND)
        return bytes(out).translate(None, delete=b"\x00")
    out = bytearray(2 * runs)
    out[0::2] = letters
    out[1::2] = counts.translate(DIGIT)
    return bytes(out)


def encode(data):
    # Work in blocks so the big integers stay cache-sized and the
    # allocator reuses the same pages block after block. A run cut
    # by a block boundary is merged back together: the last piece
    # of each block is held back until the next block shows whether
    # its first run is the same letter.
    if len(data) <= 16384:
        return encode_block(data)
    parts = []
    pending = None
    for pos in range(0, len(data), 16384):
        out = encode_block(data[pos:pos + 16384])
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
