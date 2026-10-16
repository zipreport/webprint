// Warm headless-Chrome benchmark via CDP (puppeteer-core).
// Usage: node chrome_warm.mjs jobs.json [warmups]
// Prints one JSON line per job to stdout.
import { execSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import puppeteer from "puppeteer-core";

const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const warmups = process.argv[3] ? parseInt(process.argv[3], 10) : 1;
let exe = process.env.CHROME || "google-chrome";
if (!exe.startsWith("/")) {
  try { exe = execSync(`command -v ${exe}`).toString().trim(); } catch {}
}
const marker = `wbench-${process.pid}-${Date.now()}`;
const udd = `${os.tmpdir()}/${marker}`;

function treeRssKb() {
  let sum = 0;
  try {
    const out = execSync("ps -eo rss=,args=", { maxBuffer: 1e8 }).toString();
    for (const line of out.split("\n")) {
      if (line.includes(marker)) {
        const kb = parseInt(line.trim().split(/\s+/)[0], 10);
        if (!Number.isNaN(kb)) sum += kb;
      }
    }
  } catch { /* ignore */ }
  return sum;
}

const browser = await puppeteer.launch({
  executablePath: exe,
  headless: true,
  userDataDir: udd,
  args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
         "--run-all-compositor-stages-before-draw", "--font-render-hinting=none"],
});
const page = await browser.newPage();

async function render(job) {
  await page.goto("file://" + job.path, { waitUntil: "load" });
  await page.emulateMediaType("print");
  const t0 = performance.now();
  await page.pdf({ path: job.out, preferCSSPageSize: true, printBackground: true });
  return performance.now() - t0;
}

for (let i = 0; i < warmups && jobs.length; i++) {
  await render({ ...jobs[0], out: jobs[0].out + ".warmup.pdf" });
}
try { fs.rmSync(jobs[0].out + ".warmup.pdf", { force: true }); } catch {}

let peak = treeRssKb();
const RSS_EVERY = 10; // sampling the process tree costs ~30ms; not per document
for (let i = 0; i < jobs.length; i++) {
  const job = jobs[i];
  let wall = -1, rc = 0, err = "";
  try {
    wall = (await render(job)) / 1000;
  } catch (e) { rc = 1; err = String(e).slice(0, 200); }
  if (i % RSS_EVERY === RSS_EVERY - 1 || i === jobs.length - 1) {
    const rss = treeRssKb();
    if (rss > peak) peak = rss;
  }
  const bytes = fs.existsSync(job.out) ? fs.statSync(job.out).size : -1;
  console.log(JSON.stringify({ id: job.id, wall: +wall.toFixed(4), rss_kb: peak,
                               bytes, rc, error: err || undefined }));
}

await browser.close();
