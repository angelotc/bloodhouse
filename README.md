# bloodhouse

A quick check-up for your website after every deploy. Give it a web address: no tests to write.

bloodhouse opens your pages in a real Chrome at desktop and phone size and tells you what is broken for visitors. It is
written in [Blood](https://github.com/anomalyco/blood).

It clicks what is safe to click, and compares with the last scan, so that you only hear about what got worse:

```
Broke: 1
  click: button "Price drops" in main leads to /login, which answers with 404
    on /map (desktop) and 1 more
Changed: 1
  link #1 of each card in main led to /search, now to /city/...
    on / (desktop) and 1 more
```

> **Early.** It works, and has not been used on many sites yet.

## What it finds

- pages that do not open, and files or requests of your own site that fail
- errors that no script caught, also after a click
- buttons that lead to a page that is gone, stopped doing anything (scrolling the page counts too), or do something else
  than before
- links that lead to another kind of page than before
- pages that cannot be scrolled, tested with a real swipe
- buttons and links that are cut off where nobody can scroll to them
- pages that are wider than a phone
- what visitors do not see: a page that now asks search engines to leave it out, names another page as the real one, or has
  lost its title, description, heading, language, picture for shared links or a security header
- with `--speed N`: pages whose main content comes later than before, or that jump about more while they load

## How it compares

**Bugs found without writing a test.** The [small shop](tools/shop.blood) that this project is tested with has a version with
five bugs that real sites have had. Each tool looked at the good and the broken shop:

| Bug | bloodhouse | Playwright | Lighthouse |
|---|---|---|---|
| a list that cannot be scrolled | found | - | - |
| a dialog button that is cut off | found | - | - |
| a button that throws an error | found | - | - |
| a button that leads to a 404 | found | - | - |
| links that lead to the wrong page | found, as "Changed" | - | - |

This is bloodhouse's home ground: it was built to find these. "Playwright" is a [short script](bench/smoke.cjs) that opens
each page and looks for errors, failed requests and pages that are too wide. Tests written for these buttons would find the
bugs too, but somebody has to write them. Lighthouse is not made for this: it rates speed, accessibility and SEO, in far
more depth than bloodhouse does.

**What it costs** to open the same three pages at two sizes, one at a time, in the same Chrome. The middle of five runs:

| | Time | CPU time | Memory | Size on disk |
|---|---|---|---|---|
| Playwright | 7.1 s | 2.3 s | 260 MB | 12 MB, and Node |
| Lighthouse | 49.0 s | 52.8 s | 592 MB | 95 MB, and Node |
| **bloodhouse** | **10.2 s**<br>42% more than Playwright<br>79% less than Lighthouse | **4.7 s**<br>103% more than Playwright<br>91% less than Lighthouse | **228 MB**<br>12% less than Playwright<br>61% less than Lighthouse | **3.3 MB**<br>73% less than Playwright<br>97% less than Lighthouse |

Finding the five bugs also takes clicking. With that, bloodhouse needs 30.7 s, 7.4 s of CPU time and 240 MB, still less than
Lighthouse.

Playwright is faster at only opening pages. bloodhouse also finds the pages by itself and tries to scroll them. Nearly all
of the memory is Chrome.

Measured on December 27, 2026, on a server with 8 ARM cores that had other work to do. Memory was looked at five times a
second, and the sizes on disk were measured separately, without Chrome. All runs are in
[bench/results.json](bench/results.json), with the versions. To repeat it, see [tools](tools/bench.blood).

## Try it

Needs [Blood 0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23), Clang 16 or newer, and Chrome or
`chrome-headless-shell`.

```sh
blood build -o dist/bh
dist/bh pages https://example.com          # which pages it would open
dist/bh scan https://example.com -o a.json # open them, click what is safe, and check them

# after the next deploy
dist/bh scan https://example.com --against a.json -o b.json
```

What seems to have broken is tried three more times, the last time after two minutes. Only what fails every time counts.
A problem that comes back within five scans is listed under "Changed", since it may just show now and then.
A lost description or security header is listed under "Changed", and what hides a page from search engines under "Broke".
A page with trouble that is not certain keeps its last good result in the file, so the next scan can still find it.
The command ends with 0 when nothing broke, 1 when something did, and 2 when the scan itself failed. `dist/bh diff a.json
b.json` compares two saved scans.

It reads the sitemap and the menus, puts pages of one kind together, such as all products, and opens one or two of each
kind, 30 in all, and clicks up to 8 controls on each. `--pages N` and `--clicks N` change that. It obeys robots.txt; for a
site of your own, `--ignore-robots` does not.

Up to six pages are open at a time, each in a Chrome of its own. How many depends on the cores and the free memory of your
machine; `--at-once N` sets it. When the site answers that it gets too many requests (429 or 503), the rest waits a minute
and goes on three at a time.

`--speed N` also loads the first N pages five times at both sizes, one after the other, and keeps the middle value.
"Slower" is only said when two scans in a row are clearly worse than those before, and it does not change how the command
ends. The numbers are those of your machine and its connection, so compare them only with each other.

Set `BLOODWRIGHT_CHROME` if Chrome is not found. Chrome will not start as root with its sandbox on, so run it as an
ordinary user.

## Logged-in pages and roles

To scan behind a login, pass a Playwright `storageState.json` file with `--state FILE`. Cookies and `localStorage` are
loaded into the browser before pages open, read-only guards stay on, and state values are never written to scan JSON files.

`--also PATH` opens specific paths even when `robots.txt` disallows them, and `--skip PATTERN` leaves out matching glob
paths (such as `/admin/*` or `/3d/*`). Both work on `scan` and `pages`, and can be repeated or comma-separated.

`dist/bh diff-roles free=a.json paid=b.json` compares two role scans for status, control, link, and error differences.
With `-o matrix.json` and `--against matrix.json`, it checks across deploys for access leaks and over-gating. See
[examples/roles/README.md](examples/roles/README.md).

## Safe on a live site

- Requests that could change data (anything but `GET`, `HEAD` and `OPTIONS`) are stopped before they are sent. So are
  WebSockets, service workers, shared workers and well-known visitor counters.
- Links such as `/logout` or `?do=delete` are never opened.
- Buttons that say something like "Delete", "Pay" or "Log out" are not clicked, and forms are never sent. A click that
  would land on anything but the control it was meant for does nothing.
- It never hides that it is automated.
- When a scan is stopped, also by force, its clicks stop within about a second.

The [tools](tools) prove this with a page that tries [every way out we know](tools/escape.blood), also after a click, and by
[stopping scans](tools/stop.blood) while they click:
`(cd tools && blood build -o ../dist/tools) && dist/tools escape dist/bh && dist/tools stop dist/bh`.

Three limits: a harmless-looking `GET` address that changes something cannot be told from any other, one that sends the
browser on to `/logout` is followed, and Chrome lets no rule stop the WebSockets of workers on `127.0.0.1`.

## What is planned

1. **Click delay**, next to the two speed numbers that are there now.
2. An **npm package**, so that nothing has to be built, for Linux and for Macs with Apple silicon. The one for Linux is
   made and tried on [every push](.github/workflows/package.yml). It is not published yet.

## Built on

[Bloodwright](https://github.com/collective-sw/bloodwright) (MIT) controls the browser.

## License

MIT
