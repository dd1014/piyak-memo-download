// 앱 안 「업데이트」 알림 줄 점검(안드로이드 2.5~) — 가짜 다리를 심은 헤드리스 크롬.
// 쓰는 법: py -m http.server 8765 --directory web 를 띄운 뒤 node test_update.mjs http://127.0.0.1:8765/ <그림 폴더>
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
let ws, seq = 0;
const pending = new Map();
const send = (method, params = {}) => { const id = ++seq; ws.send(JSON.stringify({ id, method, params })); return new Promise((a, b) => pending.set(id, { a, b })); };
async function ev(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || "eval error");
  return r.result.value;
}
// 앱이 켜질 때 이미 새 판(2.6)을 찾아 둔 상태
const FAKE = `localStorage.setItem("piyak.v1", JSON.stringify({ notes: [], settings: { appInit: true } }));
window.__calls = []; window.PiyakAndroid = {
  saveDb(j) { __calls.push(["saveDb"]); }, bindWidget() {}, homeBirdOn() { return true; }, setHomeBird() {},
  appVersion() { return "2.5"; },
  updateState() { return "install"; },
  updateInfo() { return JSON.stringify({ name: "2.6", size: 240000, required: false }); },
  installApk() { __calls.push(["installApk"]); },
  checkUpdate() { __calls.push(["checkUpdate"]); } };`;

const checks = [];
const ok = (name, v) => { checks.push([name, !!v]); console.log((v ? "OK   " : "FAIL ") + name); };
const shot = async (name) => {
  const s = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(OUT, name), Buffer.from(s.data, "base64"));
};
try {
  let list;
  for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); break; } catch { await sleep(250); } }
  ws = new WebSocket(list.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  ws.onmessage = (m) => { const d = JSON.parse(m.data);
    if (d.method === "Page.javascriptDialogOpening") { send("Page.handleJavaScriptDialog", { accept: false }); return; }
    if (d.id && pending.has(d.id)) { const p = pending.get(d.id); pending.delete(d.id); d.error ? p.b(new Error(d.error.message)) : p.a(d.result); } };
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await send("Page.addScriptToEvaluateOnNewDocument", { source: FAKE });
  await send("Page.navigate", { url: URL_ });
  await sleep(1800);
  const $ = (id) => `document.getElementById("${id}")`;

  ok("켜자마자 알림 줄", await ev(`!${$("updBar")}.hidden`));
  ok("글: 새 버전 2.6 · 234KB", await ev(`${$("updMsg")}.textContent`) === "✨ 새 버전 2.6이 나왔어요 · 234KB");
  ok("나중에 보임", await ev(`!${$("updLater")}.hidden`));
  await shot("update_bar.png");
  await ev(`${$("updGo")}.click()`);
  ok("업데이트 → installApk", await ev(`__calls.some(c => c[0] === "installApk")`));
  ok("누르면 쪽지 저장(saveDb)", await ev(`__calls.filter(c => c[0] === "saveDb").length >= 2`));
  await ev(`__piyak.update("downloading", {name:"2.6"})`);
  ok("받는 중: 단추·나중에 숨김", await ev(`${$("updGo")}.hidden && ${$("updLater")}.hidden`));
  await ev(`__piyak.update("installFail", {msg:"INSTALL_FAILED_UPDATE_INCOMPATIBLE"})`);
  ok("실패: 이유 + 다시", await ev(`${$("updMsg")}.textContent.includes("INSTALL_FAILED") && ${$("updGo")}.textContent === "다시"`));
  await ev(`__piyak.update("install", {name:"2.6", required:true})`);
  ok("꼭 해야 하면 나중에 없음", await ev(`${$("updLater")}.hidden`));
  await ev(`${$("updLater")}.hidden = false; ${$("updLater")}.click()`);
  ok("나중에 → 닫힘", await ev(`${$("updBar")}.hidden`));
  await ev(`__piyak.openSettings()`);
  await sleep(300);
  ok("설정에 업데이트 확인", await ev(`!${$("btnUpdCheck")}.hidden`));
  await shot("update_settings.png");
  await ev(`${$("btnUpdCheck")}.click()`);
  ok("업데이트 확인 → checkUpdate", await ev(`__calls.some(c => c[0] === "checkUpdate")`));
  await ev(`__piyak.update("none", {})`);
  ok("최신이면 토스트", await ev(`[...document.querySelectorAll(".toast")].some(t => t.textContent === "지금이 최신이에요")`));
  await ev(`${$("btnUpdCheck")}.click(); __piyak.update("install", {name:"2.6"})`);
  ok("확인 중 새 판 → 설정 닫고 알림 줄", await ev(`!${$("dlgSettings")}.open && !${$("updBar")}.hidden`));
  ok("설명서에 업데이트", await ev(`GUIDE.includes("■ 업데이트")`));
} catch (e) {
  console.log("ERROR", e.message);
  checks.push(["error", false]);
} finally {
  chrome.kill();
  const bad = checks.filter((c) => !c[1]).length;
  console.log(`${checks.length - bad}/${checks.length}`);
  process.exit(bad ? 1 : 0);
}
