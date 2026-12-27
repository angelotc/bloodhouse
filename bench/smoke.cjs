// What people write in Playwright to see that pages still open: the status, errors, failed requests and the width,
// for each page at both sizes. Usage: node smoke.cjs URL PATH...   Prints one line for each problem.
const { chromium } = require("playwright-core");
const [site, ...paths] = process.argv.slice(2);
// The same as in Bloodhouse.
const sizes = { desktop: { viewport: { width: 1280, height: 720 } }, phone: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 } };

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ["--no-sandbox"] });
  for (const [size, options] of Object.entries(sizes)) for (const path of paths) {
    const context = await browser.newContext(options);
    const page = await context.newPage();
    const say = (what) => console.log(`${path} ${size} ${what}`);
    page.on("pageerror", (e) => say(`error: ${e.message}`));
    page.on("requestfailed", (r) => say(`failed: ${r.url()}`));
    page.on("response", (r) => { if (r.status() >= 400 && !r.url().endsWith("/favicon.ico")) say(`${r.status()}: ${new URL(r.url()).pathname}`); });
    await page.goto(site + path, { waitUntil: "load" });
    // As long as Bloodhouse waits for a page to stand still.
    await page.waitForTimeout(1000);
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)) say("wider than the screen");
    await context.close();
  }
  await browser.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
