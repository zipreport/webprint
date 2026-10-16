// Profile warm headless-Chrome printToPDF: split load vs serialization, and
// isolate the cost of printBackground / generateTaggedPDF / outline.
// Usage: node chrome_profile.mjs <jobs.json>   (jobs: [{id,path}])
import { execSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import puppeteer from "puppeteer-core";

const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let exe = process.env.CHROME || "google-chrome";
if (!exe.startsWith("/")) { try { exe = execSync(`command -v ${exe}`).toString().trim(); } catch {} }

const VARIANTS = {
  full: { printBackground: true, generateTaggedPDF: true, generateDocumentOutline: true },
  plain: {},
  "bg": { printBackground: true },
  tagged: { generateTaggedPDF: true },
};

const browser = await puppeteer.launch({
  executablePath: exe, headless: true,
  userDataDir: `${os.tmpdir()}/wprof-${process.pid}-${Date.now()}`,
  args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
});
const page = await browser.newPage();
const out = os.tmpdir();

async function one(job, name, opts) {
  const t0 = performance.now();
  await page.goto("file://" + job.path, { waitUntil: "load" });
  const tLoad = performance.now() - t0;
  await page.emulateMediaType("print");
  const t1 = performance.now();
  await page.pdf({ path: `${out}/prof_${name}.pdf`, preferCSSPageSize: true, ...opts });
  const tPdf = performance.now() - t1;
  return { load: +tLoad.toFixed(1), pdf: +tPdf.toFixed(1) };
}

// warmup
await one(jobs[0], "warm", {});

for (const job of jobs) {
  const row = { doc: job.id };
  for (const [name, opts] of Object.entries(VARIANTS)) {
    // reload for each variant to keep load timing meaningful
    const r = await one(job, name, opts);
    row[name] = r;
  }
  console.log(JSON.stringify(row));
}
await browser.close();
