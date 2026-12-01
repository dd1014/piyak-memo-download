"""노란 병아리 「삐약이」 픽셀 그림 — 모양을 도형으로 칠한 뒤 테두리를 자동으로 두른다.

frames() → {"stand": [...], "walk": [...], "fly": [...], "carry": [...], ...}
각 그림은 같은 크기의 글자 줄 목록(빈 칸 ".").
"""
from __future__ import annotations

import os

PAL = {
    "K": "#7a3410",   # 테두리 갈색
    "Y": "#ffd92e",   # 몸
    "y": "#f2b705",   # 그늘
    "L": "#fff07a",   # 배
    "W": "#fffbe0",   # 반짝
    "E": "#2a1208",   # 눈
    "w": "#ffffff",   # 눈 반짝
    "O": "#ff8a1a",   # 부리·발
    "o": "#d9600a",   # 발 그늘
    "P": "#ff9494",   # 볼
    "M": "#f06070",   # 입속
    "N": "#fff27a",   # 쪽지
    "n": "#e8cf3a",   # 쪽지 접힌 곳
    "S": "#c9a27e",   # 그림자
    # 경찰 병아리(11-29 사용자 고른 「B 차분한 남색」 — 채도를 낮춘 남색 제복)
    "A": "#43598f",   # 모자
    "a": "#36497a",   # 모자 그늘
    "V": "#26304f",   # 모자 챙
    "v": "#8c9cc4",   # 챙 반짝
    "D": "#f2c654",   # 금색(배지·띠·단추)
    "d": "#cf9c2c",   # 금색 그늘
    "U": "#6a83b8",   # 제복
    "u": "#566ea3",   # 제복 그늘
    "p": "#8aa1cf",   # 주머니
    "c": "#dfe7f5",   # 깃
    "T": "#2d3858",   # 넥타이
    "B": "#2f3854",   # 허리띠
}

CHARACTERS = {          # 고를 수 있는 캐릭터: 키 → (이름, 옷)
    "chick": ("병아리", None),
    "police": ("경찰 병아리", "police"),
}
NO_POLICE = os.environ.get("PIYAK_NO_POLICE") == "1"   # 경찰 뺀 판(빌드 스크립트 --no-police 가 켬)
if NO_POLICE:
    del CHARACTERS["police"]
GW, GH = 30, 30          # 그림 칸 크기
CX = 15                  # 가운데


def blank():
    return [["."] * GW for _ in range(GH)]


def put(g, x, y, c):
    if 0 <= x < GW and 0 <= y < GH:
        g[y][x] = c


def pic(g, rows, ox, oy):
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != ".":
                put(g, ox + x, oy + y, c)


def outline(g, keep=()):
    """칠한 칸 바로 바깥(상하좌우)에 테두리 K."""
    out = [r[:] for r in g]
    for y in range(GH):
        for x in range(GW):
            if g[y][x] != ".":
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < GW and 0 <= ny < GH and g[ny][nx] not in (".", "K") and g[ny][nx] not in keep:
                    out[y][x] = "K"
                    break
    return out


def body(g, dy=0, tuft=True):
    """둥근 몸 + 그늘 + 배 + 반짝."""
    cy = 15 + dy
    for y in range(GH):
        for x in range(GW):
            nx, ny = (x + 0.5 - CX) / 10.6, (y + 0.5 - cy) / 10.2
            d = abs(nx) ** 2.4 + abs(ny) ** 2.4          # 조금 네모진 동그라미(픽셀 느낌)
            if d <= 1:
                shade = (nx * 0.55 + ny * 0.8) > 0.55 and d > 0.55
                g[y][x] = "y" if shade else "Y"
    for y in range(GH):                                    # 배
        for x in range(GW):
            if ((x + 0.5 - CX) / 6.2) ** 2 + ((y + 0.5 - (cy + 6)) / 3.6) ** 2 <= 1 and g[y][x] in "Yy":
                g[y][x] = "L"
    for x, y in ((9, 8), (10, 8), (8, 9), (9, 9), (8, 10), (11, 7)):   # 머리 반짝
        put(g, x, y + dy, "W")
    if tuft:
        pic(g, ["..YY", ".YYy", "YYY.", "Y..."], 14, 2 + dy)   # 머리 깃(삐죽)
        put(g, 12, 4 + dy, "Y"); put(g, 12, 3 + dy, "Y")


def police_uniform(g, dy=0):
    """몸 아랫부분을 파란 제복으로: 깃 · 넥타이 · 주머니 · 배지 · 허리띠."""
    top = 19 + dy
    for y in range(top, GH):
        for x in range(GW):
            if g[y][x] in "YL":
                g[y][x] = "U"
            elif g[y][x] == "y":
                g[y][x] = "u"
    for x, y in ((11, 0), (12, 0), (17, 0), (18, 0), (12, 1), (13, 1), (16, 1), (17, 1)):   # 깃(V, 좌우 같게)
        put(g, x, top + y, "c")
    for y in range(0, 4):                                                                  # 넥타이
        put(g, 14, top + y, "T"); put(g, 15, top + y, "T")
    put(g, 13, top + 3, "T"); put(g, 16, top + 3, "T")
    for px in (9, 18):                                                                     # 주머니 + 단추
        pic(g, ["ppp", "pDp"], px, top + 2)
    pic(g, [".D.", "DDD"], 19, top)                                                        # 가슴 배지
    for x in range(GW):                                                                    # 허리띠 + 버클
        if g[top + 5][x] in "Uu":
            g[top + 5][x] = "B"
    pic(g, ["DDDD", "DBBD"], 13, top + 4)


POLICE_CAP = [           # 경찰 모자(배지 · 금색 띠 · 챙)
    "......AAAAAA......",
    "...AAAAADDAAAAA...",
    ".AAAAAADDDDAAAAAa.",
    "AAAAAAADDDDAAAAAAa",
    ".AAAAAAADDAAAAAAa.",
    "DDDDDDDDDDDDDDDDDD",
    ".VVvvVVVVVVVVVVVV.",
    "..VVVVVVVVVVVVVV..",
]


def police_cap(g, dy=0):
    pic(g, POLICE_CAP, 6, 1 + dy)


def face(g, dy=0, eyes="open", mouth="open"):
    ey = 12 + dy
    for ex in (10, 18):
        if eyes == "open":
            pic(g, ["Ew", "EE", "EE"], ex, ey)
        elif eyes == "shut":
            pic(g, ["..", "EE", ".."], ex, ey)
        else:  # happy ^^
            pic(g, [".E.", "E.E"], ex - (1 if ex == 10 else 0), ey + 1)
    pic(g, ["PP", "PP"], 7, ey + 3)
    pic(g, ["PP", "PP"], 21, ey + 3)
    if mouth == "open":
        pic(g, [".OO.", "OOOO", ".MM.", "..."], 13, ey + 1)
    elif mouth == "whistle":   # 휘파람 — 동그랗게 오므린 부리
        pic(g, [".OO.", "OMMO", ".OO."], 13, ey + 1)
    else:
        pic(g, [".OO.", "OOOO", ".OO."], 13, ey + 1)


WINGS = {   # 왼쪽 날개(오른쪽은 거울) — (그림, x, y)
    "out":  (["YYYY.", "YYYYY", ".yYYY", "..yYY"], 1, 15),
    "up":   (["Y....", "YY...", "YYY..", "yYYY.", ".yYYY"], 1, 9),
    "down": (["..YY", ".YYY", "yYYY", "yyY."], 2, 18),
}


def wings(g, kind, dy=0):
    rows, x, y = WINGS[kind]
    pic(g, rows, x, y + dy)
    pic(g, [r[::-1] for r in rows], GW - x - len(rows[0]), y + dy)


FEET = {
    "stand": [(10, 26), (17, 26)],
    "walk1": [(9, 26), (18, 25)],
    "walk2": [(11, 25), (16, 26)],
}
FOOT = [".O.", "OOO", "o.o"]


def feet(g, kind):
    if kind == "tuck":
        pic(g, ["OO"], 11, 26); pic(g, ["OO"], 17, 26)
        return
    for fx, fy in FEET[kind]:
        pic(g, FOOT, fx, fy)
        put(g, fx + 1, fy - 1, "O")


NOTE = [   # 부리에 문 쪽지(테두리까지 그린 그림)
    "KKKKKKKKKK.",
    "KNNNNNNNNK.",
    "KNnnnnnNNKK",
    "KNNNNNNNNNK",
    "KNnnnnnnNNK",
    "KNNNNNNNNNK",
    "KKNnnnNNNNK",
    ".KNNNNNNNNK",
    ".KKKKKKKKKK",
]


def _make(eyes="open", mouth="open", wing="out", foot="stand", dy=0, note=False, shadow=True, outfit=None):
    g = blank()
    police = outfit == "police"
    if wing == "up":
        wings(g, wing, dy)
        body(g, dy, tuft=not police)
    else:
        body(g, dy, tuft=not police)
    if police:
        police_uniform(g, dy)
    if wing != "up":
        wings(g, wing, dy)
    if police:
        police_cap(g, dy)
    face(g, dy, eyes, "close" if note else mouth)
    feet(g, foot)
    g = outline(g)
    if note:
        pic(g, NOTE, 10, 16 + dy)
    if shadow and foot != "tuck":
        for x in range(8, 23):
            if g[29][x] == ".":
                g[29][x] = "S"
    return ["".join(r) for r in g]


def frames(character="chick"):
    outfit = CHARACTERS.get(character, CHARACTERS["chick"])[1]

    def make(**kw):
        return _make(outfit=outfit, **kw)
    return {
        "stand": [make(), make(eyes="shut")],
        "walk": [make(foot="walk1"), make(), make(foot="walk2"), make()],
        "happy": [make(eyes="happy", wing="up", dy=-1)],
        "fly": [make(wing="up", foot="tuck", dy=-1, shadow=False), make(wing="down", foot="tuck", shadow=False)],
        "carry": [make(wing="up", foot="tuck", dy=-1, note=True, shadow=False),
                  make(wing="down", foot="tuck", note=True, shadow=False)],
        "drop": [make(eyes="happy", wing="out", foot="tuck", shadow=False)],
        "drag": [make(wing="up", foot="tuck", mouth="open", shadow=False)],
        "perch": [make(shadow=False), make(eyes="shut", shadow=False)],          # 아이콘·쪽지 위에 앉음
        "whistle": [make(eyes="shut", mouth="whistle"), make(eyes="shut", mouth="whistle", wing="down")],
        "whistle_p": [make(eyes="shut", mouth="whistle", shadow=False),
                      make(eyes="shut", mouth="whistle", wing="down", shadow=False)],
        "doze": [make(eyes="shut", wing="down", dy=1), make(eyes="shut", wing="down", dy=2)],     # 꾸벅꾸벅 · 잠(Z 가 뜸)
        "doze_p": [make(eyes="shut", wing="down", dy=1, shadow=False),                           # 아이콘·쪽지 위에서 졸기
                   make(eyes="shut", wing="down", dy=2, shadow=False)],
        "peck": [make(wing="down"), make(eyes="shut", mouth="close", wing="down", dy=3)],        # 모이 쪼기(숙였다 폈다)
        "flap": [make(eyes="happy", wing="up", dy=-1), make(eyes="happy", wing="out"),            # 기지개 · 날갯짓
                 make(eyes="happy", wing="down"), make(eyes="happy", wing="out")],
    }


ZZZ = [     # 잠잘 때 머리 위로 떠오르는 Z (Q = 글자 색, 그릴 때 바꿈)
    "KKKKKKK",
    "KQQQQQK",
    "KKKKQKK",
    "..KQK..",
    "KKQKKKK",
    "KQQQQQK",
    "KKKKKKK",
]
ZZZ_COLOR = "#8fb8ff"

MUSIC = [   # 휘파람 음표 ♪ (Q = 음표 색, 그릴 때 바꿈)
    "...KK.",
    "...KQK",
    "...K.K",
    "...K..",
    ".KKK..",
    "KQQK..",
    "KQQK..",
    ".KK...",
]


if __name__ == "__main__":   # 점검: 칸 그림을 PNG 판 하나로
    import sys
    from PIL import Image
    fr = {f"{c}:{k}": v for c in CHARACTERS for k, v in frames(c).items()}
    names = [(k, i) for k, v in fr.items() for i in range(len(v))]
    s = 8
    sheet = Image.new("RGB", (len(names) * (GW + 2) * s, GH * s), "#fdf3e0")
    for n, (k, i) in enumerate(names):
        for y, r in enumerate(fr[k][i]):
            for x, c in enumerate(r):
                if c != ".":
                    col = PAL[c]
                    for yy in range(s):
                        for xx in range(s):
                            sheet.putpixel((n * (GW + 2) * s + x * s + xx, y * s + yy), tuple(int(col[j:j + 2], 16) for j in (1, 3, 5)))
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else "sheet.png")
    print(names)
