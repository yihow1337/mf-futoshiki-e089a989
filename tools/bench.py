# SPDX-License-Identifier: MIT
"""Run main.py the way the grader does and report wall and CPU time.

Usage: python3 tools/bench.py <reps> <case.in> [<case.in> ...]

Each case is staged in its own directory, main.py is run as
`python3.13 -P -s main.py` with MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR set,
and the child's own CPU time (user + system, so the interpreter's start-up
counts) is read with os.wait4.  Outputs are compared against
kit/examples/reference/<id>.out when that file exists.
"""

import os
import shutil
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KITREF = os.path.join(os.path.dirname(ROOT), "kit", "examples", "reference")
WORK = "/tmp/bench"


def one_run(indir, outdir):
    env = dict(os.environ)
    env["MAKEFUN_INPUT_DIR"] = indir
    env["MAKEFUN_OUTPUT_DIR"] = outdir
    t0 = time.perf_counter()
    pid = os.fork()
    if pid == 0:
        os.chdir("/")
        os.execve(
            "/usr/bin/python3.13",
            ["python3.13", "-P", "-s", os.path.join(ROOT, "main.py")],
            env,
        )
        os._exit(127)
    _, status, ru = os.wait4(pid, 0)
    wall = time.perf_counter() - t0
    cpu = ru.ru_utime + ru.ru_stime
    return wall, cpu, status


def main():
    reps = int(sys.argv[1])
    cases = sys.argv[2:]
    shutil.rmtree(WORK, ignore_errors=True)
    total_cpu = 0.0
    worst_wall = 0.0
    for path in cases:
        cid = os.path.basename(path)[:-3]
        indir = os.path.join(WORK, "in-" + cid)
        outdir = os.path.join(WORK, "out-" + cid)
        os.makedirs(indir)
        os.makedirs(outdir)
        shutil.copy(path, os.path.join(indir, cid + ".in"))
        walls = []
        cpus = []
        for _ in range(reps):
            wall, cpu, status = one_run(indir, outdir)
            if status:
                print(cid, "FAILED status", status)
                return 1
            walls.append(wall)
            cpus.append(cpu)
        got = open(os.path.join(outdir, cid + ".out")).read().split()
        ref = os.path.join(KITREF, cid + ".out")
        verdict = "no-ref"
        if os.path.exists(ref):
            verdict = "MATCH" if got == open(ref).read().split() else "MISMATCH"
        mc = statistics.median(cpus)
        total_cpu += mc
        worst_wall = max(worst_wall, max(walls))
        print(
            "%-14s %s  cpu med %.4f min %.4f  wall med %.4f max %.4f"
            % (cid, verdict, mc, min(cpus), statistics.median(walls), max(walls))
        )
    print("TOTAL median cpu %.4f over %d cases, worst wall %.4f"
          % (total_cpu, len(cases), worst_wall))
    return 0


if __name__ == "__main__":
    sys.exit(main())
