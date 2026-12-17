# SPDX-License-Identifier: MIT
"""Generate Futoshiki test files the way RULES.txt says the hidden ones were made.

A random Latin square; inequalities read off it between some neighbouring
pairs (smaller cell written first); some of its cells as givens; givens added
until the square is the only solution; then clues removed one at a time in a
random order, each only if the puzzle keeps exactly one solution.

Writes <out>.in (the batch) and <out>.sol (the squares it was made from, so a
solver's answer can be compared with the truth, not just re-checked).

Usage: python3 tools/gen.py <outdir>
"""

import os
import random
import sys


def rand_latin(n, rnd):
    """A random Latin square by randomized row-by-row backtracking."""
    while True:
        rows = []
        colused = [0] * n
        ok = True
        for r in range(n):
            placed = _fill_row(n, colused, rnd)
            if placed is None:
                ok = False
                break
            rows.append(placed)
            for c in range(n):
                colused[c] |= 1 << placed[c]
        if ok:
            return rows


def _fill_row(n, colused, rnd):
    row = [0] * n
    used = 0
    order = list(range(n))
    rnd.shuffle(order)

    def rec(k):
        nonlocal used
        if k == n:
            return True
        c = order[k]
        vals = [v for v in range(1, n + 1)
                if not (used >> v) & 1 and not (colused[c] >> v) & 1]
        rnd.shuffle(vals)
        for v in vals:
            row[c] = v
            used |= 1 << v
            if rec(k + 1):
                return True
            used &= ~(1 << v)
        return False

    if rec(0):
        return row
    return None


# ----------------------------------------------------------- solution count
def count_solutions(n, grid, cons, limit=2):
    """Count solutions, stopping at `limit`.  Returns (count, nodes)."""
    nn = n * n
    full = (1 << (n + 1)) - 2
    dom = [full if v == 0 else 1 << v for v in grid]
    gt = [[] for _ in range(nn)]
    lt = [[] for _ in range(nn)]
    for a, b in cons:
        gt[a].append(b)
        lt[b].append(a)
    peers = []
    for r in range(n):
        for c in range(n):
            peers.append(tuple([r * n + j for j in range(n) if j != c]
                               + [j * n + c for j in range(n) if j != r]))
    pop = [bin(d).count("1") for d in range(512)]
    found = 0
    nodes = 0
    stack = []
    queue = list(range(nn))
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
            low = d & -d
            cut = 511 ^ ((low << 1) - 1)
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
            cut = (1 << (d.bit_length() - 1)) - 1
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
            best = -1
            bc = 99
            for i in range(nn):
                c = pop[dom[i]]
                if 1 < c < bc:
                    bc = c
                    best = i
            if best < 0:
                found += 1
                if found >= limit:
                    return found, nodes
                ok = False
            else:
                nodes += 1
                d = dom[best]
                v = d & -d
                alt = dom[:]
                alt[best] = d ^ v
                stack.append((alt, best))
                dom[best] = v
                queue = [best]
                continue
        if not stack:
            return found, nodes
        dom, i = stack.pop()
        queue = [i]


def neighbour_pairs(n):
    pairs = []
    for r in range(n):
        for c in range(n):
            if c + 1 < n:
                pairs.append((r * n + c, r * n + c + 1))
            if r + 1 < n:
                pairs.append((r * n + c, (r + 1) * n + c))
    return pairs


def make_puzzle(n, rnd, ineq_frac, given_frac, minimal=True):
    sq = rand_latin(n, rnd)
    flat = [sq[r][c] for r in range(n) for c in range(n)]
    cons = []
    for a, b in neighbour_pairs(n):
        if rnd.random() < ineq_frac:
            cons.append((a, b) if flat[a] < flat[b] else (b, a))
    grid = [0] * (n * n)
    for i in range(n * n):
        if rnd.random() < given_frac:
            grid[i] = flat[i]
    # add givens until the square is the only solution
    while True:
        cnt, _ = count_solutions(n, grid, cons, 2)
        if cnt == 1:
            break
        empties = [i for i in range(n * n) if grid[i] == 0]
        if not empties:
            raise RuntimeError("full grid not unique")
        i = rnd.choice(empties)
        grid[i] = flat[i]
    if minimal:
        clues = [("g", i) for i in range(n * n) if grid[i]]
        clues += [("c", i) for i in range(len(cons))]
        rnd.shuffle(clues)
        for kind, idx in clues:
            if kind == "g":
                grid[idx] = 0
                cnt, _ = count_solutions(n, grid, [c for c in cons if c], 2)
                if cnt != 1:
                    grid[idx] = flat[idx]
            else:
                keep = cons[idx]
                cons[idx] = None
                cnt, _ = count_solutions(n, grid, [c for c in cons if c], 2)
                if cnt != 1:
                    cons[idx] = keep
        cons = [c for c in cons if c]
    nodes = count_solutions(n, grid, cons, 1)[1]
    return n, grid, cons, flat, nodes


def render(puzzles):
    out = [str(len(puzzles))]
    sols = []
    for n, grid, cons, flat, _ in puzzles:
        out.append("%d %d" % (n, len(cons)))
        for r in range(n):
            out.append(" ".join(str(x) for x in grid[r * n:r * n + n]))
        for a, b in cons:
            out.append("%d %d %d %d" % (a // n, a % n, b // n, b % n))
        for r in range(n):
            sols.append(" ".join(str(x) for x in flat[r * n:r * n + n]))
    return "\n".join(out) + "\n", "\n".join(sols) + "\n"


def hardest(n, rnd, ineq_frac, given_frac, tries, minimal=True):
    """Make `tries` puzzles and keep the one needing the most branching."""
    best = None
    for _ in range(tries):
        p = make_puzzle(n, rnd, ineq_frac, given_frac, minimal)
        if best is None or p[4] > best[4]:
            best = p
    return best


def main():
    outdir = sys.argv[1]
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    os.makedirs(outdir, exist_ok=True)
    rnd = random.Random(20261217)

    specs = [
        # (name, builder)
        ("g01-8x8-many-ineq", lambda: [make_puzzle(8, rnd, 0.45, 0.05)
                                       for _ in range(20)]),
        ("g02-mixed-some-free", lambda: [
            make_puzzle(rnd.choice([5, 6, 7, 8]), rnd,
                        0.0 if rnd.random() < 0.33 else 0.25, 0.1)
            for _ in range(30)]),
        ("g03-78-more-givens", lambda: [
            make_puzzle(rnd.choice([7, 8]), rnd, 0.06, 0.35, minimal=False)
            for _ in range(25)]),
        ("g04-8x8", lambda: [make_puzzle(8, rnd, 0.2, 0.1) for _ in range(30)]),
        ("g05-mostly-7", lambda: [
            make_puzzle(7 if rnd.random() < 0.7 else rnd.choice([5, 6, 8]),
                        rnd, 0.22, 0.12) for _ in range(30)]),
        ("g06-8x8-long-search", lambda: [hardest(8, rnd, 0.18, 0.08, 4)
                                         for _ in range(8)]),
        ("g07-extra-clues", lambda: [
            make_puzzle(rnd.choice([6, 7, 8]), rnd, 0.3, 0.3, minimal=False)
            for _ in range(25)]),
        ("g08-any-size", lambda: [
            make_puzzle(rnd.choice([4, 5, 6, 7, 8]), rnd, 0.25, 0.1)
            for _ in range(30)]),
        ("g09-minimal", lambda: [
            make_puzzle(rnd.choice([5, 6, 7, 8]), rnd, 0.2, 0.08)
            for _ in range(22)]),
        ("g10-minimal2", lambda: [
            make_puzzle(rnd.choice([5, 6, 7, 8]), rnd, 0.3, 0.08)
            for _ in range(22)]),
    ]
    for name, build in specs:
        if only and not name.startswith(only):
            continue
        # one seed per file, so a single file can be rebuilt on its own
        rnd.seed(20261217 + sum(ord(ch) for ch in name) * 7919)
        puzzles = build()
        # every file also holds two 8x8 puzzles that still need a guess
        puzzles += [hardest(8, rnd, 0.18, 0.08, 4) for _ in range(2)]
        rnd.shuffle(puzzles)
        txt, sol = render(puzzles)
        with open(os.path.join(outdir, name + ".in"), "w") as fh:
            fh.write(txt)
        with open(os.path.join(outdir, name + ".sol"), "w") as fh:
            fh.write(sol)
        print(name, len(puzzles), "puzzles, max nodes",
              max(p[4] for p in puzzles), "total nodes",
              sum(p[4] for p in puzzles))


if __name__ == "__main__":
    main()
