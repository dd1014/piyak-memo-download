// 체크리스트(☐/☑) 엔터·단추·톡 규칙 시험 — 브라우저 없이 app.js 의 해당 조각만 가짜 글상자에 올려 돌린다.
// 쓰는 법: node test_checklist.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const src = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "web", "app.js"), "utf8");
const a = src.indexOf("/* ------------------------------------------------------------ 체크리스트");
const b = src.indexOf("/** 저장 단추");
if (a < 0 || b < 0) throw new Error("app.js 에서 체크리스트 조각을 못 찾음");
const code = src.slice(a, b);

class FakeTA {
  constructor() { this.value = ""; this.selectionStart = 0; this.selectionEnd = 0; this.L = {}; }
  addEventListener(t, f) { (this.L[t] ||= []).push(f); }
  fire(t, e = {}) { for (const f of this.L[t] || []) f(e); }
  focus() {}
  setSelectionRange(s, e) { this.selectionStart = s; this.selectionEnd = e; }
  setRangeText(text, from, to, mode) {
    const oldEnd = this.selectionEnd;
    this.value = this.value.slice(0, from) + text + this.value.slice(to);
    if (mode === "end") this.selectionStart = this.selectionEnd = from + text.length;
    else if (mode === "preserve") this.selectionEnd = Math.min(oldEnd, this.value.length);
  }
  type(s) {
    for (const ch of s) {
      this.fire("beforeinput", {});
      const p = this.selectionStart;
      this.value = this.value.slice(0, p) + ch + this.value.slice(this.selectionEnd);
      this.selectionStart = this.selectionEnd = p + 1;
      this.fire("input", { inputType: ch === "\n" ? "insertLineBreak" : "insertText" });
    }
  }
  back() {
    this.fire("beforeinput", {});
    const p = this.selectionStart;
    this.value = this.value.slice(0, p - 1) + this.value.slice(p);
    this.selectionStart = this.selectionEnd = p - 1;
    this.fire("input", { inputType: "deleteContentBackward" });
  }
  tap(pos) { this.setSelectionRange(pos, pos); this.fire("click"); }
}

function make() {
  const ta = new FakeTA();
  const cur = { text: "", updated: "" };
  const btn = { addEventListener(t, f) { btn.f = f; } };
  const env = { ta, cur, nowIso: () => "t", persistLater() {}, $: () => btn, joinText: () => ta.value };   // 제목 칸은 비어 있다고 보고 본문만
  const fn = new Function(...Object.keys(env), code + "\nreturn { toggleBoxes };");
  const api = fn(...Object.values(env));
  return { ta, cur, btn, ...api };
}

let fail = 0;
function eq(name, got, want) {
  const ok = got === want;
  if (!ok) fail++;
  console.log(ok ? "ok  " : "FAIL", name, ok ? "" : `\n   받은 값: ${JSON.stringify(got)}\n   기대 값: ${JSON.stringify(want)}`);
}

{   // 1) 단추 → 글 → 엔터 → 엔터 두 번(☐ 사라짐) → 긴 글 → 엔터(줄바꿈만) → 빈 줄에서 엔터(☐ 안 생김: 11-24 에 「다시 ☐」 규칙을 뺌)
  const t = make();
  t.toggleBoxes();
  eq("단추: 빈 쪽지에 ☐", t.ta.value, "☐ ");
  t.ta.type("우유\n");
  eq("엔터: 다음 줄에 ☐", t.ta.value, "☐ 우유\n☐ ");
  t.ta.type("계란\n");
  eq("엔터 한 번 더", t.ta.value, "☐ 우유\n☐ 계란\n☐ ");
  eq("쪽지 글에도 반영", t.cur.text, t.ta.value);                 // 규칙이 글을 고칠 때 쪽지 글도 같이 갱신
  t.ta.type("\n");
  eq("빈 ☐ 줄에서 엔터 → ☐ 사라짐(빈 줄)", t.ta.value, "☐ 우유\n☐ 계란\n");
  t.ta.type("길게 쓰는 설명\n");
  eq("☐ 없이 줄바꿈 해도 ☐ 안 생김", t.ta.value, "☐ 우유\n☐ 계란\n길게 쓰는 설명\n");
  t.ta.type("이어서 한 줄 더\n");
  eq("줄바꿈 계속 ☐ 없음", t.ta.value, "☐ 우유\n☐ 계란\n길게 쓰는 설명\n이어서 한 줄 더\n");
  t.ta.type("\n");
  eq("빈 줄에서 엔터를 눌러도 ☐ 안 생김", t.ta.value, "☐ 우유\n☐ 계란\n길게 쓰는 설명\n이어서 한 줄 더\n\n");
}
{   // 2) 방금 ☐ 를 뗀 빈 줄에서 엔터를 눌러도 ☐ 가 다시 생기지 않음
  const t = make();
  t.toggleBoxes();
  t.ta.type("a\n\n");
  eq("☐ 뗀 직후 빈 줄", t.ta.value, "☐ a\n");
  t.ta.type("\n");
  eq("바로 엔터 한 번 → ☐ 안 생김", t.ta.value, "☐ a\n\n");
}
{   // 3) ☐ 가 하나도 없는 보통 쪽지는 엔터를 눌러도 ☐ 가 생기면 안 됨
  const t = make();
  t.ta.type("가\n\n나\n\n\n");
  eq("보통 쪽지: ☐ 안 생김", t.ta.value, "가\n\n나\n\n\n");
}
{   // 4) 톡: ☐ ↔ ☑, 글 가운데를 누르면 그대로
  const t = make();
  t.toggleBoxes();
  t.ta.type("우유");
  t.ta.tap(0);
  eq("톡 → ☑", t.ta.value, "☑ 우유");
  t.ta.tap(1);
  eq("다시 톡 → ☐", t.ta.value, "☐ 우유");
  t.ta.tap(4);
  eq("글 가운데 톡 → 그대로", t.ta.value, "☐ 우유");
}
{   // 5) 지우기로 ☐ 만 남으면 한 번에
  const t = make();
  t.toggleBoxes();
  t.ta.back();
  eq("☐ 만 남으면 지움", t.ta.value, "");
}
{   // 6) 줄 가운데서 엔터 → 뒷글이 다음 ☐ 줄로
  const t = make();
  t.toggleBoxes();
  t.ta.type("abcd");
  t.ta.setSelectionRange(4, 4);
  t.ta.type("\n");
  eq("가운데 엔터", t.ta.value, "☐ ab\n☐ cd");
  eq("커서는 새 ☐ 뒤", t.ta.selectionStart, 7);
}
{   // 7) 여러 줄 고르고 단추 → 모두 ☐, 다시 누르면 모두 해제
  const t = make();
  t.ta.value = "가\n나\n다";
  t.ta.setSelectionRange(0, 3);                       // 「가\n나」 두 줄
  t.toggleBoxes();
  eq("여러 줄 ☐", t.ta.value, "☐ 가\n☐ 나\n다");
  t.ta.setSelectionRange(0, 7);
  t.toggleBoxes();
  eq("여러 줄 해제", t.ta.value, "가\n나\n다");
}
{   // 8) ☐ 를 뗀 뒤에는 엔터를 몇 번 눌러도 ☐ 가 안 생기고, 글을 쓰고 엔터를 쳐도 그대로
  const t = make();
  t.toggleBoxes();
  t.ta.type("우유\n\n");
  t.ta.type("\n\n\n");
  eq("엔터를 여러 번 눌러도 ☐ 안 생김", /☐ $/.test(t.ta.value), false);
  t.ta.type("설명 글\n");
  eq("그 뒤 글을 쓰고 엔터 → 보통 줄바꿈", t.ta.value.endsWith("설명 글\n") && !/설명 글\n☐/.test(t.ta.value), true);
}

console.log(fail ? `\n실패 ${fail} 건` : "\n모두 통과");
process.exit(fail ? 1 : 0);
