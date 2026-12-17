# SPDX-License-Identifier: MIT
"""In-process timing of main.run() plus per-puzzle search-node counts.

Usage: python3 tools/profile.py <reps> <case.in> [<case.in> ...]

Startup noise is left out, so this is the loop to iterate the solver on; use
tools/bench.py for the number the grader would see.
"""

import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    reps = int(sys.argv[1])
    main_mod = load(os.path.join(ROOT, "main.py"), "entry_main")
    gen = load(os.path.join(HERE, "gen.py"), "gen_tool")
    total = 0.0
    for path in sys.argv[2:]:
        data = open(path, "rb").read()
        best = 1e9
        for _ in range(reps):
            t0 = time.process_time()
            main_mod.run(data)
            best = min(best, time.process_time() - t0)
        total += best
        nums = [int(x) for x in data.split()]
        pos = 1
        nodes = []
        for _ in range(nums[0]):
            n = nums[pos]
            k = nums[pos + 1]
            pos += 2
            grid = nums[pos:pos + n * n]
            pos += n * n
            cons = []
            for _ in range(k):
                cons.append((nums[pos] * n + nums[pos + 1],
                             nums[pos + 2] * n + nums[pos + 3]))
                pos += 4
            nodes.append((gen.count_solutions(n, grid, cons, 1)[1], n))
        nodes.sort(reverse=True)
        print("%-22s solve %.4f s   nodes total %6d  worst %s"
              % (os.path.basename(path), best, sum(x for x, _ in nodes),
                 nodes[:5]))
    print("TOTAL solve %.4f s" % total)


if __name__ == "__main__":
    main()
