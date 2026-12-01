"""쪽지 종이 꾸밈 — 크림색 종이, 노란 이중 픽셀 테두리, 모서리 분홍 마름모, 해·하트·반짝이·꽃.

draw(canvas, w, h, collapsed, color) 가 캔버스에 "deco" 꼬리표로 그린다(크기가 바뀌면 다시 부름).
쪽지 색은 COLORS(크림·분홍·하늘·민트·연보라) — 종이·테두리·줄·단추 색만 바뀌고 꾸밈은 그대로.
글 칸 자리: text_box(w, h) → (x, y, 너비, 높이)
"""
from __future__ import annotations

U = 2                                    # 픽셀 한 칸 = 2px
PAPER = "#fdf5e6"                        # 크림색 종이
OUTER, INNER = "#ffd65a", "#ffe28a"      # 바깥 굵은 테두리 · 안쪽 가는 테두리
RULE = "#f1d27e"                         # 노란 줄
INK = "#6b4a2a"                          # 글자
BTN, BTN_HOT = "#e0ad2a", "#b07a00"      # 단추 글자색 · 마우스 올렸을 때
COLORS = {   # 쪽지 색(쪽지마다 고름): 종이 · 바깥/안쪽 테두리 · 줄 · 단추 글자. 꾸밈(해·하트·꽃·마름모)은 그대로
    "cream":    {"name": "크림", "paper": PAPER, "outer": OUTER, "inner": INNER, "rule": RULE, "btn": BTN, "hot": BTN_HOT},
    "pink":     {"name": "분홍", "paper": "#fff0f3", "outer": "#ffaec0", "inner": "#ffcbd6", "rule": "#f5c0cc",
                 "btn": "#e8829a", "hot": "#c45a74"},
    "sky":      {"name": "하늘", "paper": "#eef7ff", "outer": "#9fd0f5", "inner": "#c3e2fa", "rule": "#bcdaf0",
                 "btn": "#5fa6dc", "hot": "#3a7fb5"},
    "mint":     {"name": "민트", "paper": "#effaf3", "outer": "#9fdcb4", "inner": "#c2ead0", "rule": "#bfe3cb",
                 "btn": "#55b47a", "hot": "#378a57"},
    "lavender": {"name": "연보라", "paper": "#f5f0ff", "outer": "#c6b3f0", "inner": "#dccff7", "rule": "#d6cbef",
                 "btn": "#9d84d6", "hot": "#7258b0"},
}


def theme(key):
    return COLORS.get(key) or COLORS["cream"]


TOP, BOTTOM, SIDE = 46, 50, 22           # 글 칸 위·아래·옆 여백(px)
BAR_H = 26                               # 서식 막대(B I U 글자 색 크기) 높이 — 막대가 보이면 글 칸이 그만큼 내려감
COLLAPSED_H = 46

PAL = {
    "y": "#ffcf3a", "O": "#e3a200", "Y": "#ffd21f",                 # 해
    "R": "#ff8a8a", "W": "#ffd3d3",                                  # 하트·꽃잎
    "s": "#ffc928", "w": "#fff3b0",                                  # 반짝이
    "C": "#ffe066", "G": "#86bf55", "g": "#5f9a3a",                  # 꽃 가운데·잎·줄기
    "P": "#ff9c9c", "Q": "#ffe0e0",                                  # 모서리 마름모
    "T": BTN,                                                        # 크기 손잡이
}
SUN = [
    ".....y.....",
    ".y...y...y.",
    "..y.....y..",
    "....OOO....",
    "...OYYYO...",
    "yy.OYYYO.yy",
    "...OYYYO...",
    "....OOO....",
    "..y.....y..",
    ".y...y...y.",
    ".....y.....",
]
HEART = [
    ".RR.RR.",
    "RWRRRRR",
    "RRRRRRR",
    ".RRRRR.",
    "..RRR..",
    "...R...",
]
SPARK = [
    ".s.",
    "sws",
    ".s.",
]
FLOWER = [
    "..RRR..",
    ".RRRRR.",
    "RRRCRRR",
    "RRCCCRR",
    "RRRCRRR",
    ".RRRRR.",
    "G..g..G",
    "GG.g.GG",
    ".GGgGG.",
    "...g...",
]
FLOWER_S = [
    ".RRR.",
    "RRCRR",
    ".RRR.",
    "..g..",
    "GGgGG",
    "..g..",
]
DIAMOND = [
    ".P.",
    "PQP",
    ".P.",
]
GRIP = [
    "..T",
    ".TT",
    "TTT",
]


def text_box(w, h, bar=False):
    top = TOP + (BAR_H if bar else 0)
    return SIDE, top, w - 2 * SIDE, h - top - BOTTOM


def draw(c, w, h, collapsed=False, color="cream", sun=True):
    """sun=False: 위쪽 가운데 해를 안 그림(디데이 표가 그 자리에 들어감).
    조각마다 어느 쪽에 붙었는지 꼬리표를 단다(a_tl · a_tr · a_bl · a_br · a_sun, 늘어나는 테두리 선은 edge)."""
    c.delete("deco")
    wu, hu = w // U, h // U
    th = theme(color)
    pal = {**PAL, "T": th["btn"]}

    def rect(x0, y0, x1, y1, col, anchor):              # 칸 단위, 끝 칸 포함
        c.create_rectangle(x0 * U, y0 * U, (x1 + 1) * U, (y1 + 1) * U, fill=col, outline="", tags=("deco", anchor))

    def pic(rows, x, y, anchor):
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch != ".":
                    rect(x + i, y + j, x + i, y + j, pal[ch], anchor)

    edges(c, w, h, th)
    OUTER, INNER = th["outer"], th["inner"]                               # noqa: N806 (아래 그림은 이 쪽지 색으로)
    for fx in (False, True):
        for fy in (False, True):
            X = (lambda x: wu - 1 - x) if fx else (lambda x: x)
            Y = (lambda y: hu - 1 - y) if fy else (lambda y: y)
            a = "a_" + ("b" if fy else "t") + ("r" if fx else "l")
            for x, y in ((2, 2), (3, 2), (2, 3), (3, 3)):                 # 바깥 계단
                rect(X(x), Y(y), X(x), Y(y), OUTER, a)
            for x, y in ((8, 6), (7, 7), (6, 8)):                         # 안쪽 비스듬한 모서리
                rect(X(x), Y(y), X(x), Y(y), INNER, a)
            pic(DIAMOND, min(X(4), X(6)), min(Y(4), Y(6)), a)             # 모서리 분홍 마름모
    if collapsed:
        return
    if sun:
        pic(SUN, wu // 2 - 5, 6, "a_sun")
    # (왼쪽 위 저장·불러오기 단추 옆 하트·반짝이는 2.6 부터 ☑ 체크박스 단추 자리라 뺌)
    by = hu - BOTTOM // U                                                # 아래 꽃밭
    pic(FLOWER, 9, by + 9, "a_bl")
    pic(FLOWER_S, 18, by + 13, "a_bl")
    pic(HEART, 17, by + 3, "a_bl")
    pic(SPARK, 9, by + 4, "a_bl"); pic(SPARK, 26, by + 9, "a_bl")
    pic(GRIP, wu - 12, hu - 12, "a_br")                                   # 크기 손잡이(오른쪽 아래)


def edges(c, w, h, th):
    """크기를 따라 늘어나는 테두리 선 8개(바깥 굵은 선 + 안쪽 가는 선)."""
    wu, hu = w // U, h // U
    OUTER, INNER = th["outer"], th["inner"]                               # noqa: N806
    for x0, y0, x1, y1, col in ((4, 1, wu - 5, 2, OUTER), (4, hu - 3, wu - 5, hu - 2, OUTER),
                                (1, 4, 2, hu - 5, OUTER), (wu - 3, 4, wu - 2, hu - 5, OUTER),
                                (9, 5, wu - 10, 5, INNER), (9, hu - 6, wu - 10, hu - 6, INNER),
                                (5, 9, 5, hu - 10, INNER), (wu - 6, 9, wu - 6, hu - 10, INNER)):
        c.create_rectangle(x0 * U, y0 * U, (x1 + 1) * U, (y1 + 1) * U, fill=col, outline="", tags=("deco", "edge"))
