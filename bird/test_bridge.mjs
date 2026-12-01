// 안드로이드 앱 다리(PiyakAndroid) 점검 — 가짜 다리를 심은 헤드리스 크롬에서 웹앱이 다리를 제대로 부르는지 본다.
// 쓰는 법: node test_bridge.mjs http://127.0.0.1:8765/ <그림 폴더>
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const URL_ = process.argv[2] || "http://127.0.0.1:8765/";
const OUT = process.argv[3] || "shots";
mkdirSync(OUT, { recursive: true });
const PORT = 9339;
const prof = mkdtempSync(join(tmpdir(), "piyak_chrome_"));
const chrome = spawn("C:/Program Files/Google/Chrome/Application/chrome.exe", ["--headless=new", `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${prof}`, "--no-first-run", "--disable-gpu", "--window-size=390,844", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const res = {};
let ws, seq = 0;
const pending = new Map();
const send = (method, params = {}) => { const id = ++seq; ws.send(JSON.stringify({ id, method, params })); return new Promise((a, b) => pending.set(id, { a, b })); };
async function ev(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || "eval error");
  return r.result.value;
}
const FAKE = `window.__calls = []; window.PiyakAndroid = {
  saveDb(j) { __calls.push(["saveDb", j]); },
  saveFile(n, t, m) { __calls.push(["saveFile", n, m, t.length]); },
  bindWidget(w, id) { __calls.push(["bindWidget", w, id]); },
  homeBirdOn() { return !!window.__home; },
  setHomeBird(on) { __calls.push(["setHomeBird", on]); window.__home = on; } };`;

try {
  let list;
  for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); break; } catch { await sleep(250); } }
  ws = new WebSocket(list.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  const dialogs = [];
  ws.onmessage = (m) => { const d = JSON.parse(m.data);
    if (d.method === "Page.javascriptDialogOpening") {               // 확인 창: 처음은 「예」, 그다음은 확인
      dialogs.push(d.params.message.split("\n")[0]);
      send("Page.handleJavaScriptDialog", { accept: true });
      return;
    }
    if (d.id && pending.has(d.id)) { const p = pending.get(d.id); pending.delete(d.id); d.error ? p.b(new Error(d.error.message)) : p.a(d.result); } };
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await send("Page.addScriptToEvaluateOnNewDocument", { source: FAKE });
  await send("Page.navigate", { url: URL_ });
  await sleep(1500);

  await sleep(1200);
  res.first_run_dialogs = dialogs.slice();
  res.first_run_setHome = await ev(`JSON.stringify(__calls.filter(c => c[0] === "setHomeBird"))`);
  res.app_bird_hidden = await ev(`getComputedStyle(document.getElementById("bird")).display === "none"`);
  res.initial_saveDb = await ev(`__calls.filter(c => c[0] === "saveDb").length >= 1`);
  await ev(`document.getElementById("fab").click()`);
  await sleep(300);
  await ev(`(() => { const t = document.getElementById("text"); t.value = "위젯 시험\\n· 첫째 줄"; t.dispatchEvent(new Event("input")); })()`);
  await sleep(700);
  res.saveDb_has_text = await ev(`__calls.filter(c => c[0] === "saveDb").some(c => JSON.parse(c[1]).notes.some(n => n.text.includes("위젯 시험")))`);
  await ev(`document.getElementById("mDown").click()`);
  res.saveFile = await ev(`JSON.stringify(__calls.find(c => c[0] === "saveFile"))`);
  const id = await ev(`window.__piyak.db.notes[0].id`);
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);
  await ev(`window.__piyak.openById(${JSON.stringify(id)})`);
  await sleep(300);
  res.openById = await ev(`!document.getElementById("editor").hidden && document.getElementById("text").value.startsWith("위젯 시험")`);
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);
  await ev(`window.__piyak.openById("없는쪽지")`);
  res.missing_toast = await ev(`!!document.querySelector(".toast")`);
  await ev(`window.__piyak.newFromWidget(7)`);
  await sleep(300);
  res.bindWidget = await ev(`JSON.stringify(__calls.find(c => c[0] === "bindWidget"))`);
  res.new_editor_open = await ev(`!document.getElementById("editor").hidden`);
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);
  // 캐릭터: 경찰 병아리
  await ev(`(() => { const s = document.getElementById("setChar"); s.value = "police"; s.dispatchEvent(new Event("change")); })()`);
  await sleep(300);
  res.char_saved_to_widget = await ev(`JSON.parse(__calls.filter(c => c[0] === "saveDb").pop()[1]).settings.char`);
  res.char_options = await ev(`[...document.querySelectorAll("#setChar option")].map(o => o.textContent)`);
  await ev(`(() => { const b = window.__piyak.bird; b.flight = null; b.perch = null; b.state = "stand"; b.timer = 999; b.x = 150; b.y = b.ground(); b.show("stand"); b.place(); })()`);
  const shot = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(OUT, "m_police.png"), Buffer.from(shot.data, "base64"));
  await ev(`document.getElementById("btnSettings").click()`);
  await ev(`document.getElementById("btnGuide").click()`);
  await sleep(200);
  res.home_row_visible = await ev(`getComputedStyle(document.querySelector(".onlyapp")).display !== "none"`);
  res.home_checked = await ev(`document.getElementById("setHome").checked`);
  res.guide_widget = await ev(`document.getElementById("guideText").textContent.includes("위젯 붙이기")`);
} catch (e) {
  res.fail = String(e && e.stack || e);
} finally {
  try { ws && ws.close(); } catch {}
  chrome.kill();
}
console.log(JSON.stringify(res, null, 1));
process.exit(0);
