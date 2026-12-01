"""쪽지 규칙(화면 없이 시험할 수 있게 따로) — 체크리스트 · 디데이 · 저장 목록 · 제목.

휴대폰판 web/app.js 와 같은 규칙. 글은 「줄 목록」(lines)과 「줄 번호 row(0부터) · 칸 col」로 다룬다.
쪽지 글의 첫 줄이 제목이라, 체크리스트 규칙은 제목 줄(row 0)에는 걸지 않는다.
"""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta

BOX = "☐ "
MARK = re.compile(r"^[☐☑] ?")
MAX_SAVES = 300


# ---------------------------------------------------------------- 체크리스트
def enter_action(lines: list[str], row: int, col: int) -> str:
    """엔터를 누른 자리에서 할 일.

    plain      그냥 줄바꿈
    box_next   줄바꿈 + 다음 줄 맨 앞에 ☐
    box_remove 빈 ☐ 줄이었음 → ☐ 를 지우고 빈 줄로(보통 글쓰기로 돌아감)

    ☐ 를 뗀 뒤에는 엔터를 몇 번 눌러도 ☐ 가 다시 생기지 않는다(다시 쓰려면 ☑ 단추). — 휴대폰판은 「빈 줄에서
    엔터 → ☐ 다시」 규칙이 있었는데, PC 에서 써 보니 ☐ 없이 줄바꿈하며 쓰는 걸 방해해서 PC 는 뺐다(11-24).
    """
    if row <= 0:                                   # 제목 줄
        return "plain"
    line = lines[row]
    before, after = line[:col], line[col:]
    m = MARK.match(before)
    if m:
        if before[m.end():].strip() == "" and after == "":
            return "box_remove"
        return "box_next"
    return "plain"


def press_enter(lines: list[str], row: int, col: int):
    """엔터 한 번의 결과(시험용): (새 줄 목록, row, col)."""
    act = enter_action(lines, row, col)
    ls = list(lines)
    line = ls[row]
    if act == "box_next":
        ls[row:row + 1] = [line[:col], BOX + line[col:]]
        return ls, row + 1, len(BOX)
    if act == "box_remove":
        ls[row] = ""
        return ls, row, 0
    ls[row:row + 1] = [line[:col], line[col:]]
    return ls, row + 1, 0


def toggle_lines(lines: list[str]) -> list[str]:
    """☑ 단추: 줄마다 ☐ 를 붙인다(이미 ☐ 줄은 그대로). 고른 줄이 모두 ☐ 줄이면 모두 뗀다."""
    all_box = all(MARK.match(l) for l in lines)
    return [MARK.sub("", l, count=1) if all_box else (l if MARK.match(l) else BOX + l) for l in lines]


def flip_mark(line: str, col: int):
    """☐ 를 톡 누르면 ☑ (한 번 더 누르면 ☐). 해당 없으면 None, 있으면 새 줄 글."""
    if col > 1 or line[:1] not in ("☐", "☑"):
        return None
    return ("☑" if line[0] == "☐" else "☐") + line[1:]


def lone_mark(line: str, col: int) -> bool:
    """글자를 지우다가 ☐ 만 남았으면(커서가 줄 끝) 같이 지운다."""
    return line in ("☐", "☑") and col == len(line)


# ---------------------------------------------------------------- 제목 · 미리보기
def title_of(text: str) -> str:
    """목록·저장 기록에 나오는 제목: 첫 줄(☐ ☑ 는 뺌). 비면 「제목 없음」"""
    first = (text or "").split("\n", 1)[0]
    return MARK.sub("", first, count=1).strip() or "제목 없음"


def preview_of(text: str) -> str:
    """둘째 줄 미리보기: 본문에서 처음 나오는 글 있는 줄(☐ ☑ 는 뺌)."""
    rest = (text or "").split("\n", 1)[1] if "\n" in (text or "") else ""
    for line in rest.split("\n"):
        s = MARK.sub("", line, count=1).strip()
        if s:
            return s
    return ""


# ---------------------------------------------------------------- 디데이
def parse_ymd(s):
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def ymd(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"


def dday_diff(dday, today: date | None = None):
    """남은 날(오늘이면 0, 지났으면 음수). 날짜가 없으면 None"""
    d = parse_ymd(dday)
    return None if d is None else (d - (today or date.today())).days


def dday_info(dday, today: date | None = None):
    """표에 쓸 글자와 색 종류 (label, cls): far(8일 이상) · near(7일 이내) · today · past. 없으면 None"""
    n = dday_diff(dday, today)
    if n is None:
        return None
    label = "D-day" if n == 0 else f"D-{n}" if n > 0 else f"D+{-n}"
    return label, ("past" if n < 0 else "today" if n == 0 else "near" if n <= 7 else "far")


DD_COLORS = {                       # 종류 → (표 바탕, 글자)
    "far": ("#ffe7a0", "#7a4a10"),
    "near": ("#ff8a5c", "#ffffff"),
    "today": ("#ffc400", "#5a3a00"),
    "past": ("#d9d5cb", "#6a6558"),
}
DD_BIG = {"far": "#b5801a", "near": "#e5733a", "today": "#d79a00", "past": "#8a8578"}


def shift_date(d: date, unit: str, k: int) -> date:
    """날짜를 년·월·일 단위로 옮긴다(31일에서 한 달 뒤 → 그 달 마지막 날)."""
    if unit == "d":
        return d + timedelta(days=k)
    months = d.year * 12 + (d.month - 1) + (12 * k if unit == "y" else k)
    y, m = divmod(months, 12)
    m += 1
    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).day
    return date(y, m, min(d.day, last))


def dday_sub(dday, today: date | None = None) -> str:
    n = dday_diff(dday, today)
    if n is None:
        return ""
    return "오늘이에요!" if n == 0 else f"오늘부터 {n}일 남았어요" if n > 0 else f"{-n}일 지났어요"


# ---------------------------------------------------------------- 저장 목록
def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def add_record(saves: list, note_id: str, text: str, when: str | None = None, fmt=None) -> bool:
    """저장 단추를 누를 때마다 기록(같은 쪽지의 가장 최근 기록과 글 · 서식이 같으면 건너뜀). 새 기록이 맨 위."""
    text = text or ""
    if not text.strip():
        return False
    fmt = fmt or None
    last = next((r for r in saves if r.get("noteId") == note_id), None)
    if last and last.get("text") == text and (last.get("fmt") or None) == fmt:
        return False
    rec = {"id": f"{int(time.time() * 1000):x}{len(saves)}", "noteId": note_id, "text": text, "time": when or now_iso()}
    if fmt:
        rec["fmt"] = fmt
    saves.insert(0, rec)
    del saves[MAX_SAVES:]
    return True


def fmt_time(iso: str, now: datetime | None = None) -> str:
    """오늘 14:05 · 어제 09:30 · 11월 3일 08:00 (해가 다르면 2025년 …)"""
    try:
        d = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    now = now or datetime.now()
    hm = f"{d.hour:02d}:{d.minute:02d}"
    if d.date() == now.date():
        return f"오늘 {hm}"
    if d.date() == now.date() - timedelta(days=1):
        return f"어제 {hm}"
    return f"{str(d.year) + '년 ' if d.year != now.year else ''}{d.month}월 {d.day}일 {hm}"

# ---------------------------------------------------------------- 글자 서식(굵게 · 기울임 · 밑줄 · 크기 · 색)
# 글 칸의 태그 이름으로 저장: 글꼴 "fmt:굵게:기울임:크기차이" · 밑줄 "fmt:u" · 색 "fmt:c#rrggbb" · 형광펜 "fmt:h#rrggbb"
SIZE_STEPS = (-2, 0, 3, 6, 10)                   # 기본 글자 크기에 더할 포인트: 작게 · 보통 · 크게 · 아주 크게 · 제목 크기
SIZE_NAMES = {-2: "작게", 0: "보통", 3: "크게", 6: "아주 크게", 10: "제목 크기"}
FMT_COLORS = (("기본 색", None), ("빨강", "#d94848"), ("주황", "#e8832a"), ("초록", "#3f9b5a"),
              ("파랑", "#3a7fd0"), ("보라", "#8a5cc6"), ("분홍", "#e0629a"), ("회색", "#8a8578"))
HL_COLORS = (("노랑", "#fff06a"), ("연두", "#c9f09a"), ("하늘", "#b3e2ff"), ("분홍", "#ffc4de"), ("주황", "#ffd49c"))
HL_DEFAULT = HL_COLORS[0][1]


def font_tag(b, i, z) -> str:
    return f"fmt:{int(bool(b))}:{int(bool(i))}:{int(z)}"


def parse_font_tag(name):
    """글꼴 태그 이름 → (굵게, 기울임, 크기차이). 글꼴 태그가 아니면 None"""
    m = re.fullmatch(r"fmt:([01]):([01]):(-?\d+)", name or "")
    return (m[1] == "1", m[2] == "1", int(m[3])) if m else None


def step_size(z: int, k: int) -> int:
    """글자를 한 단계 크게(k>0) · 작게(k<0). 끝이면 그대로"""
    if k > 0:
        up = [s for s in SIZE_STEPS if s > z]
        return up[0] if up else SIZE_STEPS[-1]
    down = [s for s in SIZE_STEPS if s < z]
    return down[-1] if down else SIZE_STEPS[0]


def base_style(row: int) -> dict:
    """서식을 하나도 안 줬을 때의 글 모양. 첫 줄(제목)은 굵게."""
    return {"b": row == 1, "i": False, "z": 0, "u": False, "c": None, "h": None}
