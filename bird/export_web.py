"""PC판 그림·설명서를 웹앱(web/)으로 옮긴다 — sprites.js(병아리·장식 칸 그림) + 아이콘 PNG.

쓰는 법: py -3.12 export_web.py   (PIL 필요)
"""
import json
import re
from pathlib import Path

from PIL import Image

import paper
import sprite

HERE = Path(__file__).parent
WEB = HERE / "web"


def app_version():
    """android/AndroidManifest.xml 의 versionName — 앱 이름 옆에 보이는 버전(여기가 단 하나의 기준)."""
    m = re.search(r'android:versionName="([^"]+)"', (HERE.parent / "android" / "AndroidManifest.xml").read_text(encoding="utf-8"))
    return m.group(1) if m else ""


def sprites_js():
    data = {
        "version": app_version(),
        "pal": sprite.PAL,
        "frames": sprite.frames(),
        "chars": {k: sprite.frames(k) for k in sprite.CHARACTERS},
        "charNames": {k: v[0] for k, v in sprite.CHARACTERS.items()},
        "music": sprite.MUSIC,
        "zzz": sprite.ZZZ, "zzzColor": sprite.ZZZ_COLOR,     # 잠잘 때 Z
        "gw": sprite.GW,
        "paper": {
            "pal": paper.PAL, "outer": paper.OUTER, "inner": paper.INNER, "paperColor": paper.PAPER,
            "rule": paper.RULE, "ink": paper.INK,
            "sun": paper.SUN, "heart": paper.HEART, "spark": paper.SPARK, "flower": paper.FLOWER,
            "flowerS": paper.FLOWER_S, "diamond": paper.DIAMOND,
            "colors": paper.COLORS,                      # 쪽지 색(쪽지마다 고름)
        },
    }
    return "// export_web.py 가 만든 파일(손으로 고치지 않음)\nconst SPRITES = " + json.dumps(data, ensure_ascii=False) + ";\n"


def main():
    if sprite.NO_POLICE:
        raise SystemExit("PIYAK_NO_POLICE 가 켜져 있으면 web/ 원본을 덮지 않음 — 경찰 뺀 웹앱은 build_web.py --no-police")
    WEB.mkdir(exist_ok=True)
    (WEB / "sprites.js").write_text(sprites_js(), encoding="utf-8")
    icons = WEB / "icons"
    icons.mkdir(exist_ok=True)
    rows = sprite.frames()["perch"][0]
    for size, name, pad in ((192, "icon-192.png", 0.10), (512, "icon-512.png", 0.10),
                            (180, "apple-touch-icon.png", 0.10), (512, "maskable-512.png", 0.22)):
        img = Image.new("RGB", (size, size), paper.PAPER)
        scale = int(size * (1 - 2 * pad) / sprite.GW)
        ox = (size - sprite.GW * scale) // 2
        oy = (size - sprite.GH * scale) // 2
        for y, r in enumerate(rows):
            for x, c in enumerate(r):
                if c != ".":
                    col = tuple(int(sprite.PAL[c][i:i + 2], 16) for i in (1, 3, 5))
                    img.paste(col, (ox + x * scale, oy + y * scale, ox + (x + 1) * scale, oy + (y + 1) * scale))
        img.save(icons / name)
    print("ok", WEB)


if __name__ == "__main__":
    main()
