#!/usr/bin/env python3
"""Proves that Bloodhouse finds what a bad deploy breaks, and nothing in one that changes nothing.

Serves a small shop, scans it, scans it again, "deploys" a version with five bugs that real sites have had, scans that,
and compares. Usage: tools/deploy_test.py [--rechecks] COMMAND..., where COMMAND runs bloodhouse. Leaves deploy-*.json where that runs.
--rechecks also proves the tries that follow when something broke, which takes four more minutes.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from shop import serve

# What `diff` must say after the bad deploy, and nothing else may break.
WANT = {
    "Broke": ["stuck: swiping on", 'cut-off: "Reset" is cut off in div[role=dialog] "Filters"', "\"Satellite\" in main fails with TypeError", '"Price drops" in main leads to /login, which answers with 404'],
    "Changed": ["link #1 of each card in main led to /search, now to /city/..."],
}


rechecks = sys.argv[1] == "--rechecks"
command = sys.argv[2 if rechecks else 1:]


def run(*args, timeout=100):
    return subprocess.run([*command, *args], capture_output=True, text=True, timeout=timeout)


def scan(name):
    return run("scan", serve(name == "bad"), "--pages", "3", "--at-once", "2", "-o", f"deploy-{name}.json")


def diff(old, new):
    done = run("diff", old, new)
    parts, title = {}, ""
    for line in done.stdout.splitlines():
        if line and not line.startswith(" "):
            title = line.split(":")[0]
        elif line.startswith("  ") and not line.startswith("    "):
            parts.setdefault(title, []).append(line.strip())
    return done.returncode, parts, done.stdout + done.stderr


wrong = []
with ThreadPoolExecutor(3) as pool:
    scans = list(pool.map(scan, ("one", "two", "bad")))
for done in scans:
    if done.returncode:
        sys.exit(f"the scan failed:\n{done.stdout}{done.stderr}")
code, parts, text = diff("deploy-one.json", "deploy-two.json")
if code or parts:
    wrong.append(f"a deploy that changes nothing, exit {code}:\n{text}")
code, parts, text = diff("deploy-one.json", "deploy-bad.json")
for title, lines in WANT.items():
    for want in lines:
        if not any(want in line for line in parts.get(title, [])):
            wrong.append(f"not under {title}: {want}")
if code != 1:
    wrong.append(f"exit {code} and not 1 after a bad deploy")
if rechecks:
    # The same with one command, that tries again what broke, and must leave the good scan alone.
    done = run("scan", serve(True), "--pages", "3", "--against", "deploy-one.json", "-o", "deploy-one.json", timeout=400)
    text += "\nwith rechecks:\n" + done.stdout + done.stderr
    if done.returncode != 1 or "Broke: 4" not in done.stdout or "Not sure" in done.stdout:
        wrong.append(f"with rechecks: exit {done.returncode}")
    if diff("deploy-one.json", "deploy-two.json")[0]:
        wrong.append("with rechecks: the good scan was replaced")
extra = [line for line in parts.get("Broke", []) if not any(want in line for want in WANT["Broke"])]
wrong += [f"broke too: {line}" for line in extra]
print(text)
print("\n".join(wrong) or "all five bugs found, no false alarm")
sys.exit(1 if wrong else 0)
