// End-to-end check of the built viewer in a real (headless) Chromium.
//
//   npm run build
//   npm run check:browser            # uses Playwright's Chromium if installed,
//                                    # otherwise a local Google Chrome
//
// One-time browser install if neither is present:  npx playwright-core install chromium
//
// Optional: SCREENSHOT_DIR=../docs/media npm run check:browser  saves screenshots.

import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright-core";
import { preview } from "vite";

const shots = process.env.SCREENSHOT_DIR;
if (shots) mkdirSync(shots, { recursive: true });

const server = await preview({ preview: { port: 4317, strictPort: false }, logLevel: "warn" });
const url = server.resolvedUrls.local[0];

async function launch() {
  const args = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];
  try {
    return await chromium.launch({ args });
  } catch {
    return await chromium.launch({ args, channel: "chrome" });
  }
}

const browser = await launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 940 } });
const problems = [];
page.on("pageerror", (e) => problems.push(`page error: ${e.message}`));
page.on("console", (m) => {
  if (m.type() === "error") problems.push(`console error: ${m.text()}`);
});

let failures = 0;
function check(name, ok, detail = "") {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? ` — ${detail}` : ""}`);
  if (!ok) failures++;
}

const state = () =>
  page.evaluate(() => {
    const pb = window.__warehouseViewer.playback;
    return {
      scenario: pb.doc.scenario.scenario_id,
      pickers: pb.workers.picking.length,
      cursor: pb.cursor,
      clock: pb.clock,
      endTime: pb.endTime,
      accepted: pb.doc.run.orders_accepted,
      departed: pb.departed.length,
      queues: { picking: pb.queues.picking.length, packing: pb.queues.packing.length, qc: pb.queues.qc.length },
      issues: pb.issues.length,
      seed: pb.doc.run.seed,
    };
  });
const text = (sel) => page.locator(sel).first().innerText();
const waitForScenario = (id) =>
  page.waitForFunction((sid) => window.__warehouseViewer?.playback?.doc.scenario.scenario_id === sid, id, { timeout: 15000 });

try {
  await page.goto(url, { waitUntil: "networkidle" });
  await waitForScenario("p4_ia2");
  let s = await state();
  check("baseline trace loads by default", s.scenario === "p4_ia2" && s.pickers === 4 && s.seed === 331001);
  check("config card shows the seed", (await text(".config-card")).includes("331001"));

  // Step three events one at a time.
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Step to next event" }).click();
  s = await state();
  check("step applies exactly one event per click", s.cursor === 3, `cursor ${s.cursor}`);
  const latest = await text(".events li.latest .seq");
  check("event feed shows the latest event first", latest === "#2", latest);
  await page.getByRole("button", { name: "Previous event" }).click();
  check("previous event steps back", (await state()).cursor === 2);

  // Play, then pause: the clock must stop.
  await page.selectOption(".speed select", "20");
  await page.getByRole("button", { name: "Play" }).click();
  await page.waitForTimeout(1200);
  await page.getByRole("button", { name: "Pause" }).click();
  const paused = await state();
  await page.waitForTimeout(800);
  const later = await state();
  check("play advances the clock", paused.clock > 5, `clock ${paused.clock.toFixed(2)}`);
  check("pause freezes the clock", later.clock === paused.clock && later.cursor === paused.cursor);

  // Click a waiting or in-service order in the 3D view.
  const target = await page.evaluate(() => {
    const { playback: pb, scene } = window.__warehouseViewer;
    const id = pb.queues.picking[0] ?? [...pb.assignment.values()].find((v) => v != null);
    const mesh = scene.orders.get(id).mesh;
    const v = mesh.getWorldPosition(mesh.position.clone()).project(scene.camera);
    const r = scene.renderer.domElement.getBoundingClientRect();
    return { id, x: r.left + ((v.x + 1) / 2) * r.width, y: r.top + ((1 - v.y) / 2) * r.height };
  });
  await page.waitForTimeout(600); // let the box finish its display tween
  const target2 = await page.evaluate((id) => {
    const { scene } = window.__warehouseViewer;
    const mesh = scene.orders.get(id).mesh;
    const v = mesh.position.clone().project(scene.camera);
    const r = scene.renderer.domElement.getBoundingClientRect();
    return { x: r.left + ((v.x + 1) / 2) * r.width, y: r.top + ((1 - v.y) / 2) * r.height };
  }, target.id);
  await page.mouse.click(target2.x, target2.y);
  await page.waitForTimeout(300);
  const inspector = await text(".inspector");
  check("clicking an order opens the inspector", inspector.includes(`Order #${target.id}`), `order #${target.id}`);
  if (shots) await page.screenshot({ path: join(shots, "viewer-baseline.png") });

  // Switch scenario: the clock is kept so scenarios compare at the same moment.
  const before = await state();
  await page.locator(".sp-row").first().getByRole("button", { name: "3 pickers" }).click();
  await waitForScenario("p3_ia2");
  s = await state();
  check("scenario switch loads 3 pickers", s.pickers === 3);
  check("scenario switch keeps the clock", Math.abs(s.clock - before.clock) < 1e-9, `${s.clock.toFixed(2)} min`);
  check("selected order stays selected after the switch", (await text(".inspector")).includes(`Order #${target.id}`));

  // Camera presets and simple mode.
  for (const name of ["Isometric", "Top", "Overview", "Reset"]) await page.getByRole("button", { name, exact: true }).click();
  await page.getByLabel("Simple mode").check();
  await page.waitForTimeout(500);
  await page.getByLabel("Simple mode").uncheck();
  check("camera presets and simple mode run without errors", problems.length === 0, problems.join("; "));

  // Every scenario: seek to the end with the timeline and confirm final counts.
  const rows = page.locator(".sp-row");
  for (const [row, label, id] of [
    [0, "3 pickers", "p3_ia2"], [0, "4 pickers", "p4_ia2"], [0, "5 pickers", "p5_ia2"],
    [1, "3 pickers", "p3_ia1.5"], [1, "4 pickers", "p4_ia1.5"], [1, "5 pickers", "p5_ia1.5"],
  ]) {
    await rows.nth(row).getByRole("button", { name: label }).click();
    await waitForScenario(id);
    await page.waitForTimeout(200);
    const slider = page.getByRole("slider", { name: "Simulation time" });
    await slider.focus();
    await page.keyboard.press("End"); // range input: jump to its maximum (end of run)
    await page.waitForFunction(() => window.__warehouseViewer.playback.done, null, { timeout: 5000 });
    await page.waitForTimeout(300); // let the panels re-render
    s = await state();
    const status = await text(".status");
    const counts = status.match(/Completed\s*(\d+)\s*\/\s*(\d+)/);
    const ok =
      s.departed === s.accepted &&
      counts && Number(counts[1]) === s.accepted && Number(counts[2]) === s.accepted &&
      s.queues.picking + s.queues.packing + s.queues.qc === 0 &&
      s.issues === 0 && status.includes("✓ Trace check");
    check(
      `${s.scenario}: all ${s.accepted} orders completed at ${s.endTime.toFixed(1)} min, queues empty, trace check ✓`,
      !!ok,
      ok ? "" : JSON.stringify({ s, counts: counts?.slice(1) }),
    );
  }

  // Screenshots for the README (optional).
  if (shots) {
    await rows.nth(0).getByRole("button", { name: "5 pickers" }).click();
    await waitForScenario("p5_ia2");
    await page.getByRole("slider", { name: "Simulation time" }).focus();
    await page.keyboard.press("Home");
    await page.evaluate(() => window.__warehouseViewer.playback.seekTime(300));
    await page.waitForTimeout(800);
    await page.screenshot({ path: join(shots, "viewer-p5.png") });
  }
} catch (e) {
  failures++;
  console.log(`FAIL  unexpected error — ${e.message}`);
} finally {
  check("no console errors or page errors", problems.length === 0, problems.slice(0, 3).join("; "));
  await browser.close();
  await server.close();
}

console.log(failures ? `\n${failures} check(s) failed` : "\nAll browser checks passed");
process.exit(failures ? 1 : 0);
