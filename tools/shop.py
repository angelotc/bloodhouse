"""A small shop to test with. Its broken version has five bugs that real sites have had."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures"
CITIES = "".join(f'<li class="city"><a href="{{to}}{name}"><img alt="">{name.title()}</a></li>' for name in ("tokyo", "osaka", "kyoto", "otaru"))
START = """<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>Shop</title>
<nav><a href="/stays">Stays</a> <a href="/map">Map</a></nav><main><h1>Shop</h1><ul>{cities}</ul></main>"""


def page(path, broken):
    if path == "/":
        return START.replace("{cities}", CITIES.replace("{to}", "/city/" if broken else "/search?city="))
    if path in ("/stays", "/map"):
        text = (FIXTURES / ("list.html" if path == "/stays" else "clicks.html")).read_text()
        text = text.replace('location.search === "?broken"', "true" if broken else "false")
        return text.replace("location.search.slice(1)", '"inside broken"' if broken else '""')
    if path in ("/list", "/search") or path.startswith(("/item/", "/city/", "/room")):
        return "<!doctype html><meta name='viewport' content='width=device-width'><title>Page</title><h1>Page</h1>"
    return None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        body = "" if path == "/robots.txt" else page(path, self.server.broken)
        data = (body or "").encode()
        self.send_response(200 if body is not None else 404)
        self.send_header("Content-Type", "text/plain" if path == "/robots.txt" else "text/html")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def serve(broken):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.broken = broken
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"
