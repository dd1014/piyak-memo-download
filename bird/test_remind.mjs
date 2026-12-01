// ⏰ 알림 · 공유로 보내기(안드로이드 2.6~) 화면 점검 — 가짜 다리를 심은 헤드리스 크롬.
// 쓰는 법: py -m http.server 8765 --directory web 를 띄운 뒤 node test_remind.mjs http://127.0.0.1:8765/ <그림 폴더>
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
  `--user-data-dir=${prof}`, "--no-first-run", "--disable-gpu", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, seq = 0;
const pending = new Map();
const send = (method, params = {}) => { const id = ++seq; ws.send(JSON.stringify({ id, method, params })); return new Promise((a, b) => pending.set(id, { a, b })); };
async function ev(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || "eval error");
  return r.result.value;
}
const old = Date.now() - 3 * 3600e3;
const FAKE = `if (!sessionStorage.getItem("seeded")) { sessionStorage.setItem("seeded", "1");
  localStorage.setItem("piyak.v1", JSON.stringify({ notes: [
    { id: "a", text: "장보기\\n우유", created: "2026-11-29T01:00:00Z", updated: "2026-11-29T01:00:00Z" },
    { id: "b", text: "지난 알림", remind: ${old}, created: "2026-11-29T01:00:00Z", updated: "2026-11-29T01:00:00Z" }],
    settings: { appInit: true } })); }
window.__calls = []; window.__share = "";
window.PiyakAndroid = {
  saveDb(j) { __calls.push(["saveDb", j]); }, bindWidget() {}, homeBirdOn() { return true; }, setHomeBird() {}, appVersion() { return "2.6"; },
  askNoti() { __calls.push(["askNoti"]); },
  takeShare() { const t = window.__share; window.__share = ""; return t; },
  closeFloat() {}, openApp() {} };`;

const checks = [];
const ok = (name, v) => { checks.push([name, !!v]); console.log((v ? "OK   " : "FAIL ") + name); };
const shot = async (name) => {
  const s = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(OUT, name), Buffer.from(s.data, "base64"));
};
const lastDb = `JSON.parse(__calls.filter(c => c[0] === "saveDb").pop()[1])`;
try {
  let list;
  for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); break; } catch { await sleep(250); } }
  ws = new WebSocket(list.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  ws.onmessage = (m) => { const d = JSON.parse(m.data);
    if (d.method === "Page.javascriptDialogOpening") { send("Page.handleJavaScriptDialog", { accept: false }); return; }
    if (d.id && pending.has(d.id)) { const p = pending.get(d.id); pending.delete(d.id); d.error ? p.b(new Error(d.error.message)) : p.a(d.result); } };
  await send("Page.enable");
  await send("Emulation.setFocusEmulationEnabled", { enabled: true });   // 헤드리스에서도 focus · blur 이벤트가 오게
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await send("Page.addScriptToEvaluateOnNewDocument", { source: FAKE });
  await send("Page.navigate", { url: URL_ });
  await sleep(1800);
  const $ = (id) => `document.getElementById("${id}")`;

  ok("지난 알림은 켤 때 지움", await ev(`!__piyak.db.notes.find(n => n.id === "b").remind`));
  await ev(`__piyak.openById("a")`);
  await sleep(300);
  await ev(`${$("eMore")}.click()`);
  await sleep(200);
  ok("⋯ 메뉴에 알림 맞추기", await ev(`getComputedStyle(${$("mRemind")}).display !== "none" && ${$("mRemind")}.textContent === "⏰ 알림 맞추기"`));
  await ev(`${$("mRemind")}.click()`);
  await sleep(200);
  ok("알림 창 열림 · 기본 1시간쯤 뒤", await ev(`${$("dlgRemind")}.open && !${$("rmOk")}.disabled`));
  ok("새 알림엔 없애기 숨김", await ev(`${$("rmClear")}.hidden`));
  await ev(`document.querySelector('[data-q="morning"]').click()`);
  const want = await ev(`(() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d.getTime(); })()`);
  ok("내일 아침 9시 단추", await ev(`${$("rmDay")}.textContent === "내일" && ${$("rmH")}.value === "9" && ${$("rmM")}.value === "00"`));
  await ev(`document.querySelector('[data-r="m"][data-k="1"]').click(); document.querySelector('[data-r="h"][data-k="1"]').click()`);
  ok("▲ 시 · 분(1분)", await ev(`${$("rmH")}.value === "10" && ${$("rmM")}.value === "01"`));
  await ev(`document.querySelector('[data-r="m"][data-k="1"]').dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }))`);
  await sleep(1100);
  await ev(`document.getElementById("dlgRemind").dispatchEvent(new PointerEvent("pointerup", { bubbles: true }))`);
  const held = +(await ev(`${$("rmM")}.value`));
  await sleep(300);
  ok("▲ 꾹 누르면 빠르게(멈추면 그대로) " + held, held >= 6 && +(await ev(`${$("rmM")}.value`)) === held);
  const type = (id, v) => ev(`(() => { const e = document.getElementById("${id}"); e.focus(); e.value = "${v}"; e.dispatchEvent(new Event("input", { bubbles: true })); })()`);
  await type("rmH", "14");
  ok("시 직접 쓰기 14 → 분 칸으로", await ev(`rmPick.getHours() === 14 && document.activeElement === ${$("rmM")}`));
  await type("rmM", "7");
  ok("분 직접 쓰기 7", await ev(`rmPick.getMinutes() === 7 && ${$("rmSub")}.textContent.includes("오후 2:07")`));
  await type("rmM", "75");
  await ev(`${$("rmM")}.blur()`);
  await sleep(50);
  ok("분 75 → 59 로 맞춤", await ev(`rmPick.getMinutes() === 59 && ${$("rmM")}.value === "59"`));
  await type("rmH", "a9");
  ok("숫자만 받음", await ev(`${$("rmH")}.value === "9" && rmPick.getHours() === 9`));
  await ev(`${$("rmH")}.blur()`);
  await ev(`document.querySelector('[data-r="d"][data-k="-1"]').click(); document.querySelector('[data-r="d"][data-k="-1"]').click()`);
  await ev(`for (let i = 0; i < 15; i++) document.querySelector('[data-r="h"][data-k="-1"]').click()`);
  ok("지난 시간이면 확인 못 함", await ev(`${$("rmOk")}.disabled && ${$("rmSub")}.classList.contains("warn")`));
  await ev(`document.querySelector('[data-q="morning"]').click()`);
  await shot("remind_dialog.png");
  await ev(`${$("rmOk")}.click()`);
  await sleep(200);
  ok("저장: remind = 내일 9시", await ev(`${lastDb}.notes.find(n => n.id === "a").remind`) === want);
  ok("알림 허용 물어봄", await ev(`__calls.some(c => c[0] === "askNoti")`));
  ok("토스트", await ev(`[...document.querySelectorAll(".toast")].some(t => t.textContent.includes("내일 오전 9:00"))`));
  await ev(`__piyak.closeEditor(false)`);
  await sleep(300);
  ok("목록에 ⏰ 내일 9:00", await ev(`[...document.querySelectorAll(".nrm")].map(e => e.textContent).join()`) === "⏰ 내일 9:00");
  await shot("remind_list.png");
  await ev(`__piyak.openById("a")`);
  await sleep(200);
  await ev(`${$("eMore")}.click()`);
  ok("⋯ 메뉴에 맞춘 시간", await ev(`${$("mRemind")}.textContent`) === "⏰ 알림 내일 9:00");
  await ev(`${$("mRemind")}.click()`);
  await sleep(200);
  ok("다시 열면 그 시간 · 없애기 보임", await ev(`${$("rmH")}.value === "9" && !${$("rmClear")}.hidden`));
  await ev(`${$("rmClear")}.click()`);
  ok("없애기", await ev(`!("remind" in ${lastDb}.notes.find(n => n.id === "a"))`));
  await ev(`__piyak.closeEditor(false)`);

  // 공유
  await ev(`window.__share = "재밌는 글\\nhttps://example.com/a"; __piyak.newFromShare()`);
  await sleep(300);
  ok("공유 → 새 쪽지로 열림", await ev(`!${$("editor")}.hidden && ${lastDb}.notes.some(n => n.text === "재밌는 글\\nhttps://example.com/a")`));
  ok("공유 토스트", await ev(`[...document.querySelectorAll(".toast")].some(t => t.textContent.includes("물어 왔어요"))`));
  await ev(`__piyak.closeEditor(false)`);
  const before = await ev(`__piyak.db.notes.length`);
  await ev(`__piyak.newFromShare()`);
  ok("빈 공유는 쪽지 안 만듦", await ev(`__piyak.db.notes.length`) === before);
  await ev(`sessionStorage.setItem("seeded", "1")`);
  await send("Page.navigate", { url: URL_ + "?float=1&share=1" });
  await ev(`0`).catch(() => {});
  await sleep(200);
  await send("Runtime.evaluate", { expression: `window.__share = "떠 있는 창 공유"` });
  await sleep(1600);
  // 창이 뜨기 전에 __share 를 못 심으면 시험이 무의미 → 심는 스크립트로 다시
  await send("Page.addScriptToEvaluateOnNewDocument", { source: `window.__share = "떠 있는 창 공유";` });
  await send("Page.navigate", { url: URL_ + "?float=1&share=1" });
  await sleep(1800);
  ok("떠 있는 창 share=1 → 새 쪽지", await ev(`!${$("editor")}.hidden && __piyak.db.notes.some(n => n.text === "떠 있는 창 공유")`));
  ok("설명서에 공유 · 알림", await ev(`GUIDE.includes("■ 다른 앱에서 보내기") && GUIDE.includes("■ ⏰ 알림")`));
} catch (e) {
  console.log("ERROR", e.message);
  checks.push(["error", false]);
} finally {
  chrome.kill();
  const bad = checks.filter((c) => !c[1]).length;
  console.log(`${checks.length - bad}/${checks.length}`);
  process.exit(bad ? 1 : 0);
}
