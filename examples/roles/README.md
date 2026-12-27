# Scanning multiple roles

Use `--state`, `--also`, `--skip`, and `diff-roles` to check what logged-out and logged-in visitors see after a deploy,
without writing feature assertions.

bloodhouse keeps its read-only guards on when `--state` is loaded, and it never writes cookies or `localStorage` values into
scan JSON files.

## 1. Keep secrets and baselines out of git

Add these to your project's `.gitignore`:

```gitignore
states/
runs/
*.storageState.json
*.scan.json
```

`states/` holds live session cookies and tokens. `runs/` holds one baseline file per role (`anon.json`, `free.json`,
`paid.json`) and the saved role matrix (`free-vs-paid.json`).

## 2. Save login state once per role

[capture-state.mjs](capture-state.mjs) logs in once with `playwright-core` and writes a Playwright `storageState.json`
with mode `0600`. Credentials come from environment variables:

```sh
LOGIN_URL=https://example.com/login \
USER_EMAIL=free@example.com \
USER_PASSWORD='...' \
ROLE=free \
node examples/roles/capture-state.mjs

LOGIN_URL=https://example.com/login \
USER_EMAIL=paid@example.com \
USER_PASSWORD='...' \
ROLE=paid \
node examples/roles/capture-state.mjs
```

Optional env vars: `STATE_OUT`, `EMAIL_SELECTOR`, `PASSWORD_SELECTOR`, `SUBMIT_SELECTOR`, `WAIT_URL`, `CHROME_PATH`,
and `HEADED=1` (useful if an account needs 2FA).

## 3. Scan and compare roles after each deploy

[run-roles.sh](run-roles.sh) runs all three scans and compares `free` against `paid`:

```sh
# First run: save baselines
BH=dist/bh STATES=states RUNS=runs/deploy-1 ./examples/roles/run-roles.sh https://example.com

# Next deploy: compare against the previous deploy
BH=dist/bh STATES=states RUNS=runs/deploy-2 PREV_DIR=runs/deploy-1 ./examples/roles/run-roles.sh https://example.com
```

What the flags do:

- `--state FILE` loads a Playwright `storageState.json` (cookies and `localStorage`) before opening pages.
- `--also PATH` (repeatable or comma-separated) opens specific paths even if `robots.txt` disallows them, without
  turning `robots.txt` off for the rest of the site.
- `--skip PATTERN` (repeatable or comma-separated) leaves out matching glob paths such as `/admin/*` or `/3d/*`.
- `bh diff-roles ROLE_A=SCAN_A ROLE_B=SCAN_B [-o MATRIX] [--against MATRIX]` reports status, control, link, and error
  differences between two roles. With `--against`, it flags new access leaks (the lower role suddenly opens a page only
  the higher role could open) and over-gating regressions (the higher role stops being able to open it).

## Example: nipponhomes.com

No site-specific code lives in bloodhouse. To check `anon`, `scout`, and `pro` on `nipponhomes.com`:

```sh
ALSO=/explore,/dashboard/saved-searches
SKIP=/yukitown,/admin/*

dist/bh scan https://nipponhomes.com --also "$ALSO" --skip "$SKIP" -o runs/anon.json
dist/bh scan https://nipponhomes.com --state states/scout.json --also "$ALSO" --skip "$SKIP" -o runs/scout.json
dist/bh scan https://nipponhomes.com --state states/pro.json --also "$ALSO" --skip "$SKIP" -o runs/pro.json

dist/bh diff-roles scout=runs/scout.json pro=runs/pro.json -o runs/scout-vs-pro.json
# after the next deploy:
dist/bh diff-roles scout=runs/next/scout.json pro=runs/next/pro.json --against runs/scout-vs-pro.json -o runs/next/scout-vs-pro.json
```

When a deploy finishes cleanly, keep the new `runs/next/` files as your baseline for the deploy after that.
