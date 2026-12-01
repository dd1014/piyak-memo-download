/* 삐약메모 웹앱 — 휴대폰용. 쪽지는 이 기기(localStorage)에만 저장한다.
 * 목록 → 쪽지(전체 화면, 줄노트) · 저장 단추를 누르면 「저장 목록」에 기록 · 병아리는 PC판과 같은 그림.
 */
"use strict";

const S = SPRITES;
const KEY = "piyak.v1";
const MAX_SAVES = 300;
const FONTS = {
  gothic: '"Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans KR", system-ui, sans-serif',
  myeongjo: '"AppleMyungjo", "Nanum Myeongjo", "Batang", "Noto Serif KR", serif',
  mono: '"D2Coding", "Nanum Gothic Coding", ui-monospace, monospace',
};
const ICON_PAL = { K: "#c0793a", B: "#ff9c9c", C: "#fff3d6", k: "#c0793a", W: "#ffffff", G: "#3faa55" };
const SAVE_ICON = ["KKKKKKKKK.", "KBCCCkCBBK", "KBCCCkCBBK", "KBBBBBBBBK", "KBWWWWWWBK",
                   "KBWKKKKWBK", "KBWWWWWWBK", "KBWKKKKWBK", "KBWWWWWWBK", "KKKKKKKKKK"];
const SAVED_ICON = ["..........", "........GG", ".......GGG", "......GGG.", "GG...GGG..",
                    "GGG.GGG...", ".GGGGG....", "..GGG.....", "...G......", ".........."];
const MUSIC_COLORS = ["#ff8fb1", "#7cc4ff", "#7be0a6", "#c9a0ff", "#ffb35c"];
const $ = (id) => document.getElementById(id);
const APP = window.PiyakAndroid || null;          // 안드로이드 앱 안에서 열렸을 때만 있음(위젯 다리)
const FLOAT = !!APP && /[?&]float=1/.test(location.search);   // 병아리를 눌러 뜬 작은 메모장 창

/* ------------------------------------------------------------ 저장 */
const DEFAULTS = { font: "gothic", size: 18, bird: 2, show: !window.PiyakAndroid, char: "chick", everywhere: true };
const FR = () => (S.chars && S.chars[db.settings.char]) || S.frames;      // 고른 캐릭터의 그림

function load() {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || "{}");
    return { notes: d.notes || [], saves: d.saves || [], settings: Object.assign({}, DEFAULTS, d.settings || {}) };
  } catch (e) {
    return { notes: [], saves: [], settings: Object.assign({}, DEFAULTS) };
  }
}
const db = load();
let persistTimer = null;

function persist() {
  clearTimeout(persistTimer);
  persistTimer = null;
  try {
    localStorage.setItem(KEY, JSON.stringify(db));
    if (APP) APP.saveDb(JSON.stringify({ notes: db.notes, settings: db.settings }));   // 위젯도 새로 그림
    return true;
  } catch (e) {
    alert("저장 공간이 모자라요.\n저장 목록에서 옛 기록을 몇 개 지워 주세요.");
    return false;
  }
}
function persistLater() {
  clearTimeout(persistTimer);
  persistTimer = setTimeout(persist, 400);
}
if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
window.addEventListener("pagehide", () => persistTimer && persist());
document.addEventListener("visibilitychange", () => document.hidden && persistTimer && persist());

/** 앱 화면과 떠 있는 메모장은 같은 저장소를 쓴다 — 다른 쪽이 고치면 다시 읽는다. */
function reloadDb() {
  if (persistTimer) return;                               // 이쪽에서 쓰는 중이면 이쪽이 먼저
  let d;
  try { d = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { return; }
  db.notes = d.notes || [];
  db.saves = d.saves || [];
  Object.assign(db.settings, d.settings || {});
  if (cur) {
    const n = findNote(cur.id);
    if (n) {
      cur = n;
      const [t, b] = splitText(n.text);
      if (t !== ti.value || b !== ta.value) setEditorText(n.text);
    } else {                                              // 다른 쪽에서 지운 쪽지
      cur = null;
      ed.hidden = true;
      ta.blur();
      ti.blur();
    }
  }
  renderList();
  drawEditor();
  applySettings();
}
window.addEventListener("storage", (e) => { if (e.key === KEY) reloadDb(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden && APP) reloadDb(); });

const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
const nowIso = () => new Date().toISOString();
const pad = (n) => String(n).padStart(2, "0");
function fmt(iso) {
  const d = new Date(iso), t = new Date();
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (d.toDateString() === t.toDateString()) return `오늘 ${hm}`;
  const y = new Date(t); y.setDate(t.getDate() - 1);
  if (d.toDateString() === y.toDateString()) return `어제 ${hm}`;
  return `${d.getFullYear() !== t.getFullYear() ? d.getFullYear() + "년 " : ""}${d.getMonth() + 1}월 ${d.getDate()}일 ${hm}`;
}
const titleOf = (text) => ((text || "").split("\n").find((l) => l.trim()) || "").trim() || "빈 쪽지";

/* ------------------------------------------------------------ 제목 · 본문
   쪽지 글(note.text)은 지금처럼 한 덩어리로 저장하고, 첫 줄을 제목으로 본다(제목 + "\n" + 본문). */
function splitText(text) {
  const s = text || "", nl = s.indexOf("\n");
  return nl < 0 ? [s, ""] : [s.slice(0, nl), s.slice(nl + 1)];
}
const joinParts = (title, body) => title + (body ? "\n" + body : "");
/** 목록에 나오는 제목: 첫 줄(체크리스트의 ☐ ☑ 는 뺌). 비어 있으면 「제목 없음」 */
function listTitle(text) {
  return splitText(text)[0].replace(/^[☐☑]\s*/, "").trim() || "제목 없음";
}
/** 앱 목록 카드의 둘째 줄: 본문에서 처음 나오는 글 있는 줄(☐ ☑ 는 뺌). 없으면 "" */
function listPreview(text) {
  for (const line of splitText(text)[1].split("\n")) {
    const s = line.replace(/^[☐☑]\s*/, "").trim();
    if (s) return s;
  }
  return "";
}

/* ------------------------------------------------------------ 디데이
   쪽지마다 날짜 하나: note.dday = "YYYY-MM-DD"(그 기기의 날짜). 오늘 0시 기준 남은 날. */
const pad2 = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
const dayStart = (d = new Date()) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
function parseYmd(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || "");
  return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
}
/** 남은 날(오늘이면 0, 지났으면 음수). 날짜가 없으면 null */
function ddayDiff(note, now = new Date()) {
  const t = parseYmd(note && note.dday);
  return t ? Math.round((t - dayStart(now)) / 86400000) : null;
}
/** 표에 쓸 글자와 색 종류: far(8일 이상) · near(7일 이내) · today · past */
function ddayInfo(note, now = new Date()) {
  const n = ddayDiff(note, now);
  if (n === null) return null;
  return { n, label: n === 0 ? "D-day ✦" : n > 0 ? "D-" + n : "D+" + -n, cls: n < 0 ? "past" : n === 0 ? "today" : n <= 7 ? "near" : "far" };
}
/** 날짜를 년·월·일 단위로 옮긴다(31일에서 한 달 뒤 → 그 달 마지막 날) */
function shiftDate(d, unit, k) {
  if (unit === "d") return new Date(d.getFullYear(), d.getMonth(), d.getDate() + k);
  const first = new Date(d.getFullYear(), d.getMonth() + (unit === "y" ? 12 * k : k), 1);
  const last = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  return new Date(first.getFullYear(), first.getMonth(), Math.min(d.getDate(), last));
}
/** 목록 순서: 오늘 이후 디데이는 가까운 날부터 맨 위, 나머지(디데이 없음 · 지난 날)는 고친 순서 */
function listOrder(notes, now = new Date()) {
  const rank = (n) => { const d = ddayDiff(n, now); return d !== null && d >= 0 ? d : null; };
  const recent = (a, b) => (b.updated || "").localeCompare(a.updated || "");
  return [...notes].sort((a, b) => {
    const ra = rank(a), rb = rank(b);
    if (ra !== null && rb !== null) return ra - rb || recent(a, b);
    if (ra !== null) return -1;
    if (rb !== null) return 1;
    return recent(a, b);
  });
}
const findNote = (id) => db.notes.find((n) => n.id === id);

/* ------------------------------------------------------------ 픽셀 그림 */
function pixCanvas(rows, pal, scale = 1, flip = false) {
  const c = document.createElement("canvas");
  c.width = rows[0].length * scale;
  c.height = rows.length * scale;
  const x = c.getContext("2d");
  rows.forEach((r, y) => {
    const rr = flip ? [...r].reverse() : [...r];
    rr.forEach((ch, i) => {
      if (ch !== "." && pal[ch]) {
        x.fillStyle = pal[ch];
        x.fillRect(i * scale, y * scale, scale, scale);
      }
    });
  });
  return c;
}
const pixURL = (rows, pal, scale = 4) => pixCanvas(rows, pal, scale).toDataURL();

/** 쪽지 색(PC판 paper.COLORS) — 없거나 모르는 색이면 크림 */
const COLORS = S.paper.colors || { cream: { name: "크림", paper: S.paper.paperColor, outer: S.paper.outer, inner: S.paper.inner, rule: S.paper.rule } };
const theme = (note) => COLORS[note && note.color] || COLORS.cream;
function paintColor(el, th) {                     // 종이 · 줄 · 단추 글자 색을 그 요소 안에만
  el.style.setProperty("--paper", th.paper);
  el.style.setProperty("--rule", th.rule);
  el.style.setProperty("--tline", th.outer);                // 제목 아래 줄 색
  if (th.btn) { el.style.setProperty("--btn", th.btn); el.style.setProperty("--btn-hot", th.hot); }
}

/** 쪽지 종이 꾸밈 — PC판 paper.py 의 draw() 와 같은 그림. U = 픽셀 한 칸(CSS px). th = 쪽지 색 */
function drawPaper(cv, collapsed, U, th = COLORS.cream) {
  const w = cv.clientWidth, h = cv.clientHeight;
  if (!w || !h) return;
  const dpr = window.devicePixelRatio || 1;
  cv.width = Math.round(w * dpr);
  cv.height = Math.round(h * dpr);
  const c = cv.getContext("2d");
  c.setTransform(dpr, 0, 0, dpr, 0, 0);
  const P = S.paper, wu = Math.floor(w / U), hu = Math.floor(h / U);
  const rect = (x0, y0, x1, y1, col) => { c.fillStyle = col; c.fillRect(x0 * U, y0 * U, (x1 - x0 + 1) * U, (y1 - y0 + 1) * U); };
  const pic = (rows, x, y) => rows.forEach((r, j) => [...r].forEach((ch, i) => { if (ch !== ".") rect(x + i, y + j, x + i, y + j, P.pal[ch]); }));
  if (collapsed === "list") {                       // 떠 있는 목록 창: 종이를 테두리 안쪽에만 칠하고, 모서리 계단 바깥은 투명하게
    rect(1, 1, wu - 2, hu - 2, th.paper);
    for (const fx of [false, true]) for (const fy of [false, true]) {
      for (const [x, y] of [[1, 1], [2, 1], [3, 1], [1, 2], [1, 3]]) c.clearRect((fx ? wu - 1 - x : x) * U, (fy ? hu - 1 - y : y) * U, U, U);
    }
  }
  rect(4, 1, wu - 5, 2, th.outer); rect(4, hu - 3, wu - 5, hu - 2, th.outer);
  rect(1, 4, 2, hu - 5, th.outer); rect(wu - 3, 4, wu - 2, hu - 5, th.outer);
  rect(9, 5, wu - 10, 5, th.inner); rect(9, hu - 6, wu - 10, hu - 6, th.inner);
  rect(5, 9, 5, hu - 10, th.inner); rect(wu - 6, 9, wu - 6, hu - 10, th.inner);
  for (const fx of [false, true]) for (const fy of [false, true]) {
    const X = (x) => (fx ? wu - 1 - x : x), Y = (y) => (fy ? hu - 1 - y : y);
    for (const [x, y] of [[2, 2], [3, 2], [2, 3], [3, 3]]) rect(X(x), Y(y), X(x), Y(y), th.outer);
    for (const [x, y] of [[8, 6], [7, 7], [6, 8]]) rect(X(x), Y(y), X(x), Y(y), th.inner);
    pic(P.diamond, Math.min(X(4), X(6)), Math.min(Y(4), Y(6)));
  }
  if (collapsed === "list") {                                          // 목록 창: 왼쪽 아래 작은 꽃만(테두리 칸보다 두 배 크게)
    P.flowerS.forEach((r, j) => [...r].forEach((ch, i) => {
      if (ch !== ".") { c.fillStyle = P.pal[ch]; c.fillRect((10 + i * 2) * U, (hu - 21 + j * 2) * U, 2 * U, 2 * U); }
    }));
    return;
  }
  if (collapsed) return;
  pic(P.sun, Math.floor(wu / 2) - 5, 6);
  const by = hu - 25;
  pic(P.flower, 9, by + 9); pic(P.flowerS, 18, by + 13); pic(P.heart, 17, by + 3);
  pic(P.spark, 9, by + 4); pic(P.spark, 26, by + 9);
}

/* ------------------------------------------------------------ 목록 */
function renderList() {
  const list = $("list");
  list.textContent = "";
  const notes = listOrder(db.notes);
  $("empty").hidden = notes.length > 0;
  for (const n of notes) {                                // 앱 화면: 쪽지 색 카드(제목 · 본문 첫 줄 · 디데이 · 날짜). 떠 있는 창: 제목 한 줄(색 막대)
    const row = document.createElement("article");
    row.className = "nrow";
    row.dataset.id = n.id;
    row.style.setProperty("--bar", theme(n).outer);
    row.style.setProperty("--card", theme(n).paper);
    const box = document.createElement("div");
    box.className = "ntext";
    const h3 = document.createElement("h3");
    h3.textContent = listTitle(n.text);
    box.append(h3);
    const pre = listPreview(n.text);
    if (pre) {
      const p = document.createElement("p");
      p.className = "npre";
      p.textContent = pre;
      box.append(p);
    }
    row.append(box);
    const side = document.createElement("div");
    side.className = "nside";
    const dd = ddayInfo(n);
    if (dd) {
      const badge = document.createElement("span");
      badge.className = "dd " + dd.cls;
      badge.textContent = dd.label;
      side.append(badge);
    }
    if (n.remind > Date.now()) {                          // 알림을 맞춘 쪽지: ⏰ 시간
      const r = document.createElement("span");
      r.className = "nrm";
      r.textContent = "⏰ " + remindShort(n.remind);
      side.append(r);
    }
    const when = new Date(n.updated || n.created || Date.now());
    if (!isNaN(when)) {
      const t = document.createElement("time");
      t.className = "ndate";
      t.textContent = `${when.getMonth() + 1}.${pad2(when.getDate())}`;
      side.append(t);
    }
    row.append(side);
    row.addEventListener("click", () => { if (!suppressClick) openEditor(n, row.getBoundingClientRect(), false); });
    attachLongPress(row, n);
    list.append(row);
  }
  if (FLOAT) drawListSheet();
}

/** 떠 있는 창의 목록 바탕: 쪽지 종이(얇은 이중 테두리 · 모서리 마름모 · 왼쪽 아래 꽃). 창 크기가 바뀌면 다시 그림 */
function drawListSheet() {
  const cv = $("listDeco");
  if (cv) drawPaper(cv, "list", 1, COLORS.cream);                   // 칸 1px — 쪽지 안쪽(2.4px)보다 가는 테두리
}

/** 목록 줄을 꾹 누르면 「삭제하시겠습니까?」. 손가락이 움직이거나(스크롤) 일찍 떼면 취소 */
let suppressClick = false;
function attachLongPress(row, n) {
  let timer = null, sx = 0, sy = 0;
  const cancel = () => { clearTimeout(timer); timer = null; };
  row.addEventListener("pointerdown", (e) => {
    sx = e.clientX;
    sy = e.clientY;
    cancel();
    timer = setTimeout(() => {
      timer = null;
      suppressClick = true;                                 // 손을 뗄 때 뒤따르는 눌림(쪽지 열기)을 막음
      setTimeout(() => { suppressClick = false; }, 800);
      if (navigator.vibrate) navigator.vibrate(30);
      askDelete(n.id);
    }, 550);
  });
  row.addEventListener("pointermove", (e) => { if (timer && Math.hypot(e.clientX - sx, e.clientY - sy) > 10) cancel(); });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) row.addEventListener(type, cancel);
  row.addEventListener("contextmenu", (e) => e.preventDefault());
}
function askDelete(id) {
  const n = findNote(id);
  if (!n) return;
  if (!confirm(`「${listTitle(n.text)}」\n삭제하시겠습니까?\n(저장 목록의 기록은 남아요)`)) return;
  db.notes = db.notes.filter((x) => x.id !== id);
  persist();
  renderList();
  toast("지웠어요");
}

/* ------------------------------------------------------------ 쪽지 화면 */
let cur = null;                 // 열린 쪽지
const ed = $("editor"), ta = $("text"), ti = $("title");   // ti = 제목 칸(첫 줄) · ta = 본문 칸

const joinText = () => joinParts(ti.value, ta.value);
function setEditorText(text) {
  const [t, b] = splitText(text);
  ti.value = t;
  ta.value = b;
}
/** 칸에 적힌 것이 저장된 글과 다른가(끝의 빈 줄 차이 같은 건 같은 글로 봄) */
function editorChanged() {
  const [t, b] = splitText(cur && cur.text);
  return t !== ti.value || b !== ta.value;
}

function editorScale() {
  const k = FLOAT ? 1.2 : Math.min(window.innerWidth, 900) < 520 ? 1.5 : 2;   // 떠 있는 창은 꾸밈을 작게
  document.documentElement.style.setProperty("--k", k);
  return 2 * k;
}
function drawEditor() {
  if (ed.hidden) return;
  paintColor($("paper"), theme(cur));
  if (FLOAT) {                                           // 떠 있는 창: 목록 창과 같은 얇은 테두리 종이(쪽지 색은 반영)
    editorScale();
    drawPaper($("paperDeco"), "list", 1, theme(cur));
  } else {
    drawPaper($("paperDeco"), false, editorScale(), theme(cur));
  }
}

/** ⋯ 메뉴의 쪽지 색 단추: 누르면 그 쪽지만 그 색이 된다. */
function renderSwatches() {
  const box = $("mColors");
  box.textContent = "";
  for (const [key, th] of Object.entries(COLORS)) {
    const b = document.createElement("button");
    b.className = "swatch" + ((cur && theme(cur) === th) ? " on" : "");
    b.style.background = th.paper;
    b.style.borderColor = th.outer;
    b.setAttribute("aria-label", th.name);
    b.innerHTML = `<i style="background:${th.outer}"></i><span>${th.name}</span>`;
    b.addEventListener("click", () => {
      if (!cur) return;
      cur.color = key;
      persist();
      drawEditor();
      $("dlgMore").close();
    });
    box.append(b);
  }
}

function newNote(text = "") {
  const n = { id: uid(), text, created: nowIso(), updated: nowIso() };
  db.notes.push(n);
  persist();
  return n;
}

function openEditor(note, origin, focus) {
  if (cur) flushNote();
  cur = note;
  setEditorText(note.text);
  const wasHidden = ed.hidden;
  ed.hidden = false;
  drawEditor();
  updateDdayBadge();
  if (focus) (ti.value ? ta : ti).focus();                // 새 쪽지는 제목 칸부터
  if (wasHidden) {
    history.pushState({ ed: note.id }, "");
    if (origin && ed.animate && !FLOAT) {                // 떠 있는 창은 커졌다 줄어드는 효과 없이 안쪽만 바뀜
      const ox = origin.left + (origin.width || 0) / 2, oy = origin.top + (origin.height || 0) / 2;
      ed.style.transformOrigin = `${ox}px ${oy}px`;
      ed.animate([{ transform: "scale(0.08)", opacity: 0.4 }, { transform: "scale(1)", opacity: 1 }],
                 { duration: 260, easing: "cubic-bezier(.2,.8,.3,1.2)" });
    }
  } else {
    history.replaceState({ ed: note.id }, "");
  }
  ta.scrollTop = 0;
  if (db.settings.show && !FLOAT) setTimeout(() => bird.perchOn($("paper")), 200);
}

function flushNote() {
  if (!cur) return;
  if (editorChanged()) { cur.text = joinText(); cur.updated = nowIso(); }
  persist();
}

function closeEditor(fromPop) {
  if (!cur) return;
  flushNote();
  if (!cur.text.trim()) {                               // 아무것도 안 쓴 쪽지는 남기지 않는다
    db.notes = db.notes.filter((n) => n !== cur);
    persist();
  }
  cur = null;
  ed.hidden = true;
  ta.blur();
  ti.blur();
  renderList();
  if (!fromPop && history.state && history.state.ed) history.back();
  if (bird.perch && bird.perch.el === $("paper")) bird.takeOff();
}

window.addEventListener("popstate", () => {
  document.querySelectorAll("dialog[open]").forEach((d) => d.close());
  if (cur) closeEditor(true);
});

function onEdit() {
  if (!cur) return;
  cur.text = joinText();
  cur.updated = nowIso();
  persistLater();
}
ta.addEventListener("input", onEdit);
ti.addEventListener("input", onEdit);
ta.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); saveNow(); }
  else if (e.key === "Backspace" && ta.selectionStart === 0 && ta.selectionEnd === 0) {   // 본문 맨 앞에서 지우기 → 제목 끝으로
    e.preventDefault();
    ti.focus();
    ti.setSelectionRange(ti.value.length, ti.value.length);
  }
});
ti.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); saveNow(); }
  else if (e.key === "Enter" || e.keyCode === 13) {                                          // 제목에서 엔터 → 본문으로
    e.preventDefault();
    ta.focus();
    ta.setSelectionRange(0, 0);
  }
});

/* ------------------------------------------------------------ 체크리스트
   ☐ 글 / ☑ 글 줄. 엔터를 누르면 다음 줄에 ☐ 가 생기고, 빈 ☐ 줄에서 엔터를 한 번 더 누르면 ☐ 가 사라져
   (줄바꿈해도 ☐ 가 안 생기는 보통 글쓰기). ☐ 를 뗀 뒤에는 엔터를 몇 번 눌러도 ☐ 가 다시 생기지 않는다 —
   다시 쓰려면 ☑ 단추(11-24 「빈 줄에서 엔터 → ☐ 다시」 규칙을 뺌: 써 보니 ☐ 없이 줄바꿈하며 쓰는 걸 방해함).
   한글을 쓰는 중에 엔터를 눌러도 글이 깨지지 않게, 엔터가 들어간 '뒤에' 줄을 고친다. */
const BOX = "☐ ", MARK = /^[☐☑] ?/;
let preLen = -1;
ta.addEventListener("beforeinput", () => { preLen = ta.value.length; });
function touchText() {
  if (!cur) return;
  cur.text = joinText();
  cur.updated = nowIso();
  persistLater();
}
function setText(from, to, text) {                       // [from,to) 를 바꾸고 커서를 글 끝으로
  ta.setRangeText(text, from, to, "end");
  touchText();
}
ta.addEventListener("input", (e) => {
  if (!cur || ta.selectionStart !== ta.selectionEnd) return;
  const v = ta.value, c = ta.selectionStart;
  const typedEnter = v[c - 1] === "\n" && v.length === preLen + 1 && !(e.inputType || "").startsWith("delete");
  preLen = -1;
  if (typedEnter) {
    const ps = v.lastIndexOf("\n", c - 2) + 1, prev = v.slice(ps, c - 1);       // 방금 엔터로 끝낸 줄
    const m = prev.match(MARK);
    if (m) {
      if (prev.slice(m[0].length).trim() === "" && v.slice(c).split("\n")[0] === "") setText(ps, c, "");   // 빈 ☐ 줄에서 엔터 → ☐ 없애기
      else setText(c, c, BOX);                                                                              // 다음 줄에 ☐
    }
  } else if ((e.inputType || "") === "deleteContentBackward") {                  // 지우다가 ☐ 만 남으면 같이 지움
    const ls = v.lastIndexOf("\n", c - 1) + 1, le = v.indexOf("\n", c) < 0 ? v.length : v.indexOf("\n", c);
    if (/^[☐☑]$/.test(v.slice(ls, le)) && c === le) setText(ls, le, "");
  }
});
/** ☐ 단추: 커서가 있는 줄(여러 줄 고르면 그 줄들)에 ☐ 를 붙이거나 뗀다. */
function toggleBoxes() {
  if (!cur) return;
  const v = ta.value, a = ta.selectionStart, b = ta.selectionEnd;
  const ls = v.lastIndexOf("\n", a - 1) + 1;
  let le = v.indexOf("\n", Math.max(a, b - (b > a && v[b - 1] === "\n" ? 1 : 0)));
  if (le < 0) le = v.length;
  const lines = v.slice(ls, le).split("\n");
  const allBox = lines.every((l) => MARK.test(l));
  const out = lines.map((l) => (allBox ? l.replace(MARK, "") : (MARK.test(l) ? l : BOX + l))).join("\n");
  ta.focus();
  ta.setRangeText(out, ls, le, "end");
  if (a === b) ta.setSelectionRange(ls + out.length, ls + out.length);
  touchText();
}
$("eCheck").addEventListener("click", toggleBoxes);
/** ☐ 를 톡 누르면 ☑ (한 번 더 누르면 ☐). */
ta.addEventListener("click", () => {
  if (!cur || ta.selectionStart !== ta.selectionEnd) return;
  const v = ta.value, p = ta.selectionStart, ls = v.lastIndexOf("\n", p - 1) + 1;
  if (p > ls + 1 || (v[ls] !== "☐" && v[ls] !== "☑")) return;
  const done = v[ls] === "☐";
  ta.setRangeText(done ? "☑" : "☐", ls, ls + 1, "preserve");
  ta.setSelectionRange(p, p);
  touchText();
});

/** 저장 단추: 바로 저장 + 저장 목록에 기록(같은 내용이면 한 번만). */
function saveNow() {
  if (!cur) return;
  flushNote();
  const added = addRecord(cur);
  persist();
  flash(added ? "저장했어요 · 저장 목록에 기록" : "이미 저장된 내용이에요");
}
function addRecord(note) {
  const text = note.text || "";
  if (!text.trim()) return false;
  const last = db.saves.find((r) => r.noteId === note.id);
  if (last && last.text === text) return false;
  db.saves.unshift({ id: uid(), noteId: note.id, text, time: nowIso() });
  if (db.saves.length > MAX_SAVES) db.saves.length = MAX_SAVES;
  return true;
}
let flashTimer = null;
function flash(msg) {
  const img = $("icoSave"), tip = $("savedTip");
  img.src = ICONS.saved;
  tip.textContent = msg;
  tip.hidden = false;
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => { img.src = ICONS.save; tip.hidden = true; }, 1300);
}

/* ------------------------------------------------------------ 파일 */
function download(name, text, type) {
  if (APP) { APP.saveFile(name, text, (type || "text/plain").split(";")[0]); return; }   // 앱: 저장할 곳 고르기 창
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  document.body.append(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
}
const safeName = (s) => s.replace(/[\\/:*?"<>|]/g, "").trim().slice(0, 30);
function downloadNote(note) {
  const name = safeName(titleOf(note.text)) || "삐약메모";
  download(`${name}.txt`, "﻿" + (note.text || "").replace(/\n/g, "\r\n"), "text/plain;charset=utf-8");
}
async function readTextFile(file) {
  const buf = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(buf).replace(/^﻿/, "");
  } catch (e) {
    try { return new TextDecoder("euc-kr").decode(buf); } catch (e2) { return new TextDecoder().decode(buf); }
  }
}
$("fileTxt").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  const text = (await readTextFile(f)).replace(/\r\n/g, "\n");
  const n = newNote(text);
  renderList();
  openEditor(n, null, false);
});

/* ------------------------------------------------------------ 저장 목록 */
function renderSaves() {
  const ul = $("saveList");
  ul.textContent = "";
  if (!db.saves.length) {
    const li = document.createElement("li");
    li.className = "none";
    li.textContent = "아직 기록이 없어요. 쪽지에서 저장 단추(분홍 디스켓)를 눌러 보세요.";
    ul.append(li);
    return;
  }
  for (const r of db.saves) {
    const li = document.createElement("li");
    const b = document.createElement("b");
    const t = document.createElement("time");
    b.textContent = titleOf(r.text);
    t.textContent = fmt(r.time);
    const rest = r.text.split("\n").map((l) => l.trim().replace(/^[·•\-*]\s*/, "")).filter(Boolean).slice(1).join(" · ");
    const sm = document.createElement("small");
    sm.textContent = rest;
    li.append(b, sm, t);
    if (!findNote(r.noteId)) {
      const g = document.createElement("span");
      g.className = "gone";
      g.textContent = "지운 쪽지";
      li.append(g);
    }
    li.addEventListener("click", () => openRecord(r));
    ul.append(li);
  }
}
let curRecord = null;
function openRecord(r) {
  curRecord = r;
  $("recTitle").textContent = titleOf(r.text);
  $("recTime").textContent = fmt(r.time) + " 저장";
  $("recText").textContent = r.text;
  $("recRestore").hidden = !findNote(r.noteId);
  $("dlgRecord").showModal();
}
$("recOpen").addEventListener("click", () => {
  const n = newNote(curRecord.text);
  closeDialogs();
  renderList();
  openEditor(n, null, false);
});
$("recRestore").addEventListener("click", () => {
  const n = findNote(curRecord.noteId);
  if (!n) return;
  if (cur === n) flushNote();
  addRecord(n);                                          // 되돌리기 전 글도 기록에 남긴다
  n.text = curRecord.text;
  n.updated = nowIso();
  persist();
  closeDialogs();
  renderList();
  if (cur === n) setEditorText(n.text);
  else openEditor(n, null, false);
  flash("기록으로 되돌렸어요");
});
$("recDel").addEventListener("click", () => {
  if (!confirm("이 기록을 지울까요?")) return;
  db.saves = db.saves.filter((r) => r !== curRecord);
  persist();
  $("dlgRecord").close();
  renderSaves();
});
$("recCancel").addEventListener("click", () => $("dlgRecord").close());

/* ------------------------------------------------------------ 창(대화상자) */
function closeDialogs() { document.querySelectorAll("dialog[open]").forEach((d) => d.close()); }
document.querySelectorAll("dialog").forEach((d) =>
  d.addEventListener("click", (e) => { if (e.target === d) d.close(); }));   // 바깥을 누르면 닫힘

$("btnSaves").addEventListener("click", () => { renderSaves(); $("dlgSaves").showModal(); });
$("btnCloseSaves").addEventListener("click", () => $("dlgSaves").close());
$("eBack").addEventListener("click", () => closeEditor(false));
$("eSave").addEventListener("click", saveNow);
$("eMore").addEventListener("click", () => {
  flushNote();
  renderSwatches();
  $("mDday").textContent = cur && cur.dday ? "디데이 바꾸기" : "디데이 달기";
  $("mRemind").textContent = cur && cur.remind > Date.now() ? "⏰ 알림 " + remindShort(cur.remind) : "⏰ 알림 맞추기";
  $("dlgMore").showModal();
});

/* 디데이 달기: ▲▼ 로 년·월·일을 고른다(떠 있는 창에서도 되도록 휴대폰 기본 달력 창은 안 씀) */
let ddPick = dayStart();
const WEEK = ["일", "월", "화", "수", "목", "금", "토"];
function updateDdayBadge() {
  const b = $("eDday"), dd = ddayInfo(cur);
  b.hidden = !dd;
  $("paper").classList.toggle("has-dd", !!dd);            // 제목이 표 밑으로 안 들어가게 오른쪽을 비움
  if (dd) { b.textContent = dd.label; b.className = "dd ddbadge " + dd.cls; }
}
function drawDday() {
  $("ddY").textContent = ddPick.getFullYear();
  $("ddM").textContent = ddPick.getMonth() + 1;
  $("ddD").textContent = ddPick.getDate();
  $("ddWeek").textContent = `${ddPick.getFullYear()}. ${pad2(ddPick.getMonth() + 1)}. ${pad2(ddPick.getDate())} (${WEEK[ddPick.getDay()]})`;
  const info = ddayInfo({ dday: ymd(ddPick) });
  const big = $("ddPreview");
  big.textContent = info.label;
  big.className = "ddbig " + info.cls;
  $("ddSub").textContent = info.n === 0 ? "오늘이에요!" : info.n > 0 ? `오늘부터 ${info.n}일 남았어요` : `${-info.n}일 지났어요`;
}
function openDday() {
  if (!cur) return;
  flushNote();
  ddPick = parseYmd(cur.dday) || dayStart();
  drawDday();
  $("dlgDday").showModal();
}
function setDday(value) {                                // value = "YYYY-MM-DD" 또는 null(없애기)
  if (!cur) return;
  if (value) cur.dday = value; else delete cur.dday;
  cur.updated = nowIso();
  persist();
  updateDdayBadge();
  $("dlgDday").close();
}
$("mDday").addEventListener("click", () => { $("dlgMore").close(); openDday(); });
$("eDday").addEventListener("click", openDday);
$("dlgDday").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.u) { ddPick = shiftDate(ddPick, b.dataset.u, +b.dataset.k); drawDday(); }
  else if (b.dataset.add) { ddPick = shiftDate(dayStart(), "d", +b.dataset.add); drawDday(); }
});
$("ddOk").addEventListener("click", () => setDday(ymd(ddPick)));
$("ddClear").addEventListener("click", () => setDday(null));
$("ddCancel").addEventListener("click", () => $("dlgDday").close());
/* ⏰ 알림(안드로이드 2.6~): 쪽지에 시간(remind = 밀리초)을 달면 앱이 그때 알림을 띄우고 홈 화면 병아리가 쪽지를 물고 온다.
   시간 고르기도 ▲▼(떠 있는 창에서는 휴대폰 기본 시계 창이 안 뜸). 분은 1분 단위(2.6.2) · ▲▼ 꾹 누르면 빠르게. 지난 알림은 켤 때 지움. */
let rmPick = new Date();
const dayDiff = (d) => Math.round((dayStart(new Date(d)) - dayStart()) / 86400000);
function remindShort(ms) {
  const d = new Date(ms), days = dayDiff(ms);
  const hm = `${d.getHours()}:${pad2(d.getMinutes())}`;
  return days === 0 ? hm : days === 1 ? "내일 " + hm : `${d.getMonth() + 1}.${pad2(d.getDate())} ${hm}`;
}
function remindLong(ms) {
  const d = new Date(ms), days = dayDiff(ms);
  const h = d.getHours(), ap = h < 12 ? "오전" : "오후", h12 = h % 12 || 12;
  const day = days === 0 ? "오늘" : days === 1 ? "내일" : days === 2 ? "모레" : `${d.getMonth() + 1}월 ${d.getDate()}일`;
  return `${day} ${ap} ${h12}:${pad2(d.getMinutes())}`;
}
function roundTo10(ms) {
  const t = new Date(ms);
  t.setSeconds(0, 0);
  t.setMinutes(Math.ceil(t.getMinutes() / 10) * 10);
  return t;
}
function drawRemind() {
  const d = rmPick, days = dayDiff(d);
  $("rmDay").textContent = days === 0 ? "오늘" : days === 1 ? "내일" : days === 2 ? "모레" : `${d.getMonth() + 1}.${d.getDate()}`;
  $("rmWeek").textContent = `${d.getMonth() + 1}월 ${d.getDate()}일 (${WEEK[d.getDay()]})`;
  if (document.activeElement !== $("rmH")) $("rmH").value = d.getHours();        // 쓰고 있는 칸은 덮어쓰지 않음
  if (document.activeElement !== $("rmM")) $("rmM").value = pad2(d.getMinutes());
  const past = d.getTime() <= Date.now();
  $("rmSub").textContent = past ? "지난 시간이에요 — 시간을 뒤로 옮겨 주세요" : remindLong(d.getTime()) + "에 알려 줘요";
  $("rmSub").classList.toggle("warn", past);
  $("rmOk").disabled = past;
}
function openRemind() {
  if (!cur) return;
  flushNote();
  rmPick = cur.remind > Date.now() ? new Date(cur.remind) : roundTo10(Date.now() + 60 * 60000);
  $("rmClear").hidden = !(cur.remind > Date.now());
  drawRemind();
  $("dlgRemind").showModal();
}
function setRemind(ms) {                                  // ms = 밀리초 또는 null(없애기)
  if (!cur) return;
  if (ms) cur.remind = ms; else delete cur.remind;
  cur.updated = nowIso();
  persist();
  $("dlgRemind").close();
  if (ms) {
    toast("⏰ " + remindLong(ms) + "에 물어다 줄게요");
    if (APP && APP.askNoti) APP.askNoti();               // 알림 허용이 없으면 물어봄
  } else toast("알림을 없앴어요");
}
$("mRemind").addEventListener("click", () => { $("dlgMore").close(); openRemind(); });
function rmStep(b) {                                     // ▲▼ 한 번
  const d = new Date(rmPick);
  if (b.dataset.r === "d") d.setDate(d.getDate() + +b.dataset.k);
  else if (b.dataset.r === "h") d.setHours(d.getHours() + +b.dataset.k);
  else d.setMinutes(d.getMinutes() + +b.dataset.k);
  rmPick = d;
  drawRemind();
}
/* 시 · 분 칸을 눌러 숫자를 직접 쓰기(2.6.3): 누르면 다 골라져서 바로 덮어씀 · 시 0~23 · 분 0~59 · 다 쓰면 엔터/다른 곳 */
for (const [id, max, set] of [["rmH", 23, (d, v) => d.setHours(v)], ["rmM", 59, (d, v) => d.setMinutes(v)]]) {
  const el = $(id);
  el.addEventListener("focus", () => setTimeout(() => el.select(), 0));
  el.addEventListener("input", () => {
    el.value = el.value.replace(/\D/g, "").slice(0, 2);
    if (el.value === "") return;
    const d = new Date(rmPick);
    set(d, Math.min(+el.value, max));
    rmPick = d;
    drawRemind();
    if (el.value.length === 2 && id === "rmH") $("rmM").focus();   // 시를 두 자리 쓰면 분으로
  });
  el.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); el.blur(); } });
  el.addEventListener("blur", () => setTimeout(drawRemind, 0));    // 비웠거나 60 처럼 넘치면 맞는 값으로 다시 보임(칸을 벗어난 뒤에)
}
let rmHold = null;                                        // ▲▼ 꾹 누르고 있으면 0.4초 뒤부터 빠르게 계속
const rmStop = () => { clearTimeout(rmHold); clearInterval(rmHold); rmHold = null; };
$("dlgRemind").addEventListener("pointerdown", (e) => {
  const b = e.target.closest("button[data-r]");
  if (!b) return;
  e.preventDefault();
  rmStop();
  rmStep(b);
  b.dataset.held = "1";                                  // 이어지는 click 은 건너뜀
  rmHold = setTimeout(() => { rmHold = setInterval(() => rmStep(b), 70); }, 400);
});
for (const ev of ["pointerup", "pointercancel", "pointerleave"]) $("dlgRemind").addEventListener(ev, rmStop);
$("dlgRemind").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = new Date(rmPick), now = new Date();
  if (b.dataset.r) {                                     // 글쇠판으로 누른 때만(손가락은 pointerdown 이 이미 함)
    if (b.dataset.held) delete b.dataset.held; else rmStep(b);
    return;
  }
  if (b.dataset.q === "night") { d.setTime(now); d.setHours(21, 0, 0, 0); if (d <= now) d.setDate(d.getDate() + 1); }
  else if (b.dataset.q === "morning") { d.setTime(now); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); }
  else if (b.dataset.q) d.setTime(now.getTime() + +b.dataset.q * 60000);
  else return;
  if (b.dataset.q && !isNaN(+b.dataset.q)) d.setSeconds(0, 0);
  rmPick = d;
  drawRemind();
});
$("rmOk").addEventListener("click", () => { if (rmPick.getTime() > Date.now()) setRemind(rmPick.getTime()); });
$("rmClear").addEventListener("click", () => setRemind(null));
$("rmCancel").addEventListener("click", () => $("dlgRemind").close());
function dropOldReminds() {                               // 1분 넘게 지난 알림은 지움(알림은 이미 떴음)
  let changed = false;
  for (const n of db.notes) if (n.remind && n.remind < Date.now() - 60000) { delete n.remind; changed = true; }
  if (changed) persist();
}
dropOldReminds();
document.addEventListener("visibilitychange", () => { if (!document.hidden && ed.hidden) renderList(); });   // 밤새 지나간 날 반영
$("mSaves").addEventListener("click", () => { $("dlgMore").close(); renderSaves(); $("dlgSaves").showModal(); });
$("mDown").addEventListener("click", () => { $("dlgMore").close(); if (cur) downloadNote(cur); });
$("mOpen").addEventListener("click", () => { $("dlgMore").close(); $("fileTxt").click(); });
$("mBig").addEventListener("click", () => { $("dlgMore").close(); const id = cur ? cur.id : ""; floatClose(); APP.openApp(id); });
$("eClose").addEventListener("click", () => { floatClose(); APP.closeFloat(); });
$("btnFloatClose").addEventListener("click", () => { floatClose(); APP.closeFloat(); });
$("mDel").addEventListener("click", () => {
  if (!cur) return;
  if (cur.text.trim() && !confirm("이 쪽지를 지울까요?\n(저장 목록의 기록은 남아요)")) return;
  $("dlgMore").close();
  db.notes = db.notes.filter((n) => n !== cur);
  cur.text = "";
  persist();
  closeEditor(false);
});
$("mCancel").addEventListener("click", () => $("dlgMore").close());

$("fab").addEventListener("click", () => {
  const n = newNote("");
  openEditor(n, $("fab").getBoundingClientRect(), true);  // 누르자마자 열고 키보드도 바로
});

/* ------------------------------------------------------------ 설정 · 백업 · 설명서 */
function applySettings() {
  const st = db.settings, root = document.documentElement.style;
  root.setProperty("--font", FONTS[st.font] || FONTS.gothic);
  root.setProperty("--fs", st.size + "px");
  bird.setScale(+st.bird);
  drawLogo();
  bird.el.style.display = st.show && !FLOAT ? "" : "none";       // 떠 있는 메모장 안엔 안 둠(홈 화면 병아리가 창 위에 앉음 · 투명 창 잔상 막기)
}
/* 설정 화면: 묶음 카드 · 스위치 · 캐릭터 ◀▶ · 크기 슬라이더 · 날아다니는 정도 */
const CHAR_KEYS = Object.keys(S.charNames || { chick: "병아리" });
const birdSizeWord = (v) => (v < 1.7 ? "작게" : v < 2.3 ? "보통" : v < 2.7 ? "크게" : "아주 크게");
/** 위치 고정은 앱 쪽 저장소가 기준(병아리를 꾹 눌러 뜨는 빠른 메뉴와 같은 값). 브라우저면 쪽지 설정 */
const stillOn = () => { try { if (APP && APP.stillOn) return !!APP.stillOn(); } catch (e) { /* 옛 다리 */ } return !!db.settings.still; };
function drawCharPic() {
  const key = CHAR_KEYS.includes(db.settings.char) ? db.settings.char : CHAR_KEYS[0];
  const fr = (S.chars && S.chars[key]) || S.frames;
  const c = $("charPic").getContext("2d");
  c.clearRect(0, 0, 30, 30);
  c.drawImage(pixCanvas(fr.stand[0], S.pal), 0, 0);
  $("charName").textContent = (S.charNames && S.charNames[key]) || "";
}
function fillSettings() {
  const st = db.settings;
  $("setFont").value = st.font;
  $("setSize").value = String(st.size);
  $("setBird").value = String(st.bird);
  $("birdSizeTxt").textContent = birdSizeWord(+st.bird);
  drawCharPic();
  $("setShow").checked = !!st.show;
  $("setEvery").checked = st.everywhere !== false;
  $("setStill").checked = stillOn();
  const fly = st.fly === undefined ? 1 : +st.fly;
  $("setFly").querySelectorAll("button").forEach((b) => b.classList.toggle("on", +b.dataset.v === fly));
  refreshHome();
}
$("btnSettings").addEventListener("click", () => { fillSettings(); $("dlgSettings").showModal(); });
function openSettings() { closeDialogs(); fillSettings(); $("dlgSettings").showModal(); }
for (const [id, key, conv] of [["setFont", "font", String], ["setSize", "size", Number]]) {
  $(id).addEventListener("change", (e) => { db.settings[key] = conv(e.target.value); persist(); applySettings(); });
}
$("setBird").addEventListener("input", (e) => {          // 끄는 동안 바로 보이게, 놓을 때 저장
  db.settings.bird = +e.target.value;
  $("birdSizeTxt").textContent = birdSizeWord(db.settings.bird);
  applySettings();
});
$("setBird").addEventListener("change", () => persist());
for (const [id, dir] of [["charPrev", -1], ["charNext", 1]]) {
  $(id).addEventListener("click", () => {
    const i = Math.max(0, CHAR_KEYS.indexOf(db.settings.char));
    db.settings.char = CHAR_KEYS[(i + dir + CHAR_KEYS.length) % CHAR_KEYS.length];
    persist();
    applySettings();
    drawCharPic();
  });
}
$("setFly").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  db.settings.fly = +b.dataset.v;
  persist();
  $("setFly").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
});
$("setHome").addEventListener("change", (e) => {
  if (!APP) return;
  if (e.target.checked && !APP.homeBirdOn()) alert(HOME_HELP);
  APP.setHomeBird(e.target.checked);
  $("homeTxt").textContent = e.target.checked ? "켜짐" : "꺼짐";
});
$("setShow").addEventListener("change", (e) => { db.settings.show = e.target.checked; persist(); applySettings(); });
/** 「다른 앱 위에서도 보이기」를 끄면 홈 화면인지 알아야 해서 「사용 정보 접근」 허용이 필요(없으면 끈 효과가 없음) */
function usageMissing() {
  try { return !!(APP && APP.canUsage && !APP.canUsage()); } catch (e) { return false; }
}
function refreshEvery() {
  const off = db.settings.everywhere === false, need = off && usageMissing();
  $("everyTxt").textContent = !off ? "끄면 홈 화면에서만 다녀요"
    : need ? "⚠ 여기를 눌러 「사용 정보 접근」을 켜 주세요" : "지금은 홈 화면에서만 다녀요";
  $("everyTxt").classList.toggle("need", need);
}
function askUsage() {
  toast("목록에서 「삐약메모」를 찾아 켜 주세요");
  try { APP.askUsage(); } catch (e) { /* 옛 다리 */ }
}
$("setEvery").addEventListener("change", (e) => {
  db.settings.everywhere = e.target.checked;
  persist();
  refreshEvery();
  if (!e.target.checked && usageMissing()) askUsage();
});
$("everyTxt").addEventListener("click", (e) => {          // 허용이 없을 때만: 글귀를 누르면 허용 화면(스위치는 그대로)
  if (!$("everyTxt").classList.contains("need")) return;
  e.preventDefault();
  askUsage();
});
$("setStill").addEventListener("change", (e) => {
  db.settings.still = e.target.checked;
  try { if (APP && APP.setStill) APP.setStill(e.target.checked); } catch (err) { /* 옛 다리 */ }
  persist();
});
$("btnCloseSettings").addEventListener("click", () => $("dlgSettings").close());

$("btnExport").addEventListener("click", () => {
  flushNote();
  const d = new Date();
  const data = { app: "삐약메모", version: 1, exported: nowIso(), notes: db.notes, saves: db.saves };
  download(`삐약메모_백업_${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.json`,
           JSON.stringify(data, null, 1), "application/json");
});
$("btnImport").addEventListener("click", () => $("fileBackup").click());
$("fileBackup").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  let data;
  try { data = JSON.parse(await readTextFile(f)); } catch (err) { alert("백업 파일을 읽지 못했어요."); return; }
  if (!data || !Array.isArray(data.notes)) { alert("삐약메모 백업 파일이 아니에요."); return; }
  let added = 0, updated = 0;
  for (const n of data.notes) {
    const have = findNote(n.id);
    if (!have) { db.notes.push(n); added++; }
    else if ((n.updated || "") > (have.updated || "")) { Object.assign(have, n); updated++; }
  }
  const ids = new Set(db.saves.map((r) => r.id));
  for (const r of data.saves || []) if (!ids.has(r.id)) db.saves.push(r);
  db.saves.sort((a, b) => b.time.localeCompare(a.time));
  db.saves.length = Math.min(db.saves.length, MAX_SAVES);
  persist();
  renderList();
  alert(`가져왔어요.\n새 쪽지 ${added}개 · 바뀐 쪽지 ${updated}개`);
});

const GUIDE_WEB = `■ 홈 화면에 추가 (앱처럼 쓰기)
· 안드로이드(크롬): 오른쪽 위 ⋮ → 「홈 화면에 추가」 또는 「앱 설치」
· 아이폰(사파리): 아래 공유 단추 → 「홈 화면에 추가」
· 한 번 추가하면 인터넷이 없어도 열려요.
`;
const GUIDE_APP = `■ 홈 화면 위젯 붙이기
· 홈 화면 빈 곳을 꾹 누르기 → 「위젯」 → 「삐약메모」를 끌어다 놓기
· 붙일 쪽지를 고르면 홈 화면에 쪽지가 붙어요.
· 위젯을 누르면 그 쪽지가 바로 열려요. 고치면 위젯도 바로 바뀌어요.
· 위젯 오른쪽 위 + 를 누르면 바로 새 쪽지.
· 위젯을 꾹 누르면 크기를 바꿀 수 있어요. 다른 쪽지로 바꾸려면 꾹 눌러 「설정」(안드로이드 12 이상) 또는 지우고 다시 붙이기.
· 위젯을 여러 개 붙이면 각각 다른 쪽지를 보여 줘요.

■ 홈 화면 병아리 · 떠 있는 메모장
· 설정 → 「홈 화면 병아리」를 켜면 병아리가 화면을 걷고 날아다녀요.
· 「다른 앱 위에서도 보이기」를 켜 두면 카톡 같은 다른 앱을 쓸 때도 보여요. 끄면 홈 화면에서만(휴대폰 설정의 「사용 정보 접근」에서 삐약메모를 허용해야 해요).
· 한 번 톡: 쪽지 목록이 작은 창으로 떠요(병아리가 그 위에 앉아요). 쪽지를 고르면 열려요. 한 번 더 톡: 닫기
· 두 번 톡톡: 새 쪽지로 떠요 · 끌기: 병아리 옮기기
· 움직이지 않고 꾹 누르기: 빠른 메뉴가 떠요 — 위치 고정 · 잠시 숨기기(5분 · 30분 · 3시간 · 자정까지, 시간이 지나면 저절로 돌아와요) · 재우기(톡 하면 깨요) · 병아리 끄기 · 설정 전체 보기.
· 「위치 고정」을 켜면 병아리가 아무 몸짓 없이 가만히 서 있어요. 끌어서 화면 어디든 원하는 곳에 옮겨 두면, 앱을 껐다 켜도 그 자리에 있어요.
· 메모장을 열면 병아리가 메모장 위에 올라가 가만히 있고, 닫으면 원래 있던 자리로 돌아가요.
· 설정의 「날아다니는 정도」(적게 · 보통 · 많게)로 얼마나 자주 날지 고를 수 있어요. 바닥까지 내려가지 않고, 날다가 내려앉은 높이에서 걷고 놀아요.
· 메모장 창 윗부분을 끌면 옮겨지고, 오른쪽 아래 모서리를 끌면 크기가 바뀌어요.
· 창 밖을 누르면 뒤의 앱을 그대로 쓸 수 있어요. ✕ 나 뒤로 가기로 닫기.
· ⋯ → 「앱에서 크게 보기」로 크게 열 수 있어요.

■ 병아리 부르기
· 알림 줄을 내려 삐약메모 알림의 「부르기」 → 병아리가 화면 가운데로 와서 잠깐 기다려요.
· 「메모장」 → 병아리 없이 바로 메모장 창.
· 빠른 설정(알림 줄을 두 번 내림) 연필 단추 → 「삐약메모」 타일을 넣어 두면 어디서나 한 번에 메모장.
· 알림 줄의 「숨기기」, 병아리 꾹 누르기 → 「병아리 끄기」, 설정에서 병아리를 끌 수 있어요. 잠시 숨긴 병아리는 「부르기」로 바로 불러올 수 있어요.

■ 다른 앱에서 보내기
· 카톡 · 인터넷 · 메모 앱에서 글이나 링크를 꾹 → 「공유」 → 「삐약메모」를 고르면 새 쪽지가 돼요.
· 홈 화면 병아리가 켜져 있으면 작은 메모장 창으로, 아니면 앱으로 열려요.

■ ⏰ 알림
· 쪽지를 열고 ⋯ → 「⏰ 알림 맞추기」 → 시간을 고르고 「확인」. 분은 1분 단위로 고를 수 있고, ▲▼를 꾹 누르고 있으면 빠르게 넘어가요. 시 · 분 숫자를 누르면 직접 쓸 수도 있어요.
· 그 시간이 되면 알림이 오고, 홈 화면 병아리가 쪽지를 물고 화면 가운데로 날아와서 그 쪽지를 펼쳐 줘요.
· 목록의 쪽지 오른쪽에 ⏰ 시간이 보여요. 없애려면 다시 ⋯ → 알림 → 「없애기」.

■ 업데이트
· 새 버전이 나오면 앱을 열 때 위쪽에 「새 버전이 나왔어요」가 떠요. [업데이트] → 설치 화면에서 「업데이트」를 누르면 끝. 쪽지는 그대로예요.
· 처음 한 번은 「이 출처 허용」 화면이 나와요. 켠 뒤 돌아와 [업데이트]를 다시 누르세요.
· 설정 → 「업데이트 확인」으로 바로 확인할 수도 있어요.
`;
const GUIDE = (APP ? GUIDE_APP : GUIDE_WEB) + `
■ 쪽지 쓰기
· 오른쪽 아래 + 를 누르면 바로 새 쪽지가 열려요.
· 맨 위 「제목」 칸이 쪽지의 첫 줄이에요. 목록에는 제목만 한 줄씩 나와요(왼쪽 색 막대 = 쪽지 색).
· 제목에서 엔터를 누르면 본문으로 넘어가고, 본문 맨 앞에서 지우면 제목으로 돌아가요.
· 쓰기만 하면 저절로 저장돼요.
· 다 쓰면 「‹ 목록」 이나 휴대폰 뒤로 가기.
· 아무것도 안 쓴 쪽지는 저절로 없어져요.

■ 체크리스트
· 쪽지 위쪽의 「☑」 단추를 누르면 그 줄 앞에 ☐ 가 붙어요(여러 줄을 골라 누르면 한꺼번에). 한 번 더 누르면 떼요.
· ☐ 줄에서 엔터를 누르면 다음 줄에도 ☐ 가 생겨요.
· 빈 ☐ 줄에서 엔터를 한 번 더 누르면 ☐ 가 사라져요. 그 아래로는 줄바꿈을 해도 ☐ 가 안 생기니 긴 글을 쓸 수 있어요.
· 다시 체크박스를 쓰고 싶으면 위쪽 「☑」 단추를 누르세요.
· ☐ 를 톡 누르면 ☑ (한 번 더 누르면 ☐). 글자를 지우다 ☐ 만 남으면 한 번 더 지울 때 ☐ 도 같이 지워져요.

■ 디데이
· 쪽지 위의 ⋯ → 「디데이 달기」. ▲▼ 로 날짜를 고르고 「확인」.
· 쪽지 목록·위젯·쪽지 위쪽에 「D-5」 표가 붙어요. 8일 이상 남으면 노랑, 7일 이내 주황, 당일 금색(D-day), 지난 뒤 회색(D+3).
· 오늘 이후 디데이가 있는 쪽지는 목록 맨 위에 가까운 날부터 모여요.
· 지난 디데이는 그대로 남아요. 쪽지 위쪽 표를 누르면 날짜를 바꾸거나 「없애기」 할 수 있어요.

■ 저장 단추와 저장 목록
· 쪽지 위의 분홍 디스켓 = 저장. 누를 때마다 「저장 목록」에 그때 글이 기록돼요.
· 첫 화면 「저장 목록」 이나 쪽지의 ⋯ → 「저장 목록 보기」
· 기록을 누르면 「새 쪽지로 열기」 나 「원래 쪽지를 이 내용으로 되돌리기」.
· 쪽지를 지워도 저장 목록의 기록은 남아요.
· 목록에서 쪽지 줄을 꾹 누르면 「삭제하시겠습니까?」가 떠요.

■ ⋯ 메뉴
· 쪽지 색: 크림 · 분홍 · 하늘 · 민트 · 연보라 (쪽지마다 따로)
· .txt 로 내려받기 · .txt 파일 불러오기 · 쪽지 지우기

■ 병아리
· 한 번 톡: 휘파람 ♪ (졸 때는 깨우기)
· 쉬다가 모이를 쪼거나, 날갯짓을 하거나, 꾸벅꾸벅 졸기도 해요(머리 위에 Z).
· 두 번 톡톡: 새 쪽지를 물어 와요
· 꾹 눌러 끌기: 옮기기
· 빈 곳을 두 번 톡톡: 병아리가 그리로 와요
· 설정에서 크기를 바꾸거나 숨길 수 있어요.

■ 꼭 알아 두세요
· 쪽지는 이 휴대폰(이 브라우저) 안에만 저장돼요.
· 앱을 지우거나 브라우저의 「사이트 데이터 삭제」를 하면 쪽지도 지워져요.
· 그래서 가끔 설정 → 「백업 내보내기」를 해 두세요. 휴대폰을 바꾸면 「백업 가져오기」.`;
function renderGuide() {
  const box = $("guideText");
  box.textContent = "";
  const h = document.createElement("h2");
  h.textContent = "삐약메모 사용 설명서";
  box.append(h);
  for (const line of GUIDE.split("\n")) {
    const el = document.createElement(line.startsWith("■") ? "b" : "span");
    el.textContent = line + "\n";
    box.append(el);
  }
}
$("btnGuide").addEventListener("click", () => { renderGuide(); $("dlgGuide").showModal(); });
$("btnCloseGuide").addEventListener("click", () => $("dlgGuide").close());

/* ------------------------------------------------------------ 병아리 */
const ease = (t) => t * t * (3 - 2 * t);
const VW = () => window.innerWidth;
const VH = () => (window.visualViewport ? window.visualViewport.height : window.innerHeight);

const bird = {
  el: $("bird"), ctx: null, scale: 2, w: 60, h: 60, x: 20, y: 0,
  state: "walk", timer: 60, fi: 0, facing: 1, flight: null, perch: null, hoverY: 0, afterWhistle: null,
  cache: {}, cur: { name: "stand", i: 0 }, press: null, lastTap: 0, tapTimer: null,

  setScale(s) {
    this.scale = s;
    this.w = this.h = S.gw * s;
    this.el.width = this.el.height = S.gw;
    this.el.style.width = this.el.style.height = this.w + "px";
    this.ctx = this.el.getContext("2d");
    this.y = Math.min(this.y, this.ground());
    this.show(this.cur.name, this.cur.i);
    this.place();
  },
  ground() { return VH() - this.h; },
  show(name, i = 0) {
    const list = FR()[name];
    const idx = i % list.length;
    const key = db.settings.char + name + idx + (this.facing < 0 ? "f" : "");
    if (!this.cache[key]) this.cache[key] = pixCanvas(list[idx], S.pal, 1, this.facing < 0);
    this.ctx.clearRect(0, 0, S.gw, S.gw);
    this.ctx.drawImage(this.cache[key], 0, 0);
    this.cur = { name, i: idx };
  },
  place() { this.el.style.transform = `translate(${Math.round(this.x)}px, ${Math.round(this.y)}px)`; },

  /** 손가락이 병아리(투명하지 않은 칸 근처)에 닿았나 — 작은 병아리도 잘 잡히게 둘레 3칸까지. */
  hit(px, py) {
    if (!db.settings.show || FLOAT) return false;
    const lx = Math.floor((px - this.x) / this.scale), ly = Math.floor((py - this.y) / this.scale);
    const rows = FR()[this.cur.name][this.cur.i];
    for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) {
      const x = lx + dx, y = ly + dy;
      if (x < 0 || y < 0 || x >= S.gw || y >= S.gw) continue;
      const ch = rows[y][this.facing < 0 ? S.gw - 1 - x : x];
      if (ch && ch !== ".") return true;
    }
    return false;
  },

  flyTo(x, y, then, opt = {}) {
    const dist = Math.hypot(x - this.x, y - this.y);
    const n = opt.fast ? Math.min(30, Math.max(8, dist / 22)) : Math.min(90, Math.max(16, dist / 9));
    this.facing = x >= this.x ? 1 : -1;
    this.perch = null;
    this.flight = { x0: this.x, y0: this.y, x1: x, y1: y, n: Math.round(n), i: 0, then, lift: Math.min(120, dist * 0.3) };
    this.state = opt.carry ? "carry" : "fly";
  },
  flyStep() {
    const f = this.flight;
    f.i++;
    const t = ease(f.i / f.n);
    this.x = f.x0 + (f.x1 - f.x0) * t;
    this.y = f.y0 + (f.y1 - f.y0) * t - Math.sin(Math.PI * t) * f.lift;
    this.show(this.state, Math.floor(f.i / 3));
    if (f.i >= f.n) { this.flight = null; f.then(); }
  },
  perchSpot(el, fx) {
    const r = el.getBoundingClientRect();
    return [r.left + r.width * fx - this.w / 2, r.top - 28 * this.scale];
  },
  perchOn(el) {
    if (!el || ["carry", "drag"].includes(this.state)) return;
    const fx = 0.2 + Math.random() * 0.6;
    const [x, y] = this.perchSpot(el, fx);
    this.flyTo(x, Math.max(0, y), () => { this.perch = { el, fx }; this.state = "perch"; this.timer = 150 + Math.random() * 250; });
  },
  stillThere() {
    const { el, fx } = this.perch;
    if (!el.isConnected || el.closest("[hidden]")) return false;
    const r = el.getBoundingClientRect();
    if (r.top - 28 * this.scale < this.topLimit(el) || r.top > VH() - 20) return false;
    [this.x, this.y] = this.perchSpot(el, fx);
    this.y = Math.max(0, this.y);
    return true;
  },
  /** 앉을 수 있는 가장 위(목록에서는 머리 줄 아래 · 쪽지 화면은 맨 위). */
  topLimit(el) {
    if (el && el.closest && el.closest("#editor")) return 0;
    return document.querySelector(".top").getBoundingClientRect().bottom;
  },
  landGround() { this.perch = null; this.y = this.ground(); this.state = "stand"; this.timer = 30 + Math.random() * 50; },
  takeOff() {
    const roll = Math.random();
    if (!ed.hidden) {                                   // 쪽지가 열려 있으면 종이 위에 앉거나 바닥으로
      if (roll < 0.5) return this.perchOn($("paper"));
    } else {
      const cards = [...document.querySelectorAll(".nrow")].filter((c) => {
        const r = c.getBoundingClientRect();
        return r.top - 28 * this.scale > this.topLimit(c) + 6 && r.top < VH() - 120;
      });
      if (roll < 0.4 && cards.length) return this.perchOn(cards[Math.floor(Math.random() * cards.length)]);
      if (roll < 0.65) {
        return this.flyTo(Math.random() * (VW() - this.w), 60 + Math.random() * Math.max(10, VH() - 260), () => this.takeOff());
      }
    }
    this.flyTo(Math.min(Math.max(this.x + (Math.random() - 0.5) * 300, 0), VW() - this.w), this.ground(), () => this.landGround());
  },
  whistle() {
    if (["fly", "carry", "drop", "drag"].includes(this.state)) return;
    this.afterWhistle = this.state === "hover" ? "hover" : null;
    this.state = "whistle";
    this.timer = 70;
  },
  music() {
    const img = document.createElement("img");
    const col = MUSIC_COLORS[Math.floor(Math.random() * MUSIC_COLORS.length)];
    img.src = pixURL(S.music, Object.assign({}, S.pal, { Q: col }), 4);
    const s = Math.max(2, this.scale);
    img.style.width = 6 * s + "px";
    img.style.left = this.x + (this.facing > 0 ? 19 : 5) * this.scale + "px";
    img.style.top = this.y + 6 * this.scale + "px";
    img.style.setProperty("--dx", this.facing * 26 + "px");
    $("fx").append(img);
    setTimeout(() => img.remove(), 1200);
  },
  /** 잠잘 때 머리 위로 떠오르는 Z */
  zzz() {
    if (!S.zzz) return;
    const img = document.createElement("img");
    img.className = "zzz";
    img.src = pixURL(S.zzz, Object.assign({}, S.pal, { Q: S.zzzColor }), 4);
    const s = Math.max(2, this.scale - 1);
    img.style.width = 7 * s + "px";
    img.style.left = this.x + (this.facing > 0 ? 14 : 6) * this.scale + "px";
    img.style.top = this.y + 2 * this.scale + "px";
    img.style.setProperty("--dx", this.facing * 14 + "px");
    $("fx").append(img);
    setTimeout(() => img.remove(), 1700);
  },
  doze() { this.state = "doze"; this.timer = 250 + Math.random() * 250; },
  wake() { this.state = "flap"; this.timer = 32; },                 // 졸다 깨면 기지개(날갯짓)
  /** 쉬는 몸짓: 졸기(Z) · 날갯짓 · 모이 쪼기 */
  motion() {
    if (this.perch && !this.stillThere()) { this.takeOff(); return; }
    if (this.state === "doze") {
      this.show(this.perch ? "doze_p" : "doze", Math.floor(this.fi / 20));
      if (this.fi % 40 === 0) this.zzz();
      if (this.timer <= 0) this.wake();
    } else if (this.state === "flap") {
      this.show("flap", Math.floor(this.fi / 4));
      if (this.timer <= 0) { this.state = this.perch ? "perch" : "stand"; this.timer = 40 + Math.random() * 80; }
    } else {
      this.show("peck", Math.floor(this.fi / 6));
      if (this.timer <= 0) { this.state = "stand"; this.timer = 30 + Math.random() * 50; }
    }
    if (!this.perch) this.y = this.ground();
    this.place();
  },
  summon(cx, cy) {
    if (["carry", "drop", "drag"].includes(this.state)) return;
    const tx = Math.min(Math.max(cx - this.w / 2, 0), VW() - this.w);
    const ty = Math.min(Math.max(cy - this.h * 0.55, 0), VH() - this.h);
    this.flight = null;
    this.flyTo(tx, ty, () => { this.perch = null; this.hoverY = this.y; this.state = "hover"; this.timer = 200; }, { fast: true });
  },
  /** 두 번 톡톡: 쪽지를 물고 화면 가운데로 날아와 펼친다. */
  carryNew() {
    if (["carry", "drop"].includes(this.state)) return;
    const n = newNote("");
    const tx = VW() / 2 - this.w / 2, ty = VH() * 0.32;
    this.flyTo(tx, ty, () => {
      this.state = "drop";
      this.show("drop");
      const s = this.scale;
      openEditor(n, { left: this.x + 10 * s, top: this.y + 16 * s, width: 11 * s, height: 9 * s }, false);
      setTimeout(() => { this.state = "stand"; this.perchOn($("paper")); }, 450);
    }, { carry: true });
  },

  step() {
    this.fi++;
    if (this.state === "drag") return;
    if (this.flight) { this.flyStep(); this.place(); return; }
    this.timer--;
    if (this.state === "drop") return;
    if (this.state === "hover") {
      this.show("fly", Math.floor(this.fi / 5));
      this.y = this.hoverY + Math.sin(this.fi / 5) * this.scale * 1.5;
      this.place();
      if (this.timer <= 0) this.takeOff();
      return;
    }
    if (this.state === "whistle") {
      this.show(this.perch ? "whistle_p" : "whistle", Math.floor(this.fi / 6));
      if (this.timer % 14 === 0) this.music();
      if (this.perch && !this.stillThere()) { this.takeOff(); return; }
      if (this.timer <= 0) {
        if (this.afterWhistle === "hover") { this.state = "hover"; this.timer = 120; this.afterWhistle = null; }
        else { this.state = this.perch ? "perch" : "stand"; this.timer = 60 + Math.random() * 100; }
      }
      this.place();
      return;
    }
    if (["doze", "flap", "peck"].includes(this.state)) { this.motion(); return; }
    if (this.perch) {
      if (!this.stillThere()) { this.takeOff(); return; }
      this.show("perch", this.fi % 70 < 4 ? 1 : 0);
      this.place();
      if (this.timer <= 0) {
        const r = Math.random();
        if (r < 0.25) this.whistle();
        else if (r < 0.35) this.doze();
        else this.takeOff();
      }
      return;
    }
    if (this.state === "walk") {
      this.x += this.facing * Math.max(1, this.scale * 0.6);
      if (this.x < 0 || this.x > VW() - this.w) { this.facing *= -1; this.x = Math.min(Math.max(this.x, 0), VW() - this.w); }
      this.show("walk", Math.floor(this.fi / 4));
    } else {
      this.show("stand", this.fi % 80 < 4 ? 1 : 0);
    }
    this.y = this.ground();
    this.place();
    if (this.timer <= 0) {
      const r = Math.random();
      if (r < 0.3) { this.state = "walk"; this.timer = 50 + Math.random() * 110; this.facing = Math.random() < 0.5 ? 1 : -1; }
      else if (r < 0.42) { this.state = "stand"; this.timer = 40 + Math.random() * 60; }
      else if (r < 0.54) { this.state = "peck"; this.timer = 36 + Math.random() * 36; }
      else if (r < 0.6) { this.state = "flap"; this.timer = 32; }
      else if (r < 0.65) this.doze();
      else if (r < 0.76) this.whistle();
      else this.takeOff();
    }
  },
};

/* 병아리 만지기: 톡 = 휘파람 · 톡톡 = 새 쪽지 · 끌기 = 옮기기 */
let eatClick = false;
document.addEventListener("touchstart", (e) => {
  const t = e.touches[0];
  if (t && !e.target.closest("button, dialog, select, input") && bird.hit(t.clientX, t.clientY)) e.preventDefault();           // 병아리를 만질 땐 화면이 안 밀리게
}, { passive: false, capture: true });
document.addEventListener("pointerdown", (e) => {
  if (e.target.closest("button, dialog, select, input") || !bird.hit(e.clientX, e.clientY)) return;   // 단추가 먼저
  e.preventDefault();
  e.stopPropagation();
  eatClick = true;
  setTimeout(() => { eatClick = false; }, 500);          // 손가락 톡은 click 이 안 올 수 있으니 잠깐만 막는다
  bird.press = { x: e.clientX, y: e.clientY, bx: bird.x, by: bird.y, moved: false };
}, { capture: true });
window.addEventListener("pointermove", (e) => {
  const p = bird.press;
  if (!p) return;
  if (!p.moved && Math.hypot(e.clientX - p.x, e.clientY - p.y) < 8) return;
  if (["carry", "drop"].includes(bird.state)) return;
  p.moved = true;
  bird.flight = null; bird.perch = null; bird.state = "drag";
  bird.x = p.bx + e.clientX - p.x;
  bird.y = p.by + e.clientY - p.y;
  bird.show("drag");
  bird.place();
});
window.addEventListener("pointerup", () => {
  const p = bird.press;
  if (!p) return;
  bird.press = null;
  if (p.moved) {
    if (bird.state === "drag") bird.flyTo(bird.x, bird.ground(), () => bird.landGround());
    return;
  }
  const t = performance.now();
  if (t - bird.lastTap < 330) {
    clearTimeout(bird.tapTimer);
    bird.lastTap = 0;
    bird.carryNew();
  } else {
    bird.lastTap = t;
    bird.tapTimer = setTimeout(() => (bird.state === "doze" ? bird.wake() : bird.whistle()), 330);   // 졸 때 톡 = 깨기
  }
});
document.addEventListener("click", (e) => {
  if (eatClick) { e.preventDefault(); e.stopPropagation(); eatClick = false; }
}, true);

/* 빈 곳 두 번 톡톡 → 병아리가 그리로 */
let bgTap = null;
document.addEventListener("pointerup", (e) => {
  if (!ed.hidden || e.target.closest(".nrow, button, dialog, header, #editor")) { bgTap = null; return; }
  const t = performance.now();
  if (bgTap && t - bgTap.t < 330 && Math.hypot(e.clientX - bgTap.x, e.clientY - bgTap.y) < 40) {
    bgTap = null;
    if (db.settings.show && !FLOAT) bird.summon(e.clientX, e.clientY);
  } else {
    bgTap = { t, x: e.clientX, y: e.clientY };
  }
});

/* ------------------------------------------------------------ 시작 */
const ICONS = { save: pixURL(SAVE_ICON, ICON_PAL), saved: pixURL(SAVED_ICON, ICON_PAL) };
if (CHAR_KEYS.length < 2) $("rowChar").style.display = "none";          // 경찰 뺀 판: 고를 캐릭터가 하나뿐
$("icoSave").src = ICONS.save;
function drawLogo() {
  const c = $("logo").getContext("2d");
  c.clearRect(0, 0, 30, 30);
  c.drawImage(pixCanvas(FR().perch[0], S.pal), 0, 0);
}
drawLogo();
{                                                         // 앱 이름 옆 버전: 앱이면 설치된 앱의 버전, 브라우저면 sprites.js 에 담긴 값
  let v = "";
  try { v = (APP && APP.appVersion && APP.appVersion()) || ""; } catch (e) { /* 옛 다리 */ }
  v = v || S.version || "";
  $("ver").textContent = v ? "v" + v : "";
  $("setVer").textContent = v ? "버전 " + v : "";        // 설정 맨 아래
}
applySettings();
bird.x = Math.random() * Math.max(1, VW() - bird.w);
bird.y = bird.ground();
bird.show("stand");
bird.place();
renderList();
setInterval(() => { if (!document.hidden && db.settings.show && !FLOAT) bird.step(); }, 40);
window.addEventListener("resize", () => { drawEditor(); renderList(); if (!bird.flight && !bird.perch) { bird.y = bird.ground(); bird.place(); } });
if (window.visualViewport) visualViewport.addEventListener("resize", () => { if (!bird.flight && !bird.perch && bird.state !== "hover") { bird.y = bird.ground(); bird.place(); } });
if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register("sw.js").catch(() => {});

/* 앱(위젯)에서 부르는 것 */
function openById(id) {
  const n = findNote(id);
  if (!n) { toast("이 쪽지는 지워졌어요"); return; }
  closeDialogs();
  openEditor(n, null, false);
}
function newFromWidget(widgetId) {
  closeDialogs();
  const n = newNote("");
  openEditor(n, null, true);
  if (APP && widgetId) APP.bindWidget(widgetId, n.id);
}
function toast(msg) {
  const t = document.createElement("div");
  t.className = "toast";
  t.textContent = msg;
  document.body.append(t);
  setTimeout(() => t.remove(), 1800);
}
const HOME_HELP = "병아리가 휴대폰 화면에서 놀게 할게요.\n\n허용 화면이 이어서 나와요.\n① 「다른 앱 위에 표시」 → 삐약메모 켜기\n② 「사용 정보 접근」 → 삐약메모 켜기 (「다른 앱 위에서도 보이기」를 꺼서 홈 화면에서만 보이게 할 때 필요. 건너뛰어도 돼요)\n켠 다음 뒤로 가기를 누르면 돼요.";
function refreshHome() {
  if (!APP || !$("setHome")) return;
  const on = APP.homeBirdOn();
  $("setHome").checked = on;
  $("homeTxt").textContent = on ? "켜짐" : "꺼짐";
  $("setStill").checked = stillOn();                    // 빠른 메뉴에서 바꿨을 수도 있어서 같이 맞춤
  refreshEvery();                                       // 사용 정보 접근 허용 화면에서 돌아왔을 수도 있어서
}
if (APP) {
  document.body.classList.add("app");
  if (!db.settings.appInit && !FLOAT) {                   // 앱으로 처음 켰을 때: 앱 안 병아리는 끄고, 홈 화면 병아리를 권함
    db.settings.appInit = true;
    db.settings.show = false;
    applySettings();
    setTimeout(() => {
      if (!APP.homeBirdOn() && confirm("병아리가 휴대폰 화면에서 돌아다니게 할까요?\n(누르면 메모장이 작은 창으로 떠요)")) {
        alert(HOME_HELP);
        APP.setHomeBird(true);
      }
    }, 900);
  }
  persist();                                             // 앱을 켤 때 위젯에 최신 쪽지 넘기기
}

/* 다른 앱에서 「공유 → 삐약메모」(안드로이드 2.6~): 받은 글로 새 쪽지 */
function newFromShare() {
  let t = "";
  try { t = (APP && APP.takeShare && APP.takeShare()) || ""; } catch (e) { /* 옛 다리 */ }
  if (!t.trim()) return;
  closeDialogs();
  const n = newNote(t);
  openEditor(n, null, false);
  toast("삐약이가 물어 왔어요 🐥");
}
/* 떠 있는 메모장: 쪽지 목록으로 열린다(톡톡이면 새 쪽지) */
function floatNew() {
  closeDialogs();
  const n = newNote("");
  openEditor(n, null, true);
}
/** 창을 닫기 전에: 쓰던 것 저장 · 빈 쪽지는 지우기 */
function floatClose() {
  clearTimeout(persistTimer);
  persistTimer = null;
  if (cur) {
    if (editorChanged()) { cur.text = joinText(); cur.updated = nowIso(); }
    if (!cur.text.trim()) db.notes = db.notes.filter((n) => n !== cur);
  }
  persist();
}
if (FLOAT) {
  document.body.classList.add("float");
  drawListSheet();                                      // 처음 그릴 땐 아직 float 표시가 없어 바탕이 안 그려졌음
  window.addEventListener("load", drawListSheet);       // 창이 자리 잡힌 뒤 한 번 더
  if (/[?&]share=1/.test(location.search)) newFromShare();
  else if (/[?&]new=1/.test(location.search)) floatNew();
}

/* 앱 안 「업데이트」(안드로이드 2.5~): 앱이 새 판을 찾으면 update(상태) 를 부름.
   install = 새 판이 있음 · downloading · installing · perm(「이 출처 허용」 필요) · installFail · installCancel
   · none · fail(none·fail 은 설정의 「업데이트 확인」을 눌렀을 때만 옴) */
let updAsked = false;
function update(state, info) {
  info = info || {};
  $("btnUpdCheck").disabled = false;
  const kb = info.size ? ` · ${Math.round(info.size / 1024)}KB` : "";
  const M = {
    install: [`✨ 새 버전 ${info.name || ""}이 나왔어요${kb}`, true],
    downloading: ["새 버전을 받는 중이에요…", false],
    installing: ["설치 화면에서 「업데이트」를 눌러 주세요", true],
    perm: ["「이 출처 허용」을 켠 뒤 돌아와 [업데이트]를 다시 눌러 주세요", true],
    installFail: [`설치하지 못했어요 — ${info.msg || ""}`, true],
    installCancel: ["설치를 취소했어요", true],
  }[state];
  if (M) {
    $("updMsg").textContent = M[0];
    $("updGo").hidden = !M[1];
    $("updGo").disabled = false;
    $("updGo").textContent = state === "installFail" || state === "installCancel" ? "다시" : "업데이트";
    $("updLater").hidden = !!info.required || state === "downloading";   // 꼭 해야 하는 업데이트는 「나중에」 없음
    const head = document.querySelector("header.top");             // 머리 줄(저장 목록 · 설정 단추)은 가리지 않게 그 아래에
    $("updBar").style.top = (head ? Math.round(head.getBoundingClientRect().bottom) + 6 : 8) + "px";
    $("updBar").hidden = false;
    if (updAsked) closeDialogs();
  } else if (updAsked) toast(state === "none" ? "지금이 최신이에요" : "확인하지 못했어요 — 인터넷을 확인해 주세요");
  updAsked = false;
}
if (APP && APP.updateState && !FLOAT) {
  $("btnUpdCheck").hidden = false;
  $("btnUpdCheck").addEventListener("click", () => {
    updAsked = true;
    $("btnUpdCheck").disabled = true;
    setTimeout(() => { $("btnUpdCheck").disabled = false; }, 8000);   // 이미 확인 중이면 답이 안 올 수 있음
    APP.checkUpdate();
  });
  $("updGo").addEventListener("click", () => { $("updGo").disabled = true; persist(); APP.installApk(); });
  $("updLater").addEventListener("click", () => { $("updBar").hidden = true; });
  const st = APP.updateState();
  if (st) update(st, JSON.parse(APP.updateInfo() || "{}"));
}

window.__piyak = { db, bird, newNote, openEditor, closeEditor, saveNow, renderSaves, openRecord, addRecord, persist,
                   openById, newFromWidget, toast, refreshHome, floatNew, floatClose, reloadDb, openSettings, update, newFromShare };
