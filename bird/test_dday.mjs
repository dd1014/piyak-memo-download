// 디데이 날짜 계산 · 표 색 · 년월일 옮기기 · 목록 순서 시험 — app.js 의 해당 조각만 꺼내 돌린다.
// 쓰는 법: node test_dday.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const src = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "web", "app.js"), "utf8");
const a = src.indexOf("/* ------------------------------------------------------------ 디데이");
const f = src.indexOf("function listOrder");
if (a < 0 || f < 0) throw new Error("app.js 에서 디데이 조각을 못 찾음");
const close = /\n\}\r?\n/g;                                   // 줄바꿈이 CRLF 여도 찾도록
close.lastIndex = f;
const m = close.exec(src);
if (!m) throw new Error("listOrder 끝을 못 찾음");
const b = m.index + m[0].length;
const { ddayDiff, ddayInfo, shiftDate, listOrder, ymd } = new Function(
  src.slice(a, b) + "\nreturn { ddayDiff, ddayInfo, shiftDate, listOrder, ymd };")();

let fail = 0;
function eq(name, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) fail++;
  console.log(ok ? "ok  " : "FAIL", name, ok ? "" : `\n   받은 값: ${JSON.stringify(got)}\n   기대 값: ${JSON.stringify(want)}`);
}

const now = new Date(2026, 10, 19, 23, 59, 30);            // 2026-11-19 밤 11시 59분(날짜는 시각과 상관없이 0시 기준)
const at = (s) => ({ dday: s });

eq("날짜 없음", ddayInfo({}, now), null);
eq("잘못된 날짜", ddayInfo(at("내일"), now), null);
eq("5일 남음", ddayInfo(at("2026-11-24"), now), { n: 5, label: "D-5", cls: "near" });
eq("7일 = 주황", ddayInfo(at("2026-11-26"), now).cls, "near");
eq("8일 = 노랑", ddayInfo(at("2026-11-27"), now).cls, "far");
eq("23일 남음", ddayInfo(at("2026-12-12"), now), { n: 23, label: "D-23", cls: "far" });
eq("당일", ddayInfo(at("2026-11-19"), now), { n: 0, label: "D-day ✦", cls: "today" });
eq("하루 지남", ddayInfo(at("2026-11-18"), now), { n: -1, label: "D+1", cls: "past" });
eq("3일 지남", ddayInfo(at("2026-11-16"), now).label, "D+3");
eq("자정 직후(00:00:05)도 같은 날로 계산", ddayDiff(at("2026-11-20"), new Date(2026, 10, 19, 0, 0, 5)), 1);
eq("해가 바뀌는 계산", ddayDiff(at("2027-01-01"), now), 43);
eq("윤년 2월 29일", ddayDiff(at("2028-02-29"), new Date(2028, 1, 28)), 1);

eq("일 +1(월말 넘김)", ymd(shiftDate(new Date(2026, 10, 30), "d", 1)), "2026-12-01");
eq("일 -1(월초 넘김)", ymd(shiftDate(new Date(2026, 11, 1), "d", -1)), "2026-11-30");
eq("월 +1: 1월 31일 → 2월 28일", ymd(shiftDate(new Date(2026, 0, 31), "m", 1)), "2026-02-28");
eq("월 +1: 윤년 1월 31일 → 2월 29일", ymd(shiftDate(new Date(2028, 0, 31), "m", 1)), "2028-02-29");
eq("월 +1: 12월 → 다음 해 1월", ymd(shiftDate(new Date(2026, 11, 15), "m", 1)), "2027-01-15");
eq("월 -1: 1월 → 전 해 12월", ymd(shiftDate(new Date(2026, 0, 15), "m", -1)), "2025-12-15");
eq("년 +1: 2월 29일 → 다음 해 2월 28일", ymd(shiftDate(new Date(2028, 1, 29), "y", 1)), "2029-02-28");
eq("오늘 +100일", ymd(shiftDate(new Date(2026, 10, 19), "d", 100)), "2027-02-27");

const notes = [
  { id: "plain-new", text: "a", updated: "2026-11-19T10:00" },
  { id: "far", text: "b", dday: "2026-12-12", updated: "2026-11-01T10:00" },
  { id: "past", text: "c", dday: "2026-11-10", updated: "2026-11-18T10:00" },
  { id: "near", text: "d", dday: "2026-11-24", updated: "2026-10-01T10:00" },
  { id: "today", text: "e", dday: "2026-11-19", updated: "2026-09-01T10:00" },
  { id: "plain-old", text: "f", updated: "2026-11-02T10:00" },
  { id: "near-same", text: "g", dday: "2026-11-24", updated: "2026-11-15T10:00" },
];
eq("목록 순서: 가까운 날 먼저 → 나머지는 고친 순",
  listOrder(notes, now).map((n) => n.id),
  ["today", "near-same", "near", "far", "plain-new", "past", "plain-old"]);
eq("원래 배열은 안 바뀜", notes[0].id, "plain-new");

console.log(fail ? `\n실패 ${fail} 건` : "\n모두 통과");
process.exit(fail ? 1 : 0);
