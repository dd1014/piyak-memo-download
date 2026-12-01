"""삐약메모 안드로이드 새 판 올리기 — 휴대폰 앱의 「업데이트」가 이걸 보고 새 판을 받아 설치한다(2.5~).

쓰는 법: (먼저 build_apk.py 로 dist\\삐약메모.apk 를 만든 뒤)
         .venv\\Scripts\\python.exe android\\release_apk.py [--notes "바뀐 것"] [--required]

- GitHub **공개** 저장소 dd1014/piyak-memo-release 에 릴리즈 v<판> 을 만들고 apk 와 apk.txt 를 붙인다(없으면 저장소부터 만듦).
- 앱은 https://github.com/dd1014/piyak-memo-release/releases/latest/download/apk.txt 를 본다 → 가장 새 릴리즈가 곧 배포판.
- --required = 앱 알림 줄에 「나중에」가 없음(min = 이 판).
- 코드 저장소(piyak-memo)는 비공개 그대로. 공개 저장소에는 apk 와 apk.txt 만 올라간다.
- gh(GitHub CLI) 로그인이 필요하다.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APK = HERE.parent / "dist" / "삐약메모.apk"
REPO = "dd1014/piyak-memo-release"


def gh() -> str:
    g = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"
    if not Path(g).exists():
        sys.exit("gh(GitHub CLI)가 없어요")
    return g


def run(*cmd, check=True):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        sys.exit(f"실패: {' '.join(map(str, cmd[:4]))}\n{r.stdout}\n{r.stderr}")
    return r


def badging(apk: Path):
    """apk 안의 진짜 versionCode · versionName (aapt2 로 읽음, 없으면 매니페스트)"""
    sdk = Path(os.environ.get("PIYAK_ANDROID", Path.home() / "android-build"))
    aapt2 = next(iter(sorted(sdk.glob("**/build-tools/*/aapt2.exe"))), None)
    if aapt2:
        with tempfile.TemporaryDirectory() as t:              # aapt2 는 한글 경로를 못 열어 영문 임시 폴더로
            p = Path(t) / "a.apk"
            shutil.copy(apk, p)
            out = run(aapt2, "dump", "badging", p).stdout
    else:
        out = (HERE / "AndroidManifest.xml").read_text(encoding="utf-8")
        print("※ aapt2 를 못 찾아 매니페스트 값을 씀 — apk 가 지금 매니페스트로 만든 것인지 확인하세요")
    code = int(re.search(r'versionCode=[\'"](\d+)', out).group(1))
    name = re.search(r'versionName=[\'"]([^\'"]+)', out).group(1)
    return code, name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", default="")
    ap.add_argument("--required", action="store_true")
    a = ap.parse_args()
    if not APK.exists():
        sys.exit(f"{APK} 가 없어요 — 먼저 build_apk.py")
    data = APK.read_bytes()
    code, name = badging(APK)
    sha = hashlib.sha256(data).hexdigest()
    file = f"piyak-memo-{name}.apk"
    tag = f"v{name}"
    url = f"https://github.com/{REPO}/releases/download/{tag}/{file}"
    info = "\n".join([f"code\t{code}", f"name\t{name}", f"file\t{file}", f"size\t{len(data)}",
                      f"sha\t{sha}", f"min\t{code if a.required else 0}", f"url\t{url}"]) + "\n"
    g = gh()
    if run(g, "repo", "view", REPO, check=False).returncode:
        print(f"공개 저장소 {REPO} 를 만들어요")
        run(g, "repo", "create", REPO, "--public", "--add-readme",
            "--description", "삐약메모 안드로이드 앱 업데이트 파일(apk)")
    if run(g, "release", "view", tag, "-R", REPO, check=False).returncode == 0:
        sys.exit(f"릴리즈 {tag} 가 이미 있어요 — AndroidManifest.xml 의 versionCode · versionName 을 올리고 다시 빌드하세요")
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / file
        f.write_bytes(data)
        i = Path(t) / "apk.txt"
        i.write_text(info, encoding="utf-8", newline="\n")
        notes = (a.notes + "\n\n" if a.notes else "") + f"삐약메모 안드로이드 {name} (versionCode {code})\nsha256 {sha}"
        run(g, "release", "create", tag, f, i, "-R", REPO, "-t", f"삐약메모 {name}", "-n", notes, "--latest")
    print(info)
    print(f"올렸어요: https://github.com/{REPO}/releases/tag/{tag}")


if __name__ == "__main__":
    main()
