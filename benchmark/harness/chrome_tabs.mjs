// Throughput vs number of concurrent tabs inside ONE browser.
// Usage: node chrome_tabs.mjs <jobs.json> <concurrency>
import { execSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import puppeteer from "puppeteer-core";

const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const K = parseInt(process.argv[3] || "4", 10);
let exe = process.env.CHROME || "google-chrome";
if (!exe.startsWith("/")) { try { exe = execSync(`command -v ${exe}`).toString().trim(); } catch {} }

const browser = await puppeteer.launch({
  executablePath: exe, headless: true,
  userDataDir: `${os.tmpdir()}/wtabs-${process.pid}-${Date.now()}`,
  args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
});

const pages = await Promise.all(Array.from({ length: K }, () => browser.newPage()));
const t0 = performance.now();
let idx = 0;
await Promise.all(pages.map(async (page) => {
  for (;;) {
    const i = idx++;
    if (i >= jobs.length) break;
    const job = jobs[i];
    await page.goto("file://" + job.path, { waitUntil: "load" });
    await page.emulateMediaType("print");
    await page.pdf({ path: job.out, preferCSSPageSize: true, printBackground: true });
  }
}));
const wall = (performance.now() - t0) / 1000;
console.log(JSON.stringify({ tabs: K, jobs: jobs.length, wall: +wall.toFixed(3),
                             docs_per_s: +(jobs.length / wall).toFixed(1) }));
await browser.close();
