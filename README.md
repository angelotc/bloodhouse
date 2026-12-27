# Bloodhouse

A quick check-up for your website after every deploy. Give it a web address: no tests to write.

Bloodhouse opens your pages in a real Chrome at desktop and phone size and tells you what is broken for visitors. It is
written in [Blood](https://github.com/anomalyco/blood).

> **Early.** Today it finds the pages of a site and checks them as they load. Clicking, and comparing with the last scan
> so that you only hear about what got worse, come next.

## What it finds

- pages that do not open, and files or requests of your own site that fail
- errors that no script caught
- pages that cannot be scrolled, tested with a real swipe
- buttons and links that are cut off where nobody can scroll to them
- pages that are wider than a phone

## Try it

Needs [Blood 0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23), Clang 16 or newer, and Chrome or
`chrome-headless-shell`.

```sh
blood build -o dist/bloodhouse
dist/bloodhouse pages https://example.com          # which pages it would open
dist/bloodhouse scan https://example.com -o a.json # open and check them
```

It reads the sitemap and the menus, puts pages of one kind together, such as all products, and opens one or two of each
kind, 30 in all. `--pages N` changes that. It obeys robots.txt; for a site of your own, `--ignore-robots` does not.

Set `BLOODWRIGHT_CHROME` if Chrome is not found. Chrome will not start as root with its sandbox on, so run it as an
ordinary user.

## Safe on a live site

- Requests that could change data (anything but `GET`, `HEAD` and `OPTIONS`) are stopped before they are sent. So are
  WebSockets, service workers, shared workers and well-known visitor counters.
- Links such as `/logout` or `?do=delete` are never opened.
- It never hides that it is automated.

`tools/escape_test.py dist/bloodhouse` proves the first point with a page that tries every way out we know. Two limits:
Chrome lets no rule stop the WebSockets of workers on `127.0.0.1`, and a harmless-looking `GET` address that changes
something cannot be told from any other.

## What is planned

1. **Clicking:** buttons that do nothing, crash, or now go somewhere else, and dead links.
2. **Comparing:** what broke, changed or got fixed since the last scan.
3. **Did it get slower?** Main content time, layout shift and click delay.
4. **Benchmarks** against Playwright and Lighthouse: bugs caught without writing tests, seconds, CPU and memory. With the
   script to repeat them, and whatever the result.

## Built on

[Bloodwright](https://github.com/collective-sw/bloodwright) (MIT) controls the browser.

## License

MIT
