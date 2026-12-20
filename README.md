# Fastest Run-Length Encoder

[![make.fun](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/dankurniaone/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/rank.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/dankurniaone/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/reward.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

[Bounty page](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

Reads one line of lowercase letters and writes its run-length encoding, so `aaabbc` becomes `a3b2c1`. The input file sits in the directory named by `MAKEFUN_INPUT_DIR` (or `/input`), and the answer goes to the matching `.out` file in `MAKEFUN_OUTPUT_DIR` (or `/output`).

## How it goes fast

A plain loop in Python touches every letter, and `itertools.groupby` still does Python-level work for every run. This entry skips both. It reads a block of the line as one big integer, one byte per letter. XORing that integer with a shifted copy of itself gives a byte that is zero exactly where a run continues and nonzero where a run starts. From there a handful of big-integer operations work on every byte lane at once: they mark the run starts, count each run by doubling a cap until it covers the longest run in the block, and then keep only the letter at each start and the count at each end. Deleting the zero bytes left behind gives the pieces in order, and digit tables turn the counts into text.

Blocks are 16 KiB, which keeps the big integers cache-sized and lets the allocator reuse the same pages. A run cut by a block boundary gets merged back together before the pieces are joined. Runs longer than 99 letters are cut out of a block and written on their own, so the digit tables only ever see counts up to 99. A block with no repeated neighbour, and a block that is one single run, both take a short path.

## Checking it

The public examples give `a3b2c1`, `a1b1c1d1` and `z10`. Beyond those, the encoder was fuzzed against a plain reference loop on thousands of generated lines: random letters over alphabets of 1, 2, 3 and 26 letters, random run lengths, and runs sitting on every digit boundary from 9 and 10 up to 99,999 and 100,000, plus a single run of 900,000 letters. No mismatches.
