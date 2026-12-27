# Bloodhouse

A quick check-up for your website after every deploy. Give it a web address: no tests to write.

Bloodhouse will open your pages at desktop and phone size, click what is safe to click, and tell you what got worse
since the last time. It is written in [Blood](https://github.com/anomalyco/blood) and drives a real Chrome.

> **Very early.** Today it opens one page at two sizes, saves a picture of each and counts the errors.
> Exploring, clicking and comparing come next.

## Try it

Needs [Blood 0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23), Clang 16 or newer, and Chrome or
`chrome-headless-shell`.

```sh
blood build -o dist/bloodhouse
dist/bloodhouse https://example.com
```

It writes `desktop.png` and `phone.png` to the current folder. Set `BLOODWRIGHT_CHROME` if Chrome is not found.
Chrome will not start as root with its sandbox on, so run it as an ordinary user.

## Safe on a live site

- Requests that could change data (anything but `GET`, `HEAD` and `OPTIONS`) are stopped before they are sent.
  Not covered yet: WebSockets, service workers, and `GET` links that change something. It does not click anything yet.
- It never hides that it is automated.

## What is planned

1. **Does it work?** Pages that fail, dead links, page errors, pages that cannot scroll, buttons that are cut off,
   crash, or now go somewhere else.
2. **Did it get slower?** Main content time, layout shift and click delay.

## Built on

[Bloodwright](https://github.com/collective-sw/bloodwright) (MIT) controls the browser.

## License

MIT
