// 삐약메모 웹앱 점검 — 헤드리스 크롬(휴대폰 크기 390×844)을 CDP 로 움직여 기능을 확인하고 화면을 찍는다.
// 쓰는 법: node test_web.mjs <web 폴더 주소(http://127.0.0.1:8765/)> <찍은 그림 폴더>
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const URL_ = process.argv[2] || "http://127.0.0.1:8765/";
const OUT = process.argv[3] || "shots";
mkdirSync(OUT, { recursive: true });
const PORT = 9339;
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const prof = mkdtempSync(join(tmpdir(), "piyak_chrome_"));
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`,
  "--no-first-run", "--disable-gpu", "--window-size=390,844", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = {};
let ws, seq = 0;
const pending = new Map();

function send(method, params = {}) {
  const id = ++seq;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((res, rej) => pending.set(id, { res, rej }));
}
async function ev(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
async function shot(name) {
  const r = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(OUT, name), Buffer.from(r.data, "base64"));
}
async function tap(x, y) {
  await send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y }] });
  await send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
}

try {
  let list;
  for (let i = 0; i < 40; i++) {
    try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); break; } catch { await sleep(250); }
  }
  const page = list.find((t) => t.type === "page");
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id && pending.has(d.id)) { const p = pending.get(d.id); pending.delete(d.id); d.error ? p.rej(new Error(d.error.message)) : p.res(d.result); }
  };
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
  await send("Page.navigate", { url: URL_ });
  await sleep(1500);

  results.empty_shown = await ev(`!document.getElementById("empty").hidden`);
  await ev(`(() => { const P = window.__piyak; P.db.settings.show = true; })()`);

  // 쪽지 만들기 → 쓰기 → 저장 → 같은 내용 다시 저장 → 고쳐서 저장
  await ev(`document.getElementById("fab").click()`);
  await sleep(400);
  results.editor_open = await ev(`!document.getElementById("editor").hidden`);
  results.focused = await ev(`document.activeElement.id`);
  await ev(`(() => { const t = document.getElementById("text"); t.value = "장보기\\n· 우유\\n· 달걀\\n· 식빵"; t.dispatchEvent(new Event("input")); })()`);
  await ev(`window.__piyak.saveNow()`);
  await ev(`window.__piyak.saveNow()`);
  results.saves_after_dup = await ev(`window.__piyak.db.saves.length`);
  await sleep(300);
  await shot("m_editor.png");
  await ev(`(() => { const t = document.getElementById("text"); t.value += "\\n· 바나나"; t.dispatchEvent(new Event("input")); })()`);
  await ev(`window.__piyak.saveNow()`);
  results.saves_after_edit = await ev(`window.__piyak.db.saves.length`);

  // 목록으로 · 빈 쪽지는 안 남음
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);
  await ev(`document.getElementById("fab").click()`);
  await sleep(300);
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);
  results.cards = await ev(`document.querySelectorAll(".card").length`);
  await ev(`(() => { const P = window.__piyak; const n = P.newNote("오늘 할 일\\n· 회의 자료\\n· 3시 전화"); n.updated = new Date(Date.now() - 86400000).toISOString(); P.persist(); })()`);
  await ev(`location.reload()`);
  await sleep(1500);
  results.cards_after_reload = await ev(`document.querySelectorAll(".card").length`);
  await shot("m_list.png");

  // 저장 목록 → 옛 기록으로 되돌리기
  await ev(`document.getElementById("btnSaves").click()`);
  await sleep(300);
  results.save_items = await ev(`document.querySelectorAll("#saveList li").length`);
  await shot("m_saves.png");
  await ev(`window.__piyak.openRecord(window.__piyak.db.saves[1])`);
  await sleep(300);
  results.restore_visible = await ev(`!document.getElementById("recRestore").hidden`);
  await shot("m_record.png");
  await ev(`document.getElementById("recRestore").click()`);
  await sleep(400);
  results.restored_text_has_banana = await ev(`document.getElementById("text").value.includes("바나나")`);
  results.saves_after_restore = await ev(`window.__piyak.db.saves.length`);
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);

  // 병아리: 위치를 정해 놓고 두 번 톡톡 → 새 쪽지를 물어 옴
  await ev(`(() => { const b = window.__piyak.bird; b.flight = null; b.perch = null; b.state = "stand"; b.timer = 999; b.x = 120; b.y = b.ground(); b.show("stand"); b.place(); })()`);
  const [bx, by] = await ev(`(() => { const b = window.__piyak.bird; return [b.x + b.w / 2, b.y + b.h / 2]; })()`);
  results.bird_hit = await ev(`window.__piyak.bird.hit(${bx}, ${by})`);
  await tap(bx, by);
  await sleep(120);
  await tap(bx, by);
  await sleep(150);
  results.bird_state_after_double = await ev(`window.__piyak.bird.state`);
  await sleep(2500);
  results.editor_after_carry = await ev(`!document.getElementById("editor").hidden`);
  await shot("m_carry.png");
  await ev(`window.__piyak.closeEditor(false)`);
  await sleep(300);

  // 설정 창 · 서비스 워커
  await ev(`document.getElementById("btnSettings").click()`);
  await sleep(300);
  results.settings_open_after_bird_tap = await ev(`document.getElementById("dlgSettings").open`);
  await shot("m_settings.png");
  await ev(`document.getElementById("dlgSettings").close()`);
  await ev(`document.getElementById("btnSaves").click()`);
  await sleep(300);
  results.save_preview = await ev(`[...document.querySelectorAll("#saveList li small")].map(s => s.textContent)`);
  await ev(`document.getElementById("dlgSaves").close()`);
  const [fx, fy] = await ev(`(() => { const r = document.getElementById("fab").getBoundingClientRect(); const b = window.__piyak.bird;
    b.flight = null; b.perch = null; b.state = "stand"; b.timer = 999; b.x = r.left + r.width / 2 - b.w / 2; b.y = r.top + r.height / 2 - b.h / 2;
    b.show("stand"); b.place(); return [r.left + r.width / 2, r.top + r.height / 2]; })()`);
  await tap(fx, fy);
  await sleep(600);
  results.fab_wins_over_bird = await ev(`!document.getElementById("editor").hidden`);
  results.sw = await ev(`navigator.serviceWorker.getRegistration().then(r => !!r)`);
  results.errors = await ev(`window.__errors || []`);
} catch (e) {
  results.fail = String(e && e.stack || e);
} finally {
  try { ws && ws.close(); } catch {}
  chrome.kill();
}
console.log(JSON.stringify(results, null, 1));
process.exit(0);
