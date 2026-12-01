"""휴대폰 웹앱을 zip 하나로 묶는다(Netlify Drop · Releases 용).

쓰는 법: py -3.12 build_web.py               → ..\\dist\\삐약메모_웹앱.zip
         py -3.12 build_web.py --no-police   → ..\\dist\\삐약메모_웹앱_경찰없음.zip (sprites.js 만 다시 만듦)
"""
import os
import sys
import zipfile
from pathlib import Path

if "--no-police" in sys.argv:
    os.environ["PIYAK_NO_POLICE"] = "1"

import export_web                     # noqa: E402  (위 환경변수를 본 뒤 sprite 를 읽어야 함)
import sprite                         # noqa: E402

HERE = Path(__file__).parent
WEB = HERE / "web"
DIST = HERE.parent / "dist"


def main():
    DIST.mkdir(exist_ok=True)
    out = DIST / ("삐약메모_웹앱" + ("_경찰없음" if sprite.NO_POLICE else "") + ".zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(WEB.rglob("*")):
            if not f.is_file():
                continue
            name = f.relative_to(WEB).as_posix()
            if name == "sprites.js" and sprite.NO_POLICE:
                z.writestr(name, export_web.sprites_js())
            else:
                z.write(f, name)
    print("ok", out, round(out.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
