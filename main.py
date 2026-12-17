# SPDX-License-Identifier: MIT
"""Futoshiki Blitz solver.

Reads a batch of Futoshiki puzzles from <input dir>/<id>.in and writes the
solved grids to <output dir>/<id>.out.

Method: each cell keeps a bitmask of the values it may still take (bit v set
means value v is possible).  Propagation is queue driven -- only the cells
whose mask shrank are revisited.  A cell left with one value removes that
value from its row and its column; every inequality a < b trims a below b's
largest value and b above a's smallest, so bounds travel through empty cells
too.  When propagation reaches a fixed point the search branches on a cell
with the fewest values left (MRV), smallest value first.
"""

import os
import sys

# ---------------------------------------------------------------- tables
# Masks only ever hold bits 1..8, so 9 bits (plus the unused bit 0) is the
# whole universe: 511.
_U = 511

# POP[d] = number of values still open in mask d.
POP = bytes(bin(d).count("1") for d in range(512))
# LOWCUT[d]: drop every value <= the smallest value in d (used on the larger
# side of an inequality).
LOWCUT = [_U] + [_U ^ (((d & -d) << 1) - 1) for d in range(1, 512)]
# HIGHCUT[d]: keep only values < the largest value in d (used on the smaller
# side of an inequality).
HIGHCUT = [0] + [(1 << (d.bit_length() - 1)) - 1 for d in range(1, 512)]
# NUM[1 << v] = the decimal text of v, for writing a solved cell out.
NUM = [""] * 512
for _v in range(1, 9):
    NUM[1 << _v] = str(_v)

# peers[N][i] = the cells sharing a row or a column with cell i.
_PEERS = {}


def peers_for(n):
    p = _PEERS.get(n)
    if p is None:
        p = []
        for r in range(n):
            for c in range(n):
                row = [r * n + j for j in range(n) if j != c]
                col = [j * n + c for j in range(n) if j != r]
                p.append(tuple(row + col))
        _PEERS[n] = p
    return p


def solve(n, dom, gt, lt):
    """Return the solved masks for one puzzle, or None if it has no solution.

    dom  -- list of n*n candidate masks, already seeded with the givens
    gt[i] -- cells that must hold more than cell i
    lt[i] -- cells that must hold less than cell i
    """
    peers = peers_for(n)
    pop = POP
    lowcut = LOWCUT
    highcut = HIGHCUT
    nn = n * n
    queue = list(range(nn))
    stack = []
    while True:
        ok = True
        while queue:
            i = queue.pop()
            d = dom[i]
            if pop[d] == 1:
                for j in peers[i]:
                    dj = dom[j]
                    if dj & d:
                        dj ^= d
                        if not dj:
                            ok = False
                            break
                        dom[j] = dj
                        queue.append(j)
                if not ok:
                    break
            cut = lowcut[d]
            for b in gt[i]:
                db = dom[b]
                nb = db & cut
                if nb != db:
                    if not nb:
                        ok = False
                        break
                    dom[b] = nb
                    queue.append(b)
            if not ok:
                break
            cut = highcut[d]
            for a in lt[i]:
                da = dom[a]
                na = da & cut
                if na != da:
                    if not na:
                        ok = False
                        break
                    dom[a] = na
                    queue.append(a)
            if not ok:
                break
        if ok:
            # most constrained open cell
            best = -1
            bc = 99
            for i in range(nn):
                c = pop[dom[i]]
                if 1 < c < bc:
                    bc = c
                    best = i
                    if c == 2:
                        break
            if best < 0:
                return dom
            d = dom[best]
            v = d & -d
            alt = dom[:]
            alt[best] = d ^ v
            stack.append((alt, best))
            dom[best] = v
            queue = [best]
        else:
            if not stack:
                return None
            dom, i = stack.pop()
            queue = [i]


def run(data):
    """Solve every puzzle in one batch file and return the answer text."""
    nums = list(map(int, data.split()))
    pos = 1
    out = []
    for _ in range(nums[0]):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        nn = n * n
        full = (1 << (n + 1)) - 2
        dom = [full if v == 0 else 1 << v for v in nums[pos:pos + nn]]
        pos += nn
        gt = [()] * nn
        lt = [()] * nn
        for _ in range(k):
            a = nums[pos] * n + nums[pos + 1]
            b = nums[pos + 2] * n + nums[pos + 3]
            pos += 4
            gt[a] = gt[a] + (b,)
            lt[b] = lt[b] + (a,)
        dom = solve(n, dom, gt, lt)
        for r in range(0, nn, n):
            out.append(" ".join([NUM[d] for d in dom[r:r + n]]))
    return "\n".join(out) + "\n"


def main():
    indir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    for nm in os.listdir(indir):
        if nm.endswith(".in"):
            name = nm
            break
    if name is None:
        return 1
    with open(indir + "/" + name, "rb") as fh:
        data = fh.read()
    text = run(data)
    with open(outdir + "/" + name[:-3] + ".out", "wb") as fh:
        fh.write(text.encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
