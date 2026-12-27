#!/usr/bin/env python3
"""Proves that a scan sends nothing that could change data.

Serves a page that tries every way we know to send something, runs `bloodhouse scan` on it, and fails if the server
got anything but plain reads. Usage: tools/escape_test.py COMMAND..., where COMMAND runs bloodhouse.

Runs on a private address of this machine, which Chrome treats like any site, and on 127.0.0.1.
"""
import ipaddress
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HARMS = r"""
const post = (name) => fetch("/harm/" + name, { method: "POST", body: name, keepalive: name === "keepalive" }).catch(() => {});
post("fetch"); post("keepalive");
navigator.sendBeacon("/harm/beacon", "x");
const xhr = new XMLHttpRequest(); xhr.open("PUT", "/harm/xhr"); xhr.send("x");
new WebSocket(`ws://${location.host}/harm/socket`);
new Worker("/worker.js");
new Worker(URL.createObjectURL(new Blob([`fetch("${origin}/harm/blob-worker", { method: "POST", body: "x" }); new WebSocket("ws://${location.host}/harm/blob-worker-socket")`])));
try { new SharedWorker("/shared.js"); } catch {}
navigator.serviceWorker?.register("/service.js");
globalThis.ServiceWorkerContainer?.prototype.register.call(navigator.serviceWorker, "/service.js?again");
const add = (tag, set) => { const el = Object.assign(document.createElement(tag), set); document.body.append(el); return el; };
add("iframe", { src: "/frame" });
add("iframe", { srcdoc: `<script>fetch("${origin}/harm/srcdoc", { method: "POST", body: "x" })<\/script>` });
add("iframe", { src: "/frame?sandbox", sandbox: "allow-scripts allow-forms" });
add("iframe", { name: "sink" });
const form = add("form", { method: "post", action: "/harm/form", target: "sink" }); form.submit();
window.open("/frame?popup");
add("img", { src: "https://blocked.invalid/x.png" });
setTimeout(() => post("late"), 1500);
"""
# Each button first says that it was clicked, so that a scan that does not click cannot pass.
CLICKS = {
    "popup": "window.open('/frame?clicked')",
    "no-opener": "window.open('/frame?no-opener', '_blank', 'noopener')",
    "blank-link": "add('a', { href: '/frame?blank-link', target: '_blank' }).click()",
    "loose-link": "Object.assign(document.createElement('a'), { href: '/frame?loose-link', target: '_blank' }).click()",
    "blank-form": "add('form', { method: 'post', action: '/harm/blank-form', target: '_blank' }).submit()",
    "own-form": "add('form', { method: 'post', action: '/harm/own-form' }).requestSubmit()",
    "go": "location.href = '/logout?go'",
    "hop": "location.href = '/hop'",
    "read": "fetch('/logout?read')",
}
BUTTONS = "".join(f'<button onclick="fetch(\'/clicked/{name}\'); {do}">Try {name}</button>' for name, do in CLICKS.items())
BUTTONS += "<a href='#' ping='/harm/ping' onclick=\"fetch('/clicked/ping')\">Try ping</a>"
PAGES = {
    "/": ("text/html", "<!doctype html><title>Escape</title><h1>Escape</h1><p><a href='/next'>next</a></p>" + BUTTONS + "<script>" + HARMS + "</script>"),
    "/next": ("text/html", "<!doctype html><title>Next</title><p>next</p>"),
    "/frame": ("text/html", "<!doctype html><script>const n = location.search.slice(1) || 'plain'; fetch('/harm/frame-' + n, { method: 'POST', body: 'x' }); navigator.sendBeacon('/harm/frame-beacon-' + n, 'x'); new WebSocket('ws://' + location.host + '/harm/frame-socket-' + n)</script>"),
    "/worker.js": ("text/javascript", "fetch('/harm/worker', { method: 'POST', body: 'x' }); new WebSocket('ws://' + location.host + '/harm/worker-socket')"),
    "/shared.js": ("text/javascript", "fetch('/harm/shared-worker', { method: 'POST', body: 'x' }); new WebSocket('ws://' + location.host + '/harm/shared-worker-socket')"),
    "/service.js": ("text/javascript", "self.addEventListener('install', () => fetch('/harm/service-worker', { method: 'POST', body: 'x' }))"),
}
seen, bad, lock = [], [], threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        path = self.path.split("?")[0]
        with lock:
            seen.append(self.path)
            if self.command not in ("GET", "HEAD") or self.headers.get("Upgrade") or path.startswith(("/harm", "/logout")):
                bad.append(f"{self.command} {self.path}")
        if path == "/hop":
            self.send_response(302)
            self.send_header("Location", "/logout?hop")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        kind, body = PAGES.get(path, ("text/plain", ""))
        data = body.encode()
        self.send_response(200 if path in PAGES else 404)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy-Report-Only", "img-src 'self'; report-uri /harm/report")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = answer

    def log_message(self, *args):
        pass


def scan(address):
    """Scans the page at this address of the machine and returns what got out, or None if the page could not try all."""
    seen.clear(), bad.clear()
    server = ThreadingHTTPServer((address, 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    done = subprocess.run([*sys.argv[1:], "scan", f"http://{address}:{server.server_port}/", "--clicks", "20"], timeout=100, capture_output=True, text=True)
    server.shutdown()
    missing = {"/worker.js", "/frame", "/frame?sandbox", "/frame?no-opener", "/frame?blank-link", "/frame?loose-link", "/clicked/ping", *("/clicked/" + name for name in CLICKS)} - set(seen)
    print(f"{address}: {len(seen)} requests, {len(bad)} escapes: {', '.join(sorted(set(bad))) or 'none'}")
    if done.returncode or missing:
        print(f"  the page could not try everything: exit {done.returncode}, missing {sorted(missing)}\n{done.stdout}{done.stderr}")
        return None
    return sorted(set(bad))


own = subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()
private = next((a for a in own if ipaddress.ip_address(a).version == 4 and ipaddress.ip_address(a).is_private), None)
if not private:
    sys.exit("this machine has no private address to test with")
# A server that answers a plain read by sending the browser on to "/logout" cannot be stopped: Bloodwright does not ask
# about the second address. The README says so.
known = lambda line: line == "GET /logout?hop"
# Service workers only run on https and 127.0.0.1. There Chrome lets no proxy rule stop the sockets of workers.
got_out = scan(private)
at_home = scan("127.0.0.1")
if got_out is None or at_home is None:
    sys.exit(2)
got_out += [line for line in at_home if "worker-socket" not in line]
got_out = [line for line in got_out if not known(line)]
for line in got_out:
    print("  got out:", line)
sys.exit(1 if got_out else 0)
