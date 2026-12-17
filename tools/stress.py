# SPDX-License-Identifier: MIT
"""Check main.py's answers on generated batches, two independent ways.

For every puzzle in every <dir>/*.in:
  1. the answer is re-checked against the rules from scratch -- every row and
     column a permutation of 1..N, every given kept, every inequality true;
  2. the answer is compared with the Latin square the puzzle was made from,
     read from the matching .sol file.

Usage: python3 tools/stress.py <dir> [<dir> ...]
"""

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = "/tmp/stress"


def parse(path):
    nums = open(path).read().split()
    pos = 1
    puzzles = []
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
        puzzles.append((n, grid, cons))
    return puzzles


def check(n, grid, cons, ans):
    want = set(range(1, n + 1))
    for r in range(n):
        if set(ans[r * n:r * n + n]) != want:
            return "row %d not a permutation" % r
    for c in range(n):
        if set(ans[c::n]) != want:
            return "col %d not a permutation" % c
    for i in range(n * n):
        if grid[i] and grid[i] != ans[i]:
            return "given at %d changed" % i
    for a, b in cons:
        if not ans[a] < ans[b]:
            return "inequality %d<%d broken" % (a, b)
    return None


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK + "/out")
    bad = 0
    total = 0
    for d in sys.argv[1:]:
        for nm in sorted(os.listdir(d)):
            if not nm.endswith(".in"):
                continue
            cid = nm[:-3]
            indir = os.path.join(WORK, "in-" + cid)
            os.makedirs(indir, exist_ok=True)
            shutil.copy(os.path.join(d, nm), os.path.join(indir, nm))
            env = dict(os.environ)
            env["MAKEFUN_INPUT_DIR"] = indir
            env["MAKEFUN_OUTPUT_DIR"] = WORK + "/out"
            subprocess.run(
                ["python3.13", "-P", "-s", os.path.join(ROOT, "main.py")],
                env=env, cwd="/", check=True)
            got = [int(x) for x in
                   open(WORK + "/out/" + cid + ".out").read().split()]
            puzzles = parse(os.path.join(d, nm))
            solpath = os.path.join(d, cid + ".sol")
            truth = None
            if os.path.exists(solpath):
                truth = [int(x) for x in open(solpath).read().split()]
            need = sum(n * n for n, _, _ in puzzles)
            if len(got) != need:
                print(cid, "WRONG LENGTH", len(got), "want", need)
                bad += 1
                continue
            pos = 0
            for idx, (n, grid, cons) in enumerate(puzzles):
                ans = got[pos:pos + n * n]
                err = check(n, grid, cons, ans)
                if err is None and truth is not None:
                    if ans != truth[pos:pos + n * n]:
                        err = "differs from the generator's square"
                pos += n * n
                total += 1
                if err:
                    print(cid, "puzzle", idx, "N=%d" % n, "BAD:", err)
                    bad += 1
            print(cid, "%d puzzles checked" % len(puzzles))
    print("STRESS: %d puzzles, %d bad" % (total, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
