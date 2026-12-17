# SPDX-License-Identifier: MIT
"""Bench alternative propagators against main.py's, on real batches.

Usage: python3 tools/variants.py <reps> <case.in> [<case.in> ...]

v0  main.py as it stands (naked singles + inequality bounds)
v1  + hidden singles in every row and column at each fixed point
v2  + hidden singles, but only over the rows and columns a change touched
"""

import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

POP = bytes(d.bit_count() for d in range(512))
LOWCUT = [511] + [511 ^ (((d & -d) << 1) - 1) for d in range(1, 512)]
HIGHCUT = [0] + [(1 << (d.bit_length() - 1)) - 1 for d in range(1, 512)]
_PEERS = {}
_LINES = {}


def peers_for(n):
    p = _PEERS.get(n)
    if p is None:
        p = []
        for r in range(n):
            for c in range(n):
                p.append(tuple([r * n + j for j in range(n) if j != c]
                               + [j * n + c for j in range(n) if j != r]))
        _PEERS[n] = p
    return p


def lines_for(n):
    """(all lines, line indices of each cell) for the hidden-single scan."""
    v = _LINES.get(n)
    if v is None:
        lines = [tuple(range(r * n, r * n + n)) for r in range(n)]
        lines += [tuple(range(c, n * n, n)) for c in range(n)]
        of = [(r, n + c) for r in range(n) for c in range(n)]
        v = (lines, of)
        _LINES[n] = v
    return v


def solve_hs(n, dom, gt, lt, dirty_only):
    peers = peers_for(n)
    lines, lineof = lines_for(n)
    pop = POP
    lowcut = LOWCUT
    highcut = HIGHCUT
    nn = n * n
    full = (1 << (n + 1)) - 2
    queue = list(range(nn))
    stack = []
    nodes = 0
    while True:
        ok = True
        dirty = set(range(2 * n))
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
                            if dirty_only:
                                a, b = lineof[j]
                                dirty.add(a)
                                dirty.add(b)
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
                        if dirty_only:
                            x, y = lineof[b]
                            dirty.add(x)
                            dirty.add(y)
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
                        if dirty_only:
                            x, y = lineof[a]
                            dirty.add(x)
                            dirty.add(y)
                if not ok:
                    break
            if not ok:
                break
            # hidden singles
            scan = dirty if dirty_only else range(2 * n)
            changed = False
            for li in scan:
                once = 0
                more = 0
                for i in lines[li]:
                    d = dom[i]
                    more |= once & d
                    once |= d
                if once != full:
                    ok = False
                    break
                hs = once & ~more
                if hs:
                    for i in lines[li]:
                        d = dom[i]
                        h = d & hs
                        if h and h != d:
                            if pop[h] != 1:
                                ok = False
                                break
                            dom[i] = h
                            queue.append(i)
                            changed = True
                    if not ok:
                        break
            if not ok or not changed:
                break
            dirty = set()
        if ok:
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
                return dom, nodes
            nodes += 1
            d = dom[best]
            v = d & -d
            alt = dom[:]
            alt[best] = d ^ v
            stack.append((alt, best))
            dom[best] = v
            queue = [best]
        else:
            if not stack:
                return None, nodes
            dom, i = stack.pop()
            queue = [i]


def linebits_for(n, _c={}):
    """linebit[i] = bit of cell i's row | bit of its column, for dirty marking."""
    v = _c.get(n)
    if v is None:
        v = [(1 << r) | (1 << (n + c)) for r in range(n) for c in range(n)]
        _c[n] = v
    return v


def solve_v3(n, dom, gt, lt):
    """Dirty lines as one integer, and the cell-locating pass only runs when a
    value's single home is a cell that is not settled yet."""
    peers = peers_for(n)
    lines, _ = lines_for(n)
    linebit = linebits_for(n)
    pop = POP
    lowcut = LOWCUT
    highcut = HIGHCUT
    nn = n * n
    nl = 2 * n
    full = (1 << (n + 1)) - 2
    allline = (1 << nl) - 1
    queue = list(range(nn))
    stack = []
    nodes = 0
    while True:
        ok = True
        dirty = allline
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
                        if h and h != d:
                            if pop[h] != 1:
                                ok = False
                                break
                            dom[i] = h
                            queue.append(i)
                            dirty |= linebit[i]
                    if not ok:
                        break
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
                    if c == 2:
                        break
            if best < 0:
                return dom, nodes
            nodes += 1
            d = dom[best]
            v = d & -d
            alt = dom[:]
            alt[best] = d ^ v
            stack.append((alt, best))
            dom[best] = v
            queue = [best]
        else:
            if not stack:
                return None, nodes
            dom, i = stack.pop()
            queue = [i]


def solve_v4(n, dom, gt, lt, queue):
    """v3, plus: a branch dirties only the branched cell's two lines, and the
    first queue holds only the givens and the cells an inequality names."""
    peers = peers_for(n)
    lines, _ = lines_for(n)
    linebit = linebits_for(n)
    pop = POP
    lowcut = LOWCUT
    highcut = HIGHCUT
    nn = n * n
    nl = 2 * n
    full = (1 << (n + 1)) - 2
    dirty = (1 << nl) - 1
    stack = []
    nodes = 0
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
                        if h and h != d:
                            if pop[h] != 1:
                                ok = False
                                break
                            dom[i] = h
                            queue.append(i)
                            dirty |= linebit[i]
                    if not ok:
                        break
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
                    if c == 2:
                        break
            if best < 0:
                return dom, nodes
            nodes += 1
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
                return None, nodes
            dom, i = stack.pop()
            queue = [i]
            dirty = linebit[i]


def slices_for(n, _c={}):
    """slice objects picking out row l (l < n) or column l - n of dom."""
    v = _c.get(n)
    if v is None:
        v = [slice(r * n, r * n + n) for r in range(n)]
        v += [slice(c, n * n, n) for c in range(n)]
        _c[n] = v
    return v


def solve_v5(n, dom, gt, lt, queue, use_multi=True):
    """v4, with the line scan reading its cells as one list slice."""
    peers = peers_for(n)
    lines, _ = lines_for(n)
    linebit = linebits_for(n)
    slices = slices_for(n)
    pop = POP
    lowcut = LOWCUT
    highcut = HIGHCUT
    nn = n * n
    nl = 2 * n
    full = (1 << (n + 1)) - 2
    dirty = (1 << nl) - 1
    stack = []
    nodes = 0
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
            todo = dirty
            dirty = 0
            for li in range(nl):
                if not (todo >> li) & 1:
                    continue
                once = 0
                more = 0
                multi = 0
                if use_multi:
                    for d in dom[slices[li]]:
                        more |= once & d
                        once |= d
                        if d & (d - 1):
                            multi |= d
                    if once != full:
                        ok = False
                        break
                    hs = once & ~more & multi
                else:
                    for d in dom[slices[li]]:
                        more |= once & d
                        once |= d
                    if once != full:
                        ok = False
                        break
                    hs = once & ~more
                if hs:
                    for i in lines[li]:
                        d = dom[i]
                        h = d & hs
                        if h and h != d:
                            if pop[h] != 1:
                                ok = False
                                break
                            dom[i] = h
                            queue.append(i)
                            dirty |= linebit[i]
                    if not ok:
                        break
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
                    if c == 2:
                        break
            if best < 0:
                return dom, nodes
            nodes += 1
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
                return None, nodes
            dom, i = stack.pop()
            queue = [i]
            dirty = linebit[i]


def parse(data):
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
        q0 = [i for i in range(nn) if dom[i] != full]
        for _ in range(k):
            a = nums[pos] * n + nums[pos + 1]
            b = nums[pos + 2] * n + nums[pos + 3]
            pos += 4
            gt[a] = gt[a] + (b,)
            lt[b] = lt[b] + (a,)
            q0.append(a)
            q0.append(b)
        out.append((n, dom, gt, lt, q0))
    return out


def main():
    reps = int(sys.argv[1])
    spec = importlib.util.spec_from_file_location("em", os.path.join(ROOT, "main.py"))
    em = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(em)

    runners = [
        ("v4 now     ", lambda p: (em.solve(p[0], p[1][:], p[2], p[3], p[4][:]), 0)),
        ("v5 slice   ", lambda p: solve_v5(p[0], p[1][:], p[2], p[3], p[4][:])),
        ("v6 no-multi", lambda p: solve_v5(p[0], p[1][:], p[2], p[3], p[4][:], False)),
    ]
    tot = {name: 0.0 for name, _ in runners}
    nod = {name: 0 for name, _ in runners}
    for path in sys.argv[2:]:
        puzzles = parse(open(path, "rb").read())
        line = [os.path.basename(path)[:-3].ljust(20)]
        for name, fn in runners:
            best = 1e9
            nodes = 0
            for _ in range(reps):
                t0 = time.process_time()
                nodes = 0
                for p in puzzles:
                    res = fn(p)
                    if res[0] is None:
                        raise SystemExit("no solution in " + path)
                    nodes += res[1]
                best = min(best, time.process_time() - t0)
            tot[name] += best
            nod[name] += nodes
            line.append("%s %.4f/%dn" % (name, best, nodes))
        print("  ".join(line))
    print()
    for name, _ in runners:
        print("%s TOTAL %.4f s  %d nodes" % (name, tot[name], nod[name]))


if __name__ == "__main__":
    main()
