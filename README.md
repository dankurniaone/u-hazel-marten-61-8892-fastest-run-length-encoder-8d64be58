# Fastest Run-Length Encoder

[![make.fun](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/dankurniaone/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/rank.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/dankurniaone/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/reward.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

[Bounty page](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

Reads one line of lowercase letters and writes its run-length encoding, so `aaabbc` becomes `a3b2c1`. The input file sits in the directory named by `MAKEFUN_INPUT_DIR` (or `/input`), and the answer goes to the matching `.out` file in `MAKEFUN_OUTPUT_DIR` (or `/output`).

## How it goes fast

A plain loop in Python touches every letter, and `itertools.groupby` still does Python-level work for every run. This entry skips both. It reads a block of the line as one big integer, one byte per letter. XORing that integer with a shifted copy of itself gives the xor of two neighbouring letters in each byte, which is zero exactly where a run continues. Since letters run from a to z, a nonzero byte there is small, so adding a fixed pattern sets the high bit of each byte exactly at a run start. From there a handful of big-integer operations work on every byte lane at once: they mark the run starts, count each run by doubling a cap up to 16, and keep only the letter at each start and the count at each end. Deleting the zero bytes left behind gives the pieces in order.

Counts of 10 and up are rare next to the short runs, so they leave a marker byte in the digit stream. The output is split on the markers and rejoined with the real counts. A run of 16 or more is one of those markers, and its exact length comes from the stretch of continuation bytes. When long runs fill much of a block, they are cut out first and only the short-run stretches between them go through the machinery, so the long stretches never pay for passes they do not need.

Blocks are 8 KiB, which keeps the big integers cache-sized and lets the allocator reuse the same pages. A run cut by a block boundary gets merged back together before the pieces are joined. A block with no repeated neighbour, a block that is one single run, and a whole line that is one single run all take a short path.

## Checking it

The public examples give `a3b2c1`, `a1b1c1d1` and `z10`. Beyond those, the encoder was fuzzed against a plain reference loop on over 8,000 generated lines: random letters over alphabets of 1, 2, 3 and 26 letters, random run lengths, runs sitting on the digit boundaries at 9, 10, 99 and 100, runs crossing block boundaries, and a single run of 900,000 letters. No mismatches. On locally generated lines matching the shapes the rules describe for the hidden tests, this version runs about a quarter faster than the first entry.
