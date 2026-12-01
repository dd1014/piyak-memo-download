// 쪽지 글 = 제목(첫 줄) + 본문 나누기·합치기, 목록에 나오는 제목 시험 — app.js 의 해당 조각만 꺼내 돌린다.
// 쓰는 법: node test_title.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const src = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "web", "app.js"), "utf8");
const a = src.indexOf("/* ------------------------------------------------------------ 제목 · 본문");
const b = src.indexOf("/* ------------------------------------------------------------ 디데이");
if (a < 0 || b < 0 || b < a) throw new Error("app.js 에서 제목 조각을 못 찾음");
const { splitText, joinParts, listTitle } = new Function(src.slice(a, b) + "\nreturn { splitText, joinParts, listTitle };")();

let fail = 0;
function eq(name, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) fail++;
  console.log(ok ? "ok  " : "FAIL", name, ok ? "" : `\n   받은 값: ${JSON.stringify(got)}\n   기대 값: ${JSON.stringify(want)}`);
}

eq("나누기: 제목 + 본문", splitText("제주 여행\n☐ 항공권\n☐ 숙소"), ["제주 여행", "☐ 항공권\n☐ 숙소"]);
eq("나누기: 한 줄뿐", splitText("메모"), ["메모", ""]);
eq("나누기: 제목 뒤 줄바꿈만", splitText("메모\n"), ["메모", ""]);
eq("나누기: 빈 글", splitText(""), ["", ""]);
eq("나누기: 없는 값", splitText(undefined), ["", ""]);
eq("나누기: 첫 줄이 비어 있음", splitText("\n본문만"), ["", "본문만"]);

eq("합치기: 제목 + 본문", joinParts("제주 여행", "☐ 항공권"), "제주 여행\n☐ 항공권");
eq("합치기: 본문 없음 → 줄바꿈 안 붙임", joinParts("메모", ""), "메모");
eq("합치기: 제목 없음", joinParts("", "본문만"), "\n본문만");
eq("합치기: 둘 다 없음", joinParts("", ""), "");
for (const t of ["제주 여행\n☐ 항공권\n☐ 숙소", "메모", "\n본문만", "", "제목\n\n빈 줄 뒤"]) {
  eq(`나눴다 합치면 그대로: ${JSON.stringify(t)}`, joinParts(...splitText(t)), t);
}

eq("목록 제목: 첫 줄", listTitle("제주 여행 준비\n☐ 항공권"), "제주 여행 준비");
eq("목록 제목: 앞뒤 공백 정리", listTitle("   장보기   \n우유"), "장보기");
eq("목록 제목: ☐ 줄이면 ☐ 를 뺌", listTitle("☐ ㄴㄴ\n☐ ㄴㄴ"), "ㄴㄴ");
eq("목록 제목: ☑ 줄도 뺌", listTitle("☑ 환전"), "환전");
eq("목록 제목: 비어 있으면 제목 없음", listTitle(""), "제목 없음");
eq("목록 제목: 첫 줄이 비면 제목 없음(둘째 줄을 쓰지 않음)", listTitle("\n본문만"), "제목 없음");
eq("목록 제목: ☐ 만 있으면 제목 없음", listTitle("☐ \n내용"), "제목 없음");

console.log(fail ? `\n실패 ${fail} 건` : "\n모두 통과");
process.exit(fail ? 1 : 0);
