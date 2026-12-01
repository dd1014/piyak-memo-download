"""삐약메모 설치 파일 만들기 — 병아리 아이콘(icon.ico)을 그린 뒤 PyInstaller 로 exe 하나로 묶는다.

쓰는 법: ..\\.venv\\Scripts\\python.exe build.py  → dist\\삐약메모.exe → ..\\dist\\삐약메모_설치.exe 로 복사
(처음 실행하면 「설치할까요?」를 묻고 %LOCALAPPDATA%\\Programs\\삐약메모 에 설치한다)
--no-police 를 붙이면 경찰 병아리를 뺀 판 → ..\\dist\\삐약메모_설치_경찰없음.exe (설치되는 앱 이름은 같음)
"""
import os
import shutil
import struct
import subprocess
import sys
import tkinter as tk
from pathlib import Path

STORE = "--store" in sys.argv                    # Microsoft Store(MSIX)용: 경찰 없음 · 폴더 형태 · 스스로 설치 안 함
if "--no-police" in sys.argv or STORE:
    os.environ["PIYAK_NO_POLICE"] = "1"
if STORE:
    os.environ["PIYAK_STORE"] = "1"

import sprite  # noqa: E402  (위 환경변수를 본 뒤 읽어야 함)

HERE = Path(__file__).parent
APP = "삐약메모"
SUFFIX = "_경찰없음" if sprite.NO_POLICE else ""


def make_icon():
    """서 있는 병아리를 256×256 PNG(바탕 투명)로 그려 ICO 로 감싼다."""
    root = tk.Tk()
    root.withdraw()
    rows = sprite.frames()["perch"][0]
    scale = 8
    img = tk.PhotoImage(width=256, height=256)
    ox = (256 - sprite.GW * scale) // 2
    oy = (256 - sprite.GH * scale) // 2 + 8
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != ".":
                img.put(sprite.PAL[c], to=(ox + x * scale, oy + y * scale, ox + (x + 1) * scale, oy + (y + 1) * scale))
    png = HERE / "build" / "icon.png"
    png.parent.mkdir(exist_ok=True)
    img.write(str(png), format="png")
    root.destroy()
    data = png.read_bytes()
    ico = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(data), 22) + data
    out = HERE / "build" / "icon.ico"
    out.write_bytes(ico)
    return out


def main():
    icon = make_icon()
    hooks = []
    if sprite.NO_POLICE:                         # exe 가 켜질 때마다 환경변수를 다시 세워 경찰을 뺀 채로 둠
        hook = HERE / "build" / "rth_no_police.py"
        hook.write_text('import os\nos.environ["PIYAK_NO_POLICE"] = "1"\n', encoding="utf-8")
        hooks = ["--runtime-hook", str(hook)]
    if STORE:                                    # 스토어 판: 설치 · 제거 · 자동 실행을 윈도우가 맡음
        hook = HERE / "build" / "rth_store.py"
        hook.write_text('import os\nos.environ["PIYAK_STORE"] = "1"\n', encoding="utf-8")
        return build_store(icon, hooks + ["--runtime-hook", str(hook)])
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
                    "--name", APP, "--icon", str(icon), *hooks, str(HERE / "memo_bird.py")], check=True, cwd=HERE)
    exe = HERE / "dist" / f"{APP}.exe"
    setup = HERE.parent / "dist" / f"{APP}_설치{SUFFIX}.exe"
    try:
        shutil.copy2(exe, setup)
    except PermissionError:                      # 옛 설치 파일이 켜져 있으면 덮지 않고 새 이름으로
        setup = setup.with_name(f"{APP}_설치{SUFFIX}_새판.exe")
        shutil.copy2(exe, setup)
    print(setup, round(setup.stat().st_size / 1024 / 1024, 1), "MB")
    import guide                                 # 설치 파일 옆에 사용 설명서(메모장으로 열림)
    doc = HERE.parent / "dist" / f"{APP}_사용설명서.txt"
    doc.write_text(guide.TEXT.replace("\n", "\r\n"), encoding="utf-8-sig")
    print(doc)


def build_store(icon, hooks):
    """MSIX 안에 넣을 앱 폴더(..\\dist\\msix\\layout\\app). 한 파일 exe 는 켤 때마다 임시 폴더에 풀어서 느리므로 폴더 형태로.
    포장은 ..\\msstore\\make_msix.py"""
    work = HERE / "build" / "store"
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
                    "--name", "PiyakMemo", "--icon", str(icon), "--distpath", str(work / "dist"),
                    "--workpath", str(work / "work"), "--specpath", str(work), *hooks,
                    str(HERE / "memo_bird.py")], check=True, cwd=HERE)
    app = HERE.parent / "dist" / "msix" / "layout" / "app"
    if app.exists():
        shutil.rmtree(app)
    shutil.copytree(work / "dist" / "PiyakMemo", app)
    print(app / "PiyakMemo.exe")


if __name__ == "__main__":
    main()
