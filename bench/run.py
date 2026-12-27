#!/usr/bin/env python3
"""Compares Bloodhouse with Playwright and Lighthouse: bugs found without writing tests, seconds, CPU and memory.

Linux with systemd, as root (the tools themselves run as nobody). First: `cd bench && npm install lighthouse playwright-core`.
Usage: bench/run.py --bh dist/bloodhouse --chrome DIR [--modules DIR]... [--rounds 5] [--only bugs|cost] [--out results.json]
DIR of --chrome holds `headless_shell`. --modules are the node_modules folders to look in, bench/node_modules if not given.

All use the same Chrome and the small shop of tools/shop.py: 3 pages at 2 sizes, one page at a time, in turns.
CPU is what the kernel counted for the tool and its browsers. Memory is the highest sum of "proportional" memory (PSS)
of all its processes, looked at 5 times a second. The server of the shop is not counted.
"""
import argparse
import itertools
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
from shop import serve  # noqa: E402

PATHS = ["/", "/stays", "/map"]
BUGS = {"a list that cannot be scrolled": "stuck", "a dialog button that is cut off": "Reset", "a button that throws": "Satellite", "a button that leads to a 404": "Price drops", "links that lead to the wrong page": "/city/"}

parser = argparse.ArgumentParser()
parser.add_argument("--bh", required=True)
parser.add_argument("--chrome", required=True)
parser.add_argument("--modules", action="append")
parser.add_argument("--rounds", type=int, default=5)
parser.add_argument("--only", choices=["bugs", "cost"])
parser.add_argument("--out", default="bench-results.json")
order = parser.parse_args()
modules = [Path(m).resolve() for m in order.modules or [HERE / "node_modules"]]
node = os.path.realpath(subprocess.run(["which", "node"], capture_output=True, text=True).stdout.strip())
work = Path(f"/tmp/bench-{os.getpid()}")
work.mkdir()
work.chmod(0o777)
binds = {order.chrome: "/run/bench/chrome", str(Path(order.bh).resolve()): "/run/bench/bh", str(HERE / "smoke.cjs"): "/run/bench/smoke.cjs", node: "/run/bench/node"}
binds |= {str(m): f"/run/bench/m{i}/node_modules" for i, m in enumerate(modules)}
count = itertools.count(1)


def pss(pid):
    try:
        name = Path(f"/proc/{pid}/comm").read_text().strip()
        text = Path(f"/proc/{pid}/smaps_rollup").read_text()
        return name, int(re.search(r"^Pss:\s+(\d+)", text, re.M)[1]) / 1024
    except (OSError, TypeError):
        return "", 0


def run(command):
    """Runs a command by itself and measures it: (output, seconds, CPU seconds, MB, MB without Chrome)."""
    unit = f"bench-{os.getpid()}-{next(count)}"
    group = Path(f"/sys/fs/cgroup/system.slice/{unit}.service")
    peak, own, done = [0], [0], threading.Event()

    def watch():
        while not done.wait(0.2):
            try:
                all = [pss(pid) for pid in (group / "cgroup.procs").read_text().split()]
            except OSError:
                continue
            peak[0] = max(peak[0], sum(mb for _, mb in all))
            own[0] = max(own[0], sum(mb for name, mb in all if name not in ("headless_shell", "sh")))

    watcher = threading.Thread(target=watch)
    watcher.start()
    began = time.monotonic()
    result = subprocess.run(
        ["systemd-run", "--quiet", "--pipe", "--wait", "--collect", f"--unit={unit}", "-p", "User=nobody", "-p", "PrivateTmp=yes", "-p", "ProtectSystem=strict", "-p", "ProtectHome=tmpfs",
         "-p", "NoNewPrivileges=yes", "-p", "MemoryMax=3G", "-p", "RuntimeMaxSec=300", "-p", f"BindPaths={work}:/run/bench/out", "-p", "WorkingDirectory=/run/bench/out",
         *[x for a, b in binds.items() for x in ("-p", f"BindReadOnlyPaths={a}:{b}")],
         "-E", "HOME=/tmp", "-E", "CHROME_PATH=/run/bench/chrome/headless_shell", "-E", "BLOODWRIGHT_CHROME=/run/bench/chrome/headless_shell", "-E", "BLOODHOUSE_NO_SANDBOX=1",
         "-E", "NODE_PATH=" + ":".join(f"/run/bench/m{i}/node_modules" for i in range(len(modules))),
         "/bin/sh", "-c", f'{command}\ncode=$?; echo "cpu $(grep usage_usec /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/cpu.stat)" >&2; exit $code'],
        capture_output=True, text=True)
    seconds = time.monotonic() - began
    done.set()
    watcher.join()
    cpu = re.search(r"cpu usage_usec (\d+)", result.stderr)
    if result.returncode or not cpu:
        sys.exit(f"failed with {result.returncode}: {command}\n{result.stdout[-1500:]}\n{result.stderr[-1500:]}")
    return result.stdout, seconds, int(cpu[1]) / 1e6, peak[0], own[0]


def lighthouse(site, name=""):
    where = next(f"/run/bench/m{i}/node_modules" for i, m in enumerate(modules) if (m / "lighthouse").exists())
    lines = []
    for i, path in enumerate(PATHS):
        for size in ("desktop", "phone"):
            lines.append(f"/run/bench/node {where}/lighthouse/cli/index.js {site}{path} --quiet --output=json --output-path={name}{i}-{size}.json --chrome-flags='--no-sandbox'" + (" --preset=desktop" if size == "desktop" else "") + " || exit 1")
    return "\n".join(lines)


def tools(site):
    return {
        "Bloodhouse, pages only": f"/run/bench/bh scan {site}/ --pages 3 --clicks 0 --at-once 1 -o pages.json",
        "Playwright, pages only": f"/run/bench/node /run/bench/smoke.cjs {site} " + " ".join(PATHS),
        "Bloodhouse with clicks": f"/run/bench/bh scan {site}/ --pages 3 --at-once 1 -o clicks.json",
        "Lighthouse": lighthouse(site),
    }


def failed_audits(name):
    """What Lighthouse marks down on each page, and in how many places: audits with a score below 0.9."""
    all = {}
    for i, path in enumerate(PATHS):
        for size in ("desktop", "phone"):
            for id, audit in json.loads((work / f"{name}{i}-{size}.json").read_text())["audits"].items():
                if audit["score"] is not None and audit["score"] < 0.9 and audit["scoreDisplayMode"] != "metricSavings":
                    items = (audit.get("details") or {}).get("items", [])
                    all[path, size, id] = (len(items), json.dumps(items)[:300])
    return all


good, bad = serve(False).rstrip("/"), serve(True).rstrip("/")
found = {}
if order.only != "cost":
    # Nothing is measured here, so these run side by side.
    smoke = f"/run/bench/node /run/bench/smoke.cjs {{}} {' '.join(PATHS)}"
    with ThreadPoolExecutor(4) as pool:
        jobs = [f"/run/bench/bh scan {good}/ --pages 3 -o good.json", f"/run/bench/bh scan {bad}/ --pages 3 -o bad.json", smoke.format(good), smoke.format(bad), lighthouse(good, "good-"), lighthouse(bad, "bad-")]
        said = [result[0] for result in pool.map(run, jobs)]
    found["Bloodhouse"] = run("/run/bench/bh diff good.json bad.json || true")[0]
    before, after = set(said[2].replace(good, "").splitlines()), set(said[3].replace(bad, "").splitlines())
    found["Playwright"] = "\n".join(sorted(after - before))
    before, after = failed_audits("good-"), failed_audits("bad-")
    # Only what is new, or in more places than before. The text alone also changes when a link does.
    found["Lighthouse"] = "\n".join(" ".join(key) + " " + text for key, (places, text) in sorted(after.items()) if places > before.get(key, (-1, ""))[0])
    print("What each says about the broken shop that it does not say about the good one, with no tests written:")
    for name, text in found.items():
        print(f"\n{name}: {sum(word in text for word in BUGS.values())} of {len(BUGS)}\n" + "\n".join("  " + line[:200] for line in text.splitlines()[:16]))

runs = {}
for turn in range(0 if order.only == "bugs" else order.rounds):
    for name, command in tools(good).items():
        load = os.getloadavg()[0]
        _, *numbers = run(command)
        runs.setdefault(name, []).append([round(n, 2) for n in numbers] + [load])
        print(f"round {turn + 1}  {name:24} {numbers[0]:6.1f} s  {numbers[1]:6.1f} s CPU  {numbers[2]:5.0f} MB, {numbers[3]:4.0f} without Chrome  (load {load:.1f})", flush=True)

if runs:
    print(f"\nThe middle of {order.rounds} runs, with the lowest and the highest:")
for name, all in runs.items():
    cells = [f"{statistics.median(c):.1f} ({min(c):.1f}-{max(c):.1f})" for c in list(zip(*all))[:4]]
    print(f"| {name} | " + " | ".join(cells) + " |")
Path(order.out).write_text(json.dumps({"runs": runs, "found": found}, indent=1))
shutil.rmtree(work)
