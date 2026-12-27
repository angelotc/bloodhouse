// Save Playwright storageState.json (cookies and localStorage) once per role.
// Usage:
//   LOGIN_URL=https://example.com/login \
//   USER_EMAIL=member@example.com \
//   USER_PASSWORD='...' \
//   ROLE=member \
//   node capture-state.mjs
//
// No credentials are stored in this script. Keep the output file out of git.
import { chmodSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { chromium } from "playwright-core";

function need(name) {
  const value = process.env[name];
  if (!value) {
    console.error(`missing env var: ${name}`);
    process.exit(2);
  }
  return value;
}

const loginUrl = need("LOGIN_URL");
const email = need("USER_EMAIL");
const password = need("USER_PASSWORD");
const role = process.env.ROLE || "member";
const out = resolve(process.env.STATE_OUT || `states/${role}.json`);

const emailSelector = process.env.EMAIL_SELECTOR || 'input[type="email"], input[name="email"]';
const passwordSelector = process.env.PASSWORD_SELECTOR || 'input[type="password"]';
const submitSelector = process.env.SUBMIT_SELECTOR || 'button[type="submit"]';
const waitUrl = process.env.WAIT_URL || "";

async function main() {
  mkdirSync(dirname(out), { recursive: true });

  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    headless: process.env.HEADED !== "1",
  });

  try {
    const context = await browser.newContext();
    const page = await context.newPage();

    await page.goto(loginUrl, { waitUntil: "domcontentloaded" });
    await page.locator(emailSelector).first().fill(email);
    await page.locator(passwordSelector).first().fill(password);
    await page.locator(submitSelector).first().click();

    if (waitUrl) {
      await page.waitForURL((url) => url.href.includes(waitUrl), { timeout: 30_000 });
    } else {
      await page.waitForLoadState("networkidle", { timeout: 30_000 });
    }

    await context.storageState({ path: out });
    chmodSync(out, 0o600);
    console.log(`saved ${role} state to ${out}`);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
