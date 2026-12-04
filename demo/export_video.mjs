// Export the architecture walkthrough as an MP4 by stepping its clock frame by frame, so the video is exactly the
// page's animation. Uses headless Chrome over the DevTools protocol and ffmpeg; no npm packages (Node >= 22).
//
//   node demo/export_video.mjs                          -> demo/walkthrough.mp4 (1920x1080, 30 fps)
//   node demo/export_video.mjs --stills 5,40.5 --out DIR -> DIR/t005.0.png, DIR/t040.5.png (for checking frames)
import { spawn, execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FPS = Number(process.env.FPS || 30), W = 1920, H = 1080, PORT = 9300 + Math.floor(Math.random() * 600);
const argv = process.argv.slice(2), opt = name => (argv.includes(name) ? argv[argv.indexOf(name) + 1] : null);
const stills = opt("--stills"), outDir = opt("--out") || join(HERE, "stills");

const profile = mkdtempSync(join(tmpdir(), "walkthrough-profile-"));
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  "--hide-scrollbars", "--disable-gpu", "--force-color-profile=srgb", `--window-size=${W},${H}`, "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function getJSON(path) {
  for (let i = 0; i < 150; i++) {
    try { const r = await fetch(`http://127.0.0.1:${PORT}${path}`); if (r.ok) return await r.json(); } catch {}
    await sleep(100);
  }
  throw new Error("Chrome did not start");
}

let ws;
try {
  const page = (await getJSON("/json/list")).find(t => t.type === "page");
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.addEventListener("open", res, { once: true }); ws.addEventListener("error", rej, { once: true }); });
  let seq = 0;
  const pending = new Map();
  ws.addEventListener("message", ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  });
  const send = (method, params = {}) => new Promise((res, rej) => {
    const id = ++seq;
    pending.set(id, m => (m.error ? rej(new Error(`${method}: ${m.error.message}`)) : res(m.result)));
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression, awaitPromise = false) =>
    (await send("Runtime.evaluate", { expression, awaitPromise, returnByValue: true })).result.value;

  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await send("Page.enable");
  await send("Page.navigate", { url: "file://" + resolve(HERE, "walkthrough.html") + "?render=1" });
  for (let i = 0; i < 150 && (await evaluate("typeof renderAt === 'function' && document.fonts.status")) !== "loaded"; i++) await sleep(100);
  const total = await evaluate("TOTAL");

  async function shot(t, file) {
    await evaluate(`renderAt(${t})`);
    await evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))", true);
    const { data } = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(file, Buffer.from(data, "base64"));
  }

  if (stills) {
    mkdirSync(outDir, { recursive: true });
    for (const s of stills.split(",").map(Number)) await shot(s, join(outDir, `t${s.toFixed(1).padStart(5, "0")}.png`));
    console.log(`wrote ${stills.split(",").length} stills to ${outDir}`);
  } else {
    const frames = mkdtempSync(join(tmpdir(), "walkthrough-frames-"));
    const n = Math.round(total * FPS);
    for (let i = 0; i < n; i++) {
      await shot(i / FPS, join(frames, `f${String(i).padStart(5, "0")}.png`));
      if (i % (FPS * 10) === 0) process.stdout.write(`frame ${i}/${n}\n`);
    }
    const out = join(HERE, "walkthrough.mp4");
    execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", join(frames, "f%05d.png"),
      "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]);
    rmSync(frames, { recursive: true, force: true });
    console.log(`wrote ${out} (${n} frames, ${(n / FPS).toFixed(1)} s at ${FPS} fps)`);
  }
} finally {
  try { ws?.close(); } catch {}
  chrome.kill();
  await sleep(300);
  rmSync(profile, { recursive: true, force: true });
}
