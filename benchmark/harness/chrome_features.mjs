// Render feature fixtures with headless Chrome via CDP, enabling the
// printToPDF options a production worker would use (backgrounds, tagged PDF,
// document outline, CSS page size). Usage: node chrome_features.mjs jobs.json
import { execSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import puppeteer from "puppeteer-core";

const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let exe = process.env.CHROME || "google-chrome";
if (!exe.startsWith("/")) { try { exe = execSync(`command -v ${exe}`).toString().trim(); } catch {} }

const browser = await puppeteer.launch({
  executablePath: exe, headless: true,
  userDataDir: `${os.tmpdir()}/wfeat-${process.pid}-${Date.now()}`,
  args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
});
const page = await browser.newPage();

for (const job of jobs) {
  try {
    await page.goto("file://" + job.path, { waitUntil: "load" });
    await page.emulateMediaType("print");
    await page.pdf({
      path: job.out,
      preferCSSPageSize: true,
      printBackground: true,
      generateTaggedPDF: true,
      generateDocumentOutline: true,
    });
    console.log(JSON.stringify({ id: job.id, rc: 0 }));
  } catch (e) {
    console.log(JSON.stringify({ id: job.id, rc: 1, error: String(e).slice(0, 200) }));
  }
}
await browser.close();
