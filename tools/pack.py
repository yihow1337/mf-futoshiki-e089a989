# SPDX-License-Identifier: MIT
"""Pack the hardest generated puzzles into one worst-case batch.

The hidden tests hold up to 32 puzzles, so the cap has to survive 32 of the
hardest puzzles at once.  This ranks every puzzle of every <dir>/*.in by the
branching a solver needs for it and writes the worst 32 as one batch, with
its .sol beside it.

Usage: python3 tools/pack.py <dir> <out.in> [count]
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gen  # noqa: E402


def read(path, solpath):
    nums = open(path).read().split()
    sol = open(solpath).read().split() if os.path.exists(solpath) else None
    pos = 1
    spos = 0
    out = []
    for _ in range(int(nums[0])):
        n = int(nums[pos])
        k = int(nums[pos + 1])
        pos += 2
        grid = [int(x) for x in nums[pos:pos + n * n]]
        pos += n * n
        cons = []
        for _ in range(k):
            r1, c1, r2, c2 = (int(x) for x in nums[pos:pos + 4])
            pos += 4
            cons.append((r1 * n + c1, r2 * n + c2))
        flat = None
        if sol is not None:
            flat = [int(x) for x in sol[spos:spos + n * n]]
            spos += n * n
        out.append((n, grid, cons, flat, gen.count_solutions(n, grid, cons, 1)[1]))
    return out


def main():
    d = sys.argv[1]
    outpath = sys.argv[2]
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 32
    allp = []
    for nm in sorted(os.listdir(d)):
        if nm.endswith(".in"):
            allp += read(os.path.join(d, nm), os.path.join(d, nm[:-3] + ".sol"))
    allp.sort(key=lambda p: -p[4])
    pick = allp[:count]
    print("packed %d puzzles, nodes %d..%d, total %d"
          % (len(pick), pick[-1][4], pick[0][4], sum(p[4] for p in pick)))
    txt, sol = gen.render(pick)
    with open(outpath, "w") as fh:
        fh.write(txt)
    with open(outpath[:-3] + ".sol", "w") as fh:
        fh.write(sol)


if __name__ == "__main__":
    main()
