// Records the README media from the real running viewer (not a mock-up).
//
//   npm run build
//   npm run capture:media        # needs Chromium (see browser-check.mjs) and ffmpeg for the GIF
//
// Writes to ../docs/media/:
//   viewer-baseline.png   baseline, order #24 waiting for packing
//   compare-p3-40h.png    3 pickers, 40 orders/h, minute 470
//   compare-p5-40h.png    5 pickers, 40 orders/h, minute 470
//   demo.gif              order #24 followed from arrival to departure (baseline)

import { execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, renameSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { preview } from "vite";

const here = dirname(fileURLToPath(import.meta.url));
const out = join(here, "..", "..", "docs", "media");
mkdirSync(out, { recursive: true });

const server = await preview({ preview: { port: 4318, strictPort: false }, logLevel: "warn" });
const base = server.resolvedUrls.local[0];
const args = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];
const browser = await chromium.launch({ args }).catch(() => chromium.launch({ args, channel: "chrome" }));

async function still(query, file, size = { width: 1600, height: 940 }) {
  const page = await browser.newPage({ viewport: size });
  await page.goto(`${base}?${query}`, { waitUntil: "networkidle" });
  await page.waitForFunction(() => window.__warehouseViewer?.playback != null);
  await page.waitForTimeout(1800);
  await page.screenshot({ path: join(out, file) });
  await page.close();
  console.log(`wrote docs/media/${file}`);
}

await still("scenario=p4_ia2&t=68&order=24", "viewer-baseline.png");
await still("scenario=p3_ia1.5&t=470", "compare-p3-40h.png");
await still("scenario=p5_ia1.5&t=470", "compare-p5-40h.png");

// Video of the running viewer: baseline, follow order #24 from minute 52 to its departure at 76.78.
const videoDir = join(out, ".video");
rmSync(videoDir, { recursive: true, force: true });
const size = { width: 1440, height: 860 };
const ctx = await browser.newContext({ viewport: size, recordVideo: { dir: videoDir, size } });
const page = await ctx.newPage();
await page.goto(`${base}?scenario=p4_ia2&t=52&order=24&speed=2`, { waitUntil: "networkidle" });
await page.waitForFunction(() => window.__warehouseViewer?.playback != null);
await page.waitForTimeout(1500);
const started = Date.now();
await page.getByRole("button", { name: "Play" }).click();
await page.waitForFunction(() => window.__warehouseViewer.playback.clock >= 78, null, { timeout: 60000, polling: 100 });
await page.waitForTimeout(800);
const seconds = (Date.now() - started) / 1000;
await ctx.close();
const webm = readdirSync(videoDir).find((f) => f.endsWith(".webm"));
renameSync(join(videoDir, webm), join(out, "demo.webm"));
rmSync(videoDir, { recursive: true, force: true });
console.log(`recorded ${seconds.toFixed(1)} s of playback`);

try {
  const total = Number(
    execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", join(out, "demo.webm")]).toString(),
  );
  const start = Math.max(0, total - seconds - 0.8);
  execFileSync("ffmpeg", [
    "-y", "-loglevel", "error", "-ss", start.toFixed(2), "-i", join(out, "demo.webm"),
    "-vf", "fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
    join(out, "demo.gif"),
  ]);
  rmSync(join(out, "demo.webm"));
  console.log("wrote docs/media/demo.gif");
} catch (e) {
  console.log(`ffmpeg not available or failed (${e.message}); kept docs/media/demo.webm`);
}

await browser.close();
await server.close();
