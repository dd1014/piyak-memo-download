"""쪽지 규칙 시험 — 휴대폰판 test_checklist.mjs · test_dday.mjs 와 같은 경우를 notelogic.py 에 돌려 본다.
쓰는 법: py -3.12 test_notelogic.py
"""
import sys
from datetime import date, datetime

import notelogic as nl

fail = 0


def eq(name, got, want):
    global fail
    ok = got == want
    fail += not ok
    print("ok  " if ok else "FAIL", name, "" if ok else f"\n   받은 값: {got!r}\n   기대 값: {want!r}")


def typed(text, enters):
    """text 줄들 뒤에 엔터를 enters 번 누른 결과(커서는 마지막 줄 끝)."""
    lines = text.split("\n")
    row, col = len(lines) - 1, len(lines[-1])
    for _ in range(enters):
        lines, row, col = nl.press_enter(lines, row, col)
    return "\n".join(lines), row, col


# --- 체크리스트: 제목 줄 다음부터(row 0 은 제목이라 규칙이 안 걸림)
eq("제목 줄 엔터는 그냥 줄바꿈", typed("제목", 1)[0], "제목\n")
eq("엔터: 다음 줄에 ☐", typed("제목\n☐ 우유", 1)[0], "제목\n☐ 우유\n☐ ")
eq("엔터 한 번 더", typed("제목\n☐ 우유\n☐ 계란", 1)[0], "제목\n☐ 우유\n☐ 계란\n☐ ")
eq("빈 ☐ 줄에서 엔터 → ☐ 사라짐", typed("제목\n☐ 우유\n☐ ", 1)[0], "제목\n☐ 우유\n")
eq("☐ 없이 줄바꿈 해도 ☐ 안 생김(긴 글)", typed("제목\n☐ 우유\n길게 쓰는 설명", 1)[0], "제목\n☐ 우유\n길게 쓰는 설명\n")
r = typed("제목\n☐ 우유\n길게 쓰는 설명\n이어서 한 줄 더", 2)[0]
eq("빈 줄에서 엔터를 눌러도 ☐ 안 생김(PC 는 이 규칙을 뺌)", r, "제목\n☐ 우유\n길게 쓰는 설명\n이어서 한 줄 더\n\n")
eq("☐ 뗀 뒤 엔터를 여러 번 눌러도 ☐ 안 생김", typed("제목\n☐ a\n☐ ", 4)[0], "제목\n☐ a\n\n\n\n")
eq("☐ 가 하나도 없는 쪽지는 ☐ 안 생김", typed("가\n나\n다", 1)[0] + "|" + typed("가\n\n나", 2)[0], "가\n나\n다\n|가\n\n나\n\n")
eq("줄 가운데 엔터 → 뒷글이 다음 ☐ 줄로", nl.press_enter(["제목", "☐ abcd"], 1, 4), (["제목", "☐ ab", "☐ cd"], 2, 2))

# --- 단추 · 톡 · 지우기
eq("단추: 빈 줄에 ☐", nl.toggle_lines([""]), ["☐ "])
eq("단추: 여러 줄 ☐", nl.toggle_lines(["가", "나"]), ["☐ 가", "☐ 나"])
eq("단추: 모두 ☐ 줄이면 해제", nl.toggle_lines(["☐ 가", "☑ 나"]), ["가", "나"])
eq("단추: 섞이면 없는 줄에만", nl.toggle_lines(["☐ 가", "나"]), ["☐ 가", "☐ 나"])
eq("톡 → ☑", nl.flip_mark("☐ 우유", 0), "☑ 우유")
eq("다시 톡 → ☐", nl.flip_mark("☑ 우유", 1), "☐ 우유")
eq("글 가운데 톡 → 그대로", nl.flip_mark("☐ 우유", 4), None)
eq("☐ 만 남으면 지움", (nl.lone_mark("☐", 1), nl.lone_mark("☐ ", 2), nl.lone_mark("☐", 0)), (True, False, False))

# --- 제목 · 미리보기
eq("제목: 첫 줄 · ☐ 뺌", nl.title_of("☐ 장보기\n우유"), "장보기")
eq("제목: 비면 제목 없음", nl.title_of(""), "제목 없음")
eq("미리보기: 본문 첫 글줄", nl.preview_of("제목\n\n☐ 우유\n계란"), "우유")
eq("미리보기: 본문 없음", nl.preview_of("제목만"), "")

# --- 디데이
today = date(2026, 11, 23)
eq("D-7", nl.dday_info("2026-11-30", today), ("D-7", "near"))
eq("D-8", nl.dday_info("2026-12-01", today), ("D-8", "far"))
eq("D-day", nl.dday_info("2026-11-23", today), ("D-day", "today"))
eq("D+3", nl.dday_info("2026-11-20", today), ("D+3", "past"))
eq("디데이 없음 · 잘못된 날짜", (nl.dday_info(None, today), nl.dday_info("2026-13-40", today)), (None, None))
eq("한 달 뒤(31일 → 말일)", nl.shift_date(date(2026, 1, 31), "m", 1), date(2026, 2, 28))
eq("한 달 앞(3월 31일 → 2월 말)", nl.shift_date(date(2026, 3, 31), "m", -1), date(2026, 2, 28))
eq("12월 + 1달 → 다음 해 1월", nl.shift_date(date(2026, 12, 15), "m", 1), date(2027, 1, 15))
eq("1월 − 1달 → 지난해 12월", nl.shift_date(date(2026, 1, 15), "m", -1), date(2025, 12, 15))
eq("윤일 + 1년 → 2월 28일", nl.shift_date(date(2024, 2, 29), "y", 1), date(2025, 2, 28))
eq("일 단위", nl.shift_date(date(2026, 11, 30), "d", 1), date(2026, 12, 1))
eq("설명 글", (nl.dday_sub("2026-11-23", today), nl.dday_sub("2026-11-30", today), nl.dday_sub("2026-11-20", today)),
   ("오늘이에요!", "오늘부터 7일 남았어요", "3일 지났어요"))

# --- 저장 목록
s = []
eq("빈 글은 기록 안 함", nl.add_record(s, "a", "  \n", "2026-11-23T10:00:00"), False)
eq("처음 저장 → 기록", nl.add_record(s, "a", "첫 글", "2026-11-23T10:00:00"), True)
eq("같은 내용 다시 저장 → 건너뜀", nl.add_record(s, "a", "첫 글", "2026-11-23T10:01:00"), False)
eq("다른 쪽지는 같은 글도 기록", nl.add_record(s, "b", "첫 글", "2026-11-23T10:02:00"), True)
eq("글이 바뀌면 기록(새 것이 맨 위)", (nl.add_record(s, "a", "둘째 글", "2026-11-23T10:03:00"), s[0]["text"], len(s)),
   (True, "둘째 글", 3))
big = []
for i in range(nl.MAX_SAVES + 5):
    nl.add_record(big, "n", f"글 {i}")
eq("300개까지만 보관(옛 것부터 버림)", (len(big), big[0]["text"]), (nl.MAX_SAVES, f"글 {nl.MAX_SAVES + 4}"))
now = datetime(2026, 11, 23, 12, 0)
eq("시간 글: 오늘 · 어제 · 같은 해 · 다른 해",
   (nl.fmt_time("2026-11-23T09:05:00", now), nl.fmt_time("2026-11-22T21:30:00", now),
    nl.fmt_time("2026-11-03T08:00:00", now), nl.fmt_time("2025-01-02T08:00:00", now)),
   ("오늘 09:05", "어제 21:30", "11월 3일 08:00", "2025년 1월 2일 08:00"))

# --- 글자 서식 이름 · 크기 단계 · 저장 기록의 서식
eq("글꼴 태그 이름 ↔ 읽기", (nl.font_tag(True, False, 3), nl.parse_font_tag("fmt:1:0:3"), nl.parse_font_tag("fmt:0:1:-2")),
   ("fmt:1:0:3", (True, False, 3), (False, True, -2)))
eq("글꼴 태그가 아닌 이름은 None", (nl.parse_font_tag("fmt:u"), nl.parse_font_tag("fmt:c#d94848"), nl.parse_font_tag("title")),
   (None, None, None))
eq("크기 한 단계 크게", (nl.step_size(0, 1), nl.step_size(3, 1), nl.step_size(-2, 1)), (3, 6, 0))
eq("크기 한 단계 작게", (nl.step_size(0, -1), nl.step_size(3, -1), nl.step_size(10, -1)), (-2, 0, 6))
eq("크기 끝에서는 그대로", (nl.step_size(10, 1), nl.step_size(-2, -1)), (10, -2))
eq("단계 사이 값도 가까운 단계로", (nl.step_size(1, 1), nl.step_size(1, -1)), (3, 0))
eq("서식 없는 글: 첫 줄만 굵게", (nl.base_style(1)["b"], nl.base_style(2)["b"]), (True, False))
sv = []
f1 = [["fmt:1:0:0", "2.0", "2.3"]]
nl.add_record(sv, "a", "글", "2026-11-23T10:00:00")
eq("서식만 바뀌어도 새 기록", nl.add_record(sv, "a", "글", "2026-11-23T10:01:00", f1), True)
eq("같은 글 · 같은 서식은 건너뜀", nl.add_record(sv, "a", "글", "2026-11-23T10:02:00", f1), False)
eq("기록에 서식이 남음(없으면 키도 없음)", ("fmt" in sv[0], sv[0].get("fmt"), "fmt" in sv[1]), (True, f1, False))


print(f"\n실패 {fail} 건" if fail else "\n모두 통과")
sys.exit(1 if fail else 0)
