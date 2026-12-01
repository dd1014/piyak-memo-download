"""삐약메모 안드로이드 앱(apk) 만들기 — Gradle 없이 SDK 명령줄 도구로 바로 묶는다(메모리를 적게 씀).

순서: 웹앱·아이콘 복사 → aapt2(자원) → javac → d8(dex) → apk 에 dex 넣기 → zipalign → apksigner
쓰는 법: py -3.12 build_apk.py      → ..\\dist\\삐약메모.apk
         py -3.12 build_apk.py --no-police  → ..\\dist\\삐약메모_경찰없음.apk (같은 앱이라 서로 덮어 설치됨)
서명 열쇠가 없거나 정한 열쇠(KEY_SHA256)가 아니면 새로 만들지 않고 멈춘다. 새 열쇠는 --new-key 로만.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

if "--no-police" in sys.argv:
    os.environ["PIYAK_NO_POLICE"] = "1"
NO_POLICE = os.environ.get("PIYAK_NO_POLICE") == "1"

HERE = Path(__file__).parent
TOOLS = Path(os.environ.get("PIYAK_ANDROID", Path.home() / "android-build"))
KS_PASS = os.environ.get("PIYAK_KS_PASS", "")              # 서명 열쇠 비밀번호(코드에 적지 않고 환경 변수로)
if not KS_PASS:
    sys.exit("서명 열쇠 비밀번호를 환경 변수 PIYAK_KS_PASS 에 넣어 주세요. (6자 이상)")
JDK = next(TOOLS.glob("jdk-17*"))
SDK = TOOLS / "sdk"
BT = SDK / "build-tools" / "34.0.0"
ANDROID_JAR = SDK / "platforms" / "android-34" / "android.jar"
WEB = HERE.parent / "bird" / "web"
OUT = Path(tempfile.gettempdir()) / "piyak_apk_out"     # aapt2·zipalign 이 한글 경로를 못 열어 영문 임시 폴더에서 묶음
DIST = HERE.parent / "dist"
ENV = dict(os.environ, JAVA_HOME=str(JDK), PATH=str(JDK / "bin") + os.pathsep + os.environ["PATH"])


# 서명 열쇠 — 모든 PC 가 같은 열쇠 하나를 쓴다(다르면 휴대폰에 덮어 설치가 안 됨). 저장소에는 넣지 않고 PC 마다 한 번 복사해 둔다.
# 찾는 순서: 환경변수 PIYAK_KEYSTORE → android\piyak.keystore → 내 사용자 폴더\삐약메모_백업\piyak.keystore
KEY_SHA256 = "6d53257e7bca6d90540329a1a1520f5d1e0a38c0bb55a172dcff47d970323da1"   # 정한 열쇠의 인증서 지문(11-18 확정)
KEY_PLACES = [Path(p) for p in (os.environ.get("PIYAK_KEYSTORE"),) if p] + [
    HERE / "piyak.keystore", Path.home() / "삐약메모_백업" / "piyak.keystore"]
NEW_KEY = "--new-key" in sys.argv                    # 정말 새 열쇠를 만들 때만(만들면 휴대폰 앱을 지우고 새로 깔아야 함)


def key_sha256(ks):
    """열쇠 속 인증서의 SHA-256 지문(apksigner 가 보여 주는 값과 같음)."""
    import hashlib
    der = OUT / "cert.der"
    run(JDK / "bin" / "keytool.exe", "-exportcert", "-keystore", ks, "-storepass:env", "PIYAK_KS_PASS", "-alias", "piyak", "-file", der)
    return hashlib.sha256(der.read_bytes()).hexdigest()


def keystore():
    """서명 열쇠를 찾아 지문까지 맞는지 본다. 없거나 다르면 새로 만들지 않고 멈춘다."""
    if NEW_KEY:
        ks = HERE / "piyak.keystore"
        if ks.exists():
            sys.exit(f"이미 열쇠가 있어요: {ks}\n새로 만들려면 이 파일을 다른 이름으로 옮긴 뒤 다시 하세요.")
        run(JDK / "bin" / "keytool.exe", "-genkeypair", "-keystore", ks, "-storepass:env", "PIYAK_KS_PASS", "-keypass:env", "PIYAK_KS_PASS",
            "-alias", "piyak", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-dname", "CN=Piyak Memo, O=Piyak, C=KR")
        print("새 열쇠를 만들었어요. build_apk.py 의 KEY_SHA256 을 이 값으로 바꾸세요:", key_sha256(ks))
        return ks
    ks = next((p for p in KEY_PLACES if p.exists()), None)
    if ks is None:
        sys.exit("서명 열쇠가 없어요. 새로 만들지 않고 멈춥니다.\n"
                 "다른 PC 의 열쇠(piyak.keystore)를 USB·개인 클라우드로 가져와 아래 중 한 곳에 두세요:\n  "
                 + "\n  ".join(str(p) for p in KEY_PLACES))
    fp = key_sha256(ks)
    if fp != KEY_SHA256:
        sys.exit(f"이 열쇠는 정해 둔 열쇠가 아니에요: {ks}\n  지문 {fp}\n  정한 열쇠 {KEY_SHA256}\n"
                 "이 열쇠로 만든 apk 는 휴대폰 앱 위에 덮어 설치되지 않아요. 정한 열쇠를 가져와 바꿔 두세요.")
    print("서명 열쇠:", ks, "(지문 확인됨)")
    return ks


def run(*args):
    r = subprocess.run([str(a) for a in args], env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        sys.exit(f"실패: {args[0]}")
    return r


def prepare():
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in ("res", "assets", "gen", "obj", "dex"):
        (OUT / d).mkdir(parents=True)
    shutil.copytree(HERE / "res", OUT / "res", dirs_exist_ok=True)
    shutil.copytree(WEB, OUT / "assets" / "web", ignore=shutil.ignore_patterns("sw.js", "room.webp"))
    icon = Image.open(WEB / "icons" / "icon-512.png")
    for name, size in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
        d = OUT / "res" / f"mipmap-{name}"
        d.mkdir(exist_ok=True)
        icon.resize((size, size), Image.NEAREST).save(d / "ic_launcher.png")
    stat = Image.new("RGBA", (24 * 3, 24 * 3), (0, 0, 0, 0))     # 알림 줄 작은 아이콘(흰 병아리 모양)
    sys.path.insert(0, str(HERE.parent / "bird"))
    import sprite
    rows = sprite.frames()["perch"][0]
    for yy, r in enumerate(rows[:28]):
        for xx, ch in enumerate(r):
            if ch != ".":
                stat.paste((255, 255, 255, 255), (6 + xx * 2, 10 + yy * 2, 6 + xx * 2 + 2, 10 + yy * 2 + 2))
    (OUT / "res" / "drawable-nodpi").mkdir(exist_ok=True)
    stat.save(OUT / "res" / "drawable-nodpi" / "ic_stat.png")
    prev = OUT / "res" / "drawable-nodpi"
    prev.mkdir(exist_ok=True)
    shutil.copy(HERE.parent / "bird" / "render" / "note3.png", prev / "widget_preview.png")
    shutil.copy(HERE / "AndroidManifest.xml", OUT / "AndroidManifest.xml")
    if NO_POLICE:                                    # 웹앱 그림에서 경찰 병아리 빼기(web/ 원본은 그대로)
        import export_web
        (OUT / "assets" / "web" / "sprites.js").write_text(export_web.sprites_js(), encoding="utf-8")


def build():
    prepare()
    run(BT / "aapt2.exe", "compile", "--dir", OUT / "res", "-o", OUT / "res.zip")
    run(BT / "aapt2.exe", "link", "-o", OUT / "base.apk", "-I", ANDROID_JAR, "--manifest", OUT / "AndroidManifest.xml",
        "-A", OUT / "assets", "--java", OUT / "gen", "--min-sdk-version", "26", "--target-sdk-version", "34",
        "--auto-add-overlay", OUT / "res.zip")
    srcs = [str(p) for p in (HERE / "src").rglob("*.java")] + [str(p) for p in (OUT / "gen").rglob("*.java")]
    run(JDK / "bin" / "javac.exe", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-nowarn",
        "-bootclasspath", f"{ANDROID_JAR}{os.pathsep}{BT / 'core-lambda-stubs.jar'}", "-d", OUT / "obj", *srcs)
    classes = [str(p) for p in (OUT / "obj").rglob("*.class")]
    run(BT / "d8.bat", "--min-api", "26", "--lib", ANDROID_JAR, "--output", OUT / "dex", *classes)
    with zipfile.ZipFile(OUT / "base.apk", "a", zipfile.ZIP_DEFLATED) as z:
        z.write(OUT / "dex" / "classes.dex", "classes.dex")
    run(BT / "zipalign.exe", "-p", "-f", "4", OUT / "base.apk", OUT / "aligned.apk")
    ks = keystore()
    DIST.mkdir(exist_ok=True)
    signed = OUT / "signed.apk"
    run(BT / "apksigner.bat", "sign", "--ks", ks, "--ks-pass", "env:PIYAK_KS_PASS", "--ks-key-alias", "piyak",
        "--out", signed, OUT / "aligned.apk")
    run(BT / "apksigner.bat", "verify", signed)
    apk = DIST / ("삐약메모" + ("_경찰없음" if NO_POLICE else "") + ".apk")
    shutil.copy(signed, apk)
    if (OUT / "signed.apk.idsig").exists():
        shutil.copy(OUT / "signed.apk.idsig", apk.with_name(apk.name + ".idsig"))
    print("ok", apk, round(apk.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    build()
