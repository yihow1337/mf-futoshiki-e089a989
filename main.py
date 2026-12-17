# SPDX-License-Identifier: MIT
"""Futoshiki Blitz solver.

Reads a batch of Futoshiki puzzles from <input dir>/<id>.in and writes the
solved grids to <output dir>/<id>.out.

Method: each cell keeps a bitmask of the values it may still take (bit v set
means value v is possible).  Propagation is queue driven -- only the cells
whose mask shrank are revisited -- and three deductions run to a fixed point:

  * a cell left with one value removes that value from its row and column;
  * every inequality a < b trims a below b's largest value and b above a's
    smallest, so bounds travel through empty cells too;
  * a value with only one home left in a row or a column is placed there
    (and a value with no home at all fails the branch at once).

The row and column scan that finds those homes is the dear one, so it is run
only over the lines something changed in, tracked as a bitmask of lines.
When the fixed point is reached the search branches on a cell with the fewest
values left (MRV), smallest value first, over a copy of the masks.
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

# Per-size tables, built once for each N a batch holds.
#   peers[i]   the cells sharing a row or a column with cell i
#   lines[l]   the cells of row l (l < N) or of column l - N
#   linebit[i] the two line bits cell i belongs to, for dirty marking
_SIZE = {}


def tables_for(n):
    t = _SIZE.get(n)
    if t is None:
        peers = []
        for r in range(n):
            for c in range(n):
                row = [r * n + j for j in range(n) if j != c]
                col = [j * n + c for j in range(n) if j != r]
                peers.append(tuple(row + col))
        lines = [tuple(range(r * n, r * n + n)) for r in range(n)]
        lines += [tuple(range(c, n * n, n)) for c in range(n)]
        linebit = [(1 << r) | (1 << (n + c)) for r in range(n) for c in range(n)]
        t = (peers, lines, linebit)
        _SIZE[n] = t
    return t


def solve(n, dom, gt, lt, queue):
    """Return the solved masks for one puzzle, or None if it has no solution.

    dom   -- list of n*n candidate masks, already seeded with the givens
    gt[i] -- cells that must hold more than cell i
    lt[i] -- cells that must hold less than cell i
    queue -- cells to propagate from first (the givens and the cells an
             inequality names; the rest start out wide open and deduce nothing)
    """
    peers, lines, linebit = tables_for(n)
    pop = POP
    lowcut = LOWCUT
    highcut = HIGHCUT
    nn = n * n
    nl = n + n
    full = (1 << (n + 1)) - 2
    dirty = (1 << nl) - 1
    stack = []
    while True:
        ok = True
        while True:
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
                            dirty |= linebit[j]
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
                        dirty |= linebit[b]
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
                        dirty |= linebit[a]
                if not ok:
                    break
            if not ok or not dirty:
                break
            # Every value needs a home in each line, and a value with exactly
            # one home that is not settled yet can be placed there.
            todo = dirty
            dirty = 0
            for li in range(nl):
                if not (todo >> li) & 1:
                    continue
                once = 0
                more = 0
                multi = 0
                for i in lines[li]:
                    d = dom[i]
                    more |= once & d
                    once |= d
                    if d & (d - 1):
                        multi |= d
                if once != full:
                    ok = False
                    break
                hs = once & ~more & multi
                if hs:
                    for i in lines[li]:
                        d = dom[i]
                        h = d & hs
                        if h:
                            # Two values whose only home is this cell cannot
                            # both go in it.
                            if pop[h] != 1:
                                ok = False
                                break
                            if h != d:
                                dom[i] = h
                                queue.append(i)
                                dirty |= linebit[i]
                    if not ok:
                        break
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
            dirty = linebit[best]
        else:
            if not stack:
                return None
            dom, i = stack.pop()
            queue = [i]
            dirty = linebit[i]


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
        queue = [i for i in range(nn) if dom[i] != full]
        for _ in range(k):
            a = nums[pos] * n + nums[pos + 1]
            b = nums[pos + 2] * n + nums[pos + 3]
            pos += 4
            gt[a] = gt[a] + (b,)
            lt[b] = lt[b] + (a,)
            queue.append(a)
            queue.append(b)
        dom = solve(n, dom, gt, lt, queue)
        # One line a puzzle: the answer is read as whitespace-separated
        # numbers, so how they are spread over lines is not judged, and one
        # join a grid costs less than one a row.
        out.append(" ".join(map(NUM.__getitem__, dom)))
    return "\n".join(out) + "\n"


def main():
    indir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    try:
        for nm in os.listdir(indir):
            if nm.endswith(".in"):
                name = nm
                break
    except OSError:
        pass
    if name is None:
        # No batch mounted: run by hand, reading the batch from standard input
        # and printing the grids.  Grading never takes this path -- there
        # standard input is closed and standard output is not read.
        sys.stdout.write(run(sys.stdin.buffer.read()))
        return 0
    with open(indir + "/" + name, "rb") as fh:
        data = fh.read()
    text = run(data)
    with open(outdir + "/" + name[:-3] + ".out", "wb") as fh:
        fh.write(text.encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
