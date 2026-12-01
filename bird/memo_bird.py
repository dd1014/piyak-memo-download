"""삐약메모 — 노란 병아리가 바탕화면을 날아다니고, 아이콘·쪽지 위에 앉고, 휘파람을 부는 포스트잇 메모장.

- 새: 여기저기 날기 · 작업표시줄 위 걷기 · 바탕화면 아이콘/쪽지 위에 앉기 · 휘파람(♪)
- 쪽지: 새를 두 번 누르면 새가 쪽지를 물고 날아와 빈자리에 붙인다 → 바로 글쓰기
- 쪽지는 글·위치·크기가 바뀔 때마다 저절로 저장(고른 저장 폴더의 memos.json · 처음 실행 때 고르고 설정에서 바꿈)
- 새 한 번 누르기 = 휘파람 · 두 번 = 새 쪽지 · 끌기 = 옮기기 · 오른쪽 = 메뉴

점검: python memo_bird.py --render <폴더>   그림만 PNG 로 저장
      python memo_bird.py --selftest         보이지 않게 띄워 쪽지 만들기·저장을 돌려 보고 끝
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import filedialog, messagebox

import guide
import hotkey
import notelogic
import icons
import paper
import sprite

APP = "삐약메모"
BG = "#ff00fe"                    # 투명으로 뺄 색
TICK = 40                         # ms
DOZE_AFTER = 15000 // TICK        # 「가만히 있기」 15초 뒤 그 자리에서 졸기
SCALES = (("아주 작게", 1), ("작게", 2), ("보통", 3), ("크게", 4))     # 병아리 크기(칸 하나 = 몇 픽셀)
STORE = os.environ.get("PIYAK_STORE") == "1"    # Microsoft Store 판(MSIX): 설치 · 제거 · 자동 실행을 윈도우가 맡음
DATA_DIR = Path(os.environ.get("PIYAK_DATA") or Path(os.environ.get("APPDATA", str(Path.home()))) / APP)
DATA = DATA_DIR / "memos.json"
CONFIG = Path(os.environ.get("APPDATA", str(Path.home()))) / APP / "config.json"   # 저장 폴더가 어디인지 적어 두는 곳


def read_config() -> dict:
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_config(**kw):
    if os.environ.get("PIYAK_DATA"):                   # 시험 중엔 진짜 설정을 건드리지 않음
        return
    cfg = read_config()
    cfg.update(kw)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")


def current_data_dir() -> Path:
    """쪽지 저장 폴더: 시험용 환경 변수 > 사용자가 고른 폴더 > 기본(%APPDATA%\\삐약메모)."""
    if os.environ.get("PIYAK_DATA"):
        return Path(os.environ["PIYAK_DATA"])
    d = read_config().get("data_dir")
    return Path(d) if d else DATA_DIR


def writable(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        t = folder / ".piyak_write_test"
        t.write_text("ok", encoding="utf-8")
        t.unlink()
        return True
    except OSError:
        return False

GAP = 8                                   # 줄 사이 띄움(px)
NOTE_W, NOTE_H = 260, 340
MIN_W, MIN_H = 230, 220
SAVE_ICON = [   # 디스켓
    "KKKKKKKKK.",
    "KBCCCkCBBK",
    "KBCCCkCBBK",
    "KBBBBBBBBK",
    "KBWWWWWWBK",
    "KBWKKKKWBK",
    "KBWWWWWWBK",
    "KBWKKKKWBK",
    "KBWWWWWWBK",
    "KKKKKKKKKK",
]
OPEN_ICON = [   # 폴더(불러오기)
    "..........",
    "KKKK......",
    "KFFFK.....",
    "KFFFFKKKKK",
    "KFFFFFFFFK",
    "KfffffffFK",
    "KFFFFFFFFK",
    "KFFFFFFFFK",
    "KKKKKKKKKK",
    "..........",
]
SAVED_ICON = [   # 저장됨 ✓
    "..........",
    "........GG",
    ".......GGG",
    "......GGG.",
    "GG...GGG..",
    "GGG.GGG...",
    ".GGGGG....",
    "..GGG.....",
    "...G......",
    "..........",
]
ICON_PAL = {"K": "#c0793a", "B": "#ff9c9c", "C": "#fff3d6", "k": "#c0793a", "W": "#ffffff", "G": "#3faa55", "F": "#ffc94d", "f": "#f0a830"}
MUSIC_COLORS = ["#ff8fb1", "#7cc4ff", "#7be0a6", "#c9a0ff", "#ffb35c"]
VERSION = "3.2.3"
FLY_LEVELS = (("적게", 0), ("보통", 1), ("많게", 2))   # 날아다니는 정도(휴대폰판과 같은 세 단계)
FLY_TAKE = (0.05, 0.12, 0.24)                      # 바닥에서 쉬다가 날아오를 확률
FLY_HOPS = (1, 2, 3)                               # 한 번 날면 하늘을 몇 곳까지 들르나
FLY_SPEED = (6, 8, 11)                             # 놀러 다닐 때 한 틱에 몇 px
PERCH_STAY = (1.8, 1.0, 0.6)                       # 아이콘·쪽지 위에 앉아 있는 시간 배율
HIDE_CHOICES = (("5분", 5), ("30분", 30), ("3시간", 180), ("자정까지", -1))
HEART = [".H.H.", "HHHHH", "HHHHH", ".HHH.", "..H.."]
HEART_COLORS = ["#ff8fb1", "#ff6f9c", "#ffb3c9"]
SET_BG, CARD, LINE, SOFT = "#f4efe2", "#fffaf0", "#f1e2b8", "#9a8f78"   # 설정 창(휴대폰 설정 화면과 같은 색)


# ---------------------------------------------------------------- 화면 도우미
def dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def work_area():
    """작업표시줄을 뺀 주 모니터 영역(새가 걷는 바닥)."""
    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
    r = RECT()
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
        return r.l, r.t, r.r, r.b
    except Exception:
        return 0, 0, 1280, 720


def virtual_screen():
    """모니터 전체를 합친 영역(새가 날아다니는 하늘)."""
    g = ctypes.windll.user32.GetSystemMetrics
    x, y, w, h = g(76), g(77), g(78), g(79)
    return (x, y, x + w, y + h) if w > 0 else work_area()


BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "whale.exe", "opera.exe", "brave.exe",
            "iexplore.exe", "vivaldi.exe", "arc.exe"}


def browser_in_front() -> bool:
    """지금 맨 앞 창이 웹 브라우저인가."""
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    try:
        hwnd = u.GetForegroundWindow()
        pid = ctypes.c_ulong()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = k.OpenProcess(0x1000, False, pid.value)
        if not h:
            return False
        try:
            buf = ctypes.create_unicode_buffer(520)
            n = ctypes.c_ulong(520)
            ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
        finally:
            k.CloseHandle(h)
        return bool(ok) and Path(buf.value).name.lower() in BROWSERS
    except Exception:
        return False


def single_instance() -> bool:
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\PiyakMemo")
    return ctypes.windll.kernel32.GetLastError() != 183


def pixel_image(rows, scale, pal, flip=False, bg=BG):
    img = tk.PhotoImage(width=len(rows[0]) * scale, height=len(rows) * scale)
    for y, r in enumerate(rows):
        r = r[::-1] if flip else r
        line = "{" + " ".join(c for ch in r for c in [pal.get(ch, bg)] * scale) + "}"
        for k in range(scale):
            img.put(line, to=(0, y * scale + k))
    return img


def ease(t):
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- 설치·제거(사용자 폴더, 관리자 권한 불필요)
INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / APP
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def exe_path() -> Path:
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()


def installed() -> bool:
    return exe_path().parent == INSTALL_DIR


def shell_folder(csidl, fallback):
    try:
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
        return Path(buf.value)
    except Exception:
        return fallback


def shortcut_paths():
    return [shell_folder(0x10, Path.home() / "Desktop") / f"{APP}.lnk",                  # 바탕화면
            shell_folder(0x02, Path.home()) / f"{APP}.lnk"]                              # 시작 메뉴


def make_shortcuts(target: Path, links):
    """바로가기 여러 개를 PowerShell 한 번에(한 번 켤 때마다 약 1초라서)."""
    ps = "$w=New-Object -ComObject WScript.Shell;" + "".join(
        f"$s=$w.CreateShortcut('{link}');"
        f"$s.TargetPath='{target}';$s.WorkingDirectory='{target.parent}';$s.IconLocation='{target},0';$s.Save();"
        for link in links)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000, check=False)


def set_autorun(on: bool):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{INSTALL_DIR / (APP + ".exe")}"')
        else:
            try:
                winreg.DeleteValue(k, APP)
            except FileNotFoundError:
                pass


def autorun_on() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP)
            return True
    except OSError:
        return False


def install(root=None) -> bool:
    """exe 를 사용자 폴더로 복사 → 설치본을 바로 실행 → (켜지는 동안) 바로가기 · 켤 때 자동 실행.
    바로가기(PowerShell)를 먼저 만들고 켜면 [예] 뒤 몇 초 동안 아무것도 안 보여서, 켜기를 앞으로 당겼다."""
    INSTALL_DIR.mkdir(parents=True, exist_ok=True)
    target = INSTALL_DIR / f"{APP}.exe"
    try:
        shutil.copy2(exe_path(), target)
    except PermissionError:                     # 옛 판이 켜져 있으면 끄고 다시(쪽지는 이미 저절로 저장돼 있음)
        ps = f"Get-Process | Where-Object {{ $_.Path -eq '{target}' }} | Stop-Process -Force"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000, check=False)
        time.sleep(1.5)
        try:
            shutil.copy2(exe_path(), target)
        except PermissionError:
            messagebox.showwarning(APP, f"{APP}가 이미 켜져 있어요.\n\n새를 오른쪽 클릭해 「끄기」 한 뒤 다시 실행해 주세요.")
            return False
    started = time.time()
    launch_installed(target)
    splash = install_splash(root)
    make_shortcuts(target, shortcut_paths())
    set_autorun(True)
    if splash is not None:                      # 안내는 새 앱이 켜질 만큼(약 4초)만 보여 주고 닫음
        while time.time() - started < 4.0:
            splash.update()
            time.sleep(0.05)
        splash.destroy()
    return True


def install_splash(root):
    """[예] 를 누른 뒤 삐약이가 나올 때까지 아무것도 안 보이지 않게 띄우는 작은 안내."""
    if root is None:
        return None
    try:
        s = tk.Toplevel(root)
        s.overrideredirect(True)
        s.attributes("-topmost", True)
        s.config(bg=paper.OUTER)
        box = tk.Frame(s, bg=paper.PAPER)
        box.pack(padx=3, pady=3)
        tk.Label(box, text="설치했어요!\n삐약이가 곧 나와요", bg=paper.PAPER, fg=paper.INK,
                 font=("맑은 고딕", 12, "bold"), padx=28, pady=16, justify="center").pack()
        s.update_idletasks()
        sw, sh = s.winfo_screenwidth(), s.winfo_screenheight()
        s.geometry(f"+{(sw - s.winfo_reqwidth()) // 2}+{(sh - s.winfo_reqheight()) // 2}")
        s.update()
        return s
    except tk.TclError:
        return None


def launch_installed(target: Path):
    """설치한 앱을 바로 켠다. PyInstaller 설명서대로 PYINSTALLER_RESET_ENVIRONMENT=1 을 줘서
    설치 파일과 상관없는 새 앱으로 시작하게(설치 파일이 곧 끝나도 영향 없게)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI_") and k != "_MEIPASS2"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen([str(target)], cwd=str(INSTALL_DIR), env=env, close_fds=True)


def uninstall():
    """프로그램·바로가기·자동 실행만 지운다. 쪽지(저장 폴더)와 설정은 남겨 둔다."""
    set_autorun(False)
    for link in shortcut_paths():
        try:
            link.unlink()
        except FileNotFoundError:
            pass
    subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 3 >nul & rmdir /s /q "{INSTALL_DIR}"',
                     shell=True, creationflags=0x08000000)


# ---------------------------------------------------------------- 저장
class Store:
    def __init__(self, root, folder: Path):
        self.root = root
        self.job = None
        self.notes: list[Note] = []
        self.load(folder)

    def load(self, folder: Path):
        self.dir = Path(folder)
        self.file = self.dir / "memos.json"
        self.data = {"notes": [], "bird_scale": 2}
        if self.file.exists():
            try:
                self.data = json.loads(self.file.read_text(encoding="utf-8"))
                (self.dir / "memos.bak.json").write_text(self.file.read_text(encoding="utf-8"), encoding="utf-8")
            except Exception:
                self.file.rename(self.dir / f"memos.broken-{time.strftime('%Y%m%d-%H%M%S')}.json")
        self.data.setdefault("notes", [])
        self.data.pop("scale", None)            # 옛 크기 값(3)은 버리고 작은 크기로
        self.data.setdefault("bird_scale", 2)
        self.data.setdefault("saves", [])                # 저장 목록(저장 단추를 누를 때마다 기록)

    def later(self):
        if self.job:
            self.root.after_cancel(self.job)
        self.job = self.root.after(400, self.save)

    def save(self):
        self.job = None
        self.data["notes"] = [n.dump() for n in self.notes]
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.file)


# ---------------------------------------------------------------- 쪽지
class Note:
    """크림색 줄노트 쪽지. 종이 그림(paper.py) 위에 글 칸을 얹는다.

    왼쪽 위 = 저장 단추(Ctrl+S 도 같음) · 오른쪽 위 = + 새 쪽지 · — 접기 · ✕ 지우기
    빈 종이를 끌면 옮기기 · 위쪽을 두 번 누르면 접기 · 오른쪽 아래 손잡이 = 크기 조절
    """

    def __init__(self, app: "App", d: dict, hidden=False):
        self.app = app
        self.id = d.get("id") or uuid.uuid4().hex[:12]
        self.created = d.get("created") or time.strftime("%Y-%m-%d %H:%M")
        self.x, self.y = int(d.get("x", 100)), int(d.get("y", 100))
        self.w, self.h = max(MIN_W, int(d.get("w", NOTE_W))), max(MIN_H, int(d.get("h", NOTE_H)))
        self.collapsed = bool(d.get("collapsed", False))
        self.path = d.get("path") or None               # 이어진 .txt 파일(파일로 저장·불러오기 한 쪽지)
        self.color = d.get("color") if d.get("color") in paper.COLORS else "cream"     # 쪽지 색
        self.dday = d.get("dday") if notelogic.parse_ymd(d.get("dday")) else None      # 디데이 "YYYY-MM-DD"
        bg = self.th["paper"]
        self.press = None
        self.mode = None
        self.ghost = None                                           # 크기를 바꾸는 동안 마우스를 따라가는 테두리선 창
        self.win = w = tk.Toplevel(app.root)
        w.overrideredirect(True)
        w.config(bg=bg)
        if app.test:
            w.attributes("-alpha", 0.0)
        if hidden:
            w.withdraw()
        self.canvas = c = tk.Canvas(w, bg=bg, highlightthickness=0, bd=0)
        c.pack(fill="both", expand=True)
        self.body = tk.Frame(c, bg=bg)                              # 글 칸(줄은 이 안에 긋는다)
        self.text = tk.Text(self.body, bg=bg, fg=paper.INK, insertbackground=paper.INK, relief="flat",
                            bd=0, wrap="word", font=app.note_font(), undo=True, padx=4, pady=2,
                            highlightthickness=0, spacing1=0, spacing2=GAP, spacing3=GAP, exportselection=False,
                            yscrollcommand=lambda *a: self.rules_later())
        self.typing = None                                          # 서식 막대에서 골라 둔 「이제부터 칠 글」 서식
        self.padded = False                                         # 글 아래 빈 줄을 눌러 덧붙인 줄바꿈이 있음(안 쓰면 다시 뗌)
        self.fmt_job = None
        self.text.insert("1.0", d.get("text", ""))
        self.text.mark_set("typed_from", "1.0")
        self.text.mark_gravity("typed_from", "left")
        self.text.edit_modified(False)
        self.text.edit_reset()
        self.text.pack(fill="both", expand=True)
        self.body_item = c.create_window(0, 0, window=self.body, anchor="nw")
        self.rules: list[tk.Frame] = []
        self.rule_at: list = []                                     # 노란 줄마다 놓인 y(None = 숨김)
        self.rules_job = None
        self.draw_job = None
        c.bind("<Configure>", lambda e: self.draw_later())
        self.body.bind("<Configure>", lambda e: self.rules_later())
        c.bind("<ButtonPress-1>", self.on_press)
        c.bind("<B1-Motion>", self.on_motion)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Double-Button-1>", self.on_double)
        c.bind("<Motion>", self.on_hover)
        c.bind("<Button-3>", self.on_menu)
        self.text.bind("<Button-3>", self.on_menu)
        self.text.bind("<<Modified>>", self.on_edit)
        self.text.bind("<Control-s>", self.save_now)
        self.text.bind("<Control-S>", self.save_now)                 # Caps Lock 켜진 Ctrl+S
        self.text.bind("<Control-Shift-S>", lambda e: self.save_file() or "break")
        self.text.bind("<Control-Shift-s>", lambda e: self.save_file() or "break")
        self.text.bind("<Control-p>", lambda e: self.app.new_note(immediate=True) and "break")
        self.text.bind("<Control-o>", lambda e: self.app.load_file() or "break")
        self.text.bind("<Control-O>", lambda e: self.app.load_file() or "break")
        self.text.bind("<Button-1>", self.focus, add="+")
        self.text.bind("<Return>", self.on_return)                  # 체크리스트: ☐ 줄에서 엔터 → 다음 줄에도 ☐
        self.text.bind("<KP_Enter>", self.on_return)
        self.text.bind("<BackSpace>", lambda e: self.win.after_idle(self.after_backspace))
        self.text.bind("<ButtonPress-1>", self.on_text_press, add="+")
        after_tag = f"PiyakAfter{id(self)}"                         # Tk 기본 동작(Text) 다음에 도는 묶음
        self.text.bindtags((str(self.text), "Text", after_tag, str(self.win), "all"))
        self.text.bind_class(after_tag, "<ButtonPress-1>", self.after_press)
        self.text.bind("<ButtonRelease-1>", lambda e: self.win.after_idle(self.after_click))
        self.text.bind("<FocusOut>", lambda e: self.win.after(50, self.unpad_if_away), add="+")
        self.text.bind("<Key>", self.on_key, add="+")               # 서식: 글자를 친 뒤 입힘
        self.text.bind("<KeyRelease>", self.on_keyup)
        self.text.bind("<<Selection>>", lambda e: self.update_toolbar())
        for k, fn in (("b", lambda: self.toggle_fmt("b")), ("i", lambda: self.toggle_fmt("i")),
                      ("u", lambda: self.toggle_fmt("u"))):         # Ctrl+B 굵게 · Ctrl+I 기울임 · Ctrl+U 밑줄
            for key in (k, k.upper()):
                self.text.bind(f"<Control-{key}>", lambda e, fn=fn: (fn(), "break")[1])
        self.text.bind("<Control-bracketright>", lambda e: (self.step_fmt(1), "break")[1])    # Ctrl+] 글자 크게
        self.text.bind("<Control-bracketleft>", lambda e: (self.step_fmt(-1), "break")[1])    # Ctrl+[ 글자 작게
        self.text.bind("<Control-backslash>", lambda e: (self.clear_format(), "break")[1])    # Ctrl+역슬래시 서식 지우기
        for key in ("h", "H"):                                       # Ctrl+H 형광펜(Tk 기본의 Ctrl+H=지우기는 막음)
            self.text.bind(f"<Control-{key}>", lambda e: (self.toggle_highlight(), "break")[1])
        self.style_title()
        self.load_fmt(d.get("fmt"))
        self.apply()

    @property
    def th(self):
        return paper.theme(self.color)

    # --- 제목(첫 줄 굵게) · 체크리스트(☐ ☑)
    def style_title(self):
        f = self.app.note_font()
        self.text.tag_configure("title", font=(f[0], f[1], "bold"))
        self.text.tag_remove("title", "1.0", "end")
        self.text.tag_add("title", "1.0", "1.end")

    # --- 글자 서식(굵게 · 기울임 · 밑줄 · 크기 · 색) — 글 칸의 태그로 입힌다.
    #     글꼴은 한 태그에 모아야 해서 「굵게·기울임·크기」는 묶음 태그(fmt:굵게:기울임:크기차이) 하나, 밑줄·색은 따로.
    def tag_font(self, b, i, z):
        f = self.app.note_font()
        return (f[0], max(6, f[1] + z), *(["bold"] if b else []), *(["italic"] if i else []))

    def ensure_tag(self, name) -> bool:
        """서식 태그 이름 → 글 칸에 만들어 둔다. 알 수 없는 이름이면 False."""
        t = self.text
        p = notelogic.parse_font_tag(name)
        if p:
            t.tag_configure(name, font=self.tag_font(*p))
        elif name == "fmt:u":
            t.tag_configure(name, underline=True)
        elif isinstance(name, str) and re.fullmatch(r"fmt:c#[0-9a-fA-F]{6}", name):
            t.tag_configure(name, foreground=name[5:])
        elif isinstance(name, str) and re.fullmatch(r"fmt:h#[0-9a-fA-F]{6}", name):
            t.tag_configure(name, background=name[5:])
            t.tag_lower(name)                         # 고른 글(sel) 바탕색이 형광펜에 가려지지 않게 맨 아래로
        else:
            return False
        return True

    def refresh_fmt(self):
        """글꼴·글자 크기 설정이 바뀌면 서식 태그의 글꼴도 다시."""
        for n in self.text.tag_names():
            if n.startswith("fmt:"):
                self.ensure_tag(n)

    def style_at(self, index):
        t = self.text
        st = notelogic.base_style(int(str(t.index(index)).split(".")[0]))
        for n in t.tag_names(index):
            p = notelogic.parse_font_tag(n)
            if p:
                st["b"], st["i"], st["z"] = p
            elif n == "fmt:u":
                st["u"] = True
            elif n.startswith("fmt:c#"):
                st["c"] = n[5:]
            elif n.startswith("fmt:h#"):
                st["h"] = n[5:]
        return st

    def context_before(self, index):
        """index 에 글자를 치면 이어받을 서식 = 바로 앞 글자의 서식(줄 맨 앞이면 서식 없음)."""
        row, col = (int(v) for v in str(self.text.index(index)).split("."))
        return self.style_at(f"{row}.{col - 1}") if col > 0 else notelogic.base_style(row)

    def current_style(self):
        """서식 막대에 보여 줄 서식: 고른 글의 첫 글자 · 아니면 이제 칠 글자의 서식."""
        if self.text.tag_ranges("sel"):
            return self.style_at("sel.first")
        return self.typing if self.typing is not None else self.context_before("insert")

    def apply_range(self, a, b, ch):
        """[a, b) 글에 서식 바꾸기. ch = 바꿀 것만 담은 {"b","i","z","u","c"} · 또는 "clear"(서식 지우기)."""
        t = self.text
        ra, ca = (int(v) for v in str(t.index(a)).split("."))
        rb, cb = (int(v) for v in str(t.index(b)).split("."))
        for row in range(ra, rb + 1):
            s = f"{row}.{ca if row == ra else 0}"
            e = f"{row}.{cb}" if row == rb else f"{row}.end"
            if t.compare(s, ">=", e):
                continue
            idx, start, cur = s, s, None             # 같은 서식이 이어지는 구간마다 한 번에 바꿈
            while t.compare(idx, "<", e):
                st = self.style_at(idx)
                if cur is None:
                    start, cur = idx, st
                elif st != cur:
                    self.set_run(row, start, idx, cur, ch)
                    start, cur = idx, st
                idx = t.index(f"{idx}+1c")
            if cur is not None:
                self.set_run(row, start, e, cur, ch)

    def set_run(self, row, s, e, old, ch):
        t = self.text
        new = notelogic.base_style(row) if ch == "clear" else {**old, **ch}
        for n in t.tag_names():
            if n.startswith("fmt:"):                  # 이 구간의 옛 서식을 모두 떼고 새로 입힘
                t.tag_remove(n, s, e)
        base = notelogic.base_style(row)
        names = []
        if (new["b"], new["i"], new["z"]) != (base["b"], base["i"], base["z"]):
            names.append(notelogic.font_tag(new["b"], new["i"], new["z"]))
        if new["u"]:
            names.append("fmt:u")
        if new["c"]:
            names.append("fmt:c" + new["c"])
        if new.get("h"):
            names.append("fmt:h" + new["h"])
        for n in names:
            self.ensure_tag(n)
            t.tag_add(n, s, e)

    def set_format(self, **ch):
        """서식 막대 · 단축키: 고른 글이 있으면 그 글에, 없으면 이제부터 칠 글에 입힌다."""
        if self.text.tag_ranges("sel"):
            self.apply_range("sel.first", "sel.last", ch)
            self.app.store.later()
        else:
            self.typing = {**self.current_style(), **ch}
        self.update_toolbar()
        self.focus()

    def toggle_fmt(self, kind):
        self.set_format(**{kind: not self.current_style()[kind]})

    def toggle_highlight(self):
        """형광펜: 칠해져 있으면 지우고, 아니면 마지막으로 고른 색으로 칠한다."""
        self.set_format(h=None if self.current_style().get("h") else self.hl_color)

    @property
    def hl_color(self):
        """형광펜 단추를 누르면 칠할 색 = 마지막으로 고른 색(모든 쪽지가 같이 쓰고 memos.json 에 저장)."""
        c = self.app.store.data.get("hl_color")
        return c if c in dict((v, k) for k, v in notelogic.HL_COLORS) else notelogic.HL_DEFAULT

    def set_highlight(self, color):
        if color and color != self.hl_color:
            self.app.store.data["hl_color"] = color
            self.app.store.later()
        self.set_format(h=color)

    def step_fmt(self, k):
        self.set_format(z=notelogic.step_size(self.current_style()["z"], k))

    def clear_format(self):
        if self.text.tag_ranges("sel"):
            self.apply_range("sel.first", "sel.last", "clear")
            self.app.store.later()
        else:
            self.typing = notelogic.base_style(self.cursor()[0])
        self.update_toolbar()
        self.focus()

    NAV_KEYS = {"Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Escape", "Shift_L", "Shift_R",
                "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Num_Lock", "Delete", "BackSpace"}

    def on_key(self, e):
        """글자를 칠 자리를 기억해 두었다가 글자가 들어간 뒤에 서식을 입힌다(한글 입력 중에도 되게 글자를 가로채지 않음)."""
        if e.state & 0x4 or e.keysym in self.NAV_KEYS:
            return
        self.text.mark_set("typed_from", "insert")
        self.win.after_idle(self.apply_typed)

    def apply_typed(self):
        t = self.text
        if not t.winfo_exists() or not t.compare("typed_from", "<", "insert"):
            return
        want = self.typing if self.typing is not None else self.context_before("typed_from")
        if self.typing is None and want == notelogic.base_style(int(t.index("typed_from").split(".")[0])):
            return                                     # 서식 없는 글을 이어 쓰는 보통 때: 할 일 없음
        self.apply_range("typed_from", "insert", dict(want))

    def on_keyup(self, e):
        if e.keysym in self.NAV_KEYS and e.keysym not in ("Delete", "BackSpace"):
            self.typing = None                         # 커서를 옮기면 고른 「이제부터 칠 서식」은 그만
        self.update_toolbar()

    def on_text_press(self, e):
        self.unpad()                                   # 앞서 빈 줄 클릭으로 붙인 줄이 아직 비어 있으면 떼고 나서 커서를 놓음

    def after_press(self, e):
        """Tk 가 누른 자리에 커서를 놓은 바로 다음(같은 클릭 안, 화면을 다시 그리기 전)에 고친다.
        손을 뗀 뒤에 고치면 커서가 다른 줄에 잠깐 보였다가 돌아온다."""
        self.place_cursor(e.x, e.y)

    def place_cursor(self, x, y):
        if not self.pad_to(y):
            self.stay_on_row(x, y)

    def after_click(self):
        self.typing = None
        self.click_mark()
        self.update_toolbar()

    def stay_on_row(self, x, y):
        """줄 끝보다 오른쪽을 누르면 Tk 는 커서를 다음 줄 맨 앞에 놓는다 → 누른 그 줄 끝으로."""
        t = self.text
        if x is None or y is None or not t.winfo_exists() or t.tag_ranges("sel"):
            return
        at = t.index(f"@{x},{y}")
        if t.get(at) == "\n" and t.compare("insert", "==", f"{at}+1c"):
            t.mark_set("insert", at)

    def pad_to(self, y) -> bool:
        """글이 끝난 아래쪽 빈 줄을 누르면 그 줄까지 줄바꿈을 채워 바로 그 줄에 쓰게 한다."""
        t = self.text
        if not t.winfo_exists() or t.tag_ranges("sel"):
            return False
        info = t.dlineinfo("end-1c")                   # 마지막 글줄(화면에 안 보이면 아래쪽 빈 곳도 없음) — 배치는 dlineinfo 가 알아서 맞춤
        if not info:
            return False
        bottom = info[1] + info[3]
        if y < bottom:
            return False
        base = int(t.tk.call("font", "metrics", t.cget("font"), "-linespace")) + GAP
        rows = min(200, int((y - bottom) // base) + 1)
        t.edit_separator()
        t.mark_set("pad_from", "end-1c")
        t.mark_gravity("pad_from", "left")
        t.insert("end-1c", "\n" * rows)
        t.mark_set("insert", "end-1c")
        t.see("insert")
        self.padded = True
        return True

    def unpad_if_away(self):
        """클릭할 때 창이 포커스를 잠깐 주고받는 것은 무시하고, 정말 다른 곳으로 갔을 때만 뗀다."""
        try:
            if not self.text.winfo_exists() or self.text.focus_get() is self.text:
                return
        except (KeyError, tk.TclError):
            pass
        self.unpad()

    def unpad(self):
        """빈 줄 클릭으로 붙인 줄에 아무것도 안 썼으면 다시 뗀다."""
        if not self.padded:
            return
        self.padded = False
        t = self.text
        try:
            if t.winfo_exists() and t.compare("pad_from", "<", "end-1c") and not t.get("pad_from", "end-1c").strip("\n"):
                t.delete("pad_from", "end-1c")
        except tk.TclError:
            pass

    def load_fmt(self, fmt):
        """저장된 서식(이름 · 시작 · 끝 목록)을 글 칸에 입힌다. 옛 서식은 먼저 뗀다."""
        t = self.text
        for n in t.tag_names():
            if n.startswith("fmt:"):
                t.tag_remove(n, "1.0", "end")
        for item in fmt or []:
            try:
                name, a, b = item
                if self.ensure_tag(name):
                    t.tag_add(name, a, b)
            except (ValueError, TypeError, tk.TclError):
                continue

    def fmt_dump(self):
        t = self.text
        out = []
        for name in t.tag_names():
            if name.startswith("fmt:"):
                r = [str(x) for x in t.tag_ranges(name)]
                out += [[name, r[k], r[k + 1]] for k in range(0, len(r), 2)]
        return out

    # --- 서식 막대(쪽지 위쪽 줄 아래): B · I · U · 글자 색 · 글자 크기
    def update_toolbar(self):
        if not self.fmt_job:
            self.fmt_job = self.win.after_idle(self.draw_toolbar)

    def draw_toolbar(self):
        self.fmt_job = None
        c = self.canvas
        if not c.winfo_exists():
            return
        c.delete("fmtbar")
        if self.collapsed or not self.app.fmtbar_on():
            return
        th, st, y, F = self.th, self.current_style(), 53, "맑은 고딕"

        def box(x0, x1, tag, on):
            c.create_rectangle(x0, y - 11, x1, y + 11, fill=th["inner"] if on else th["paper"],
                               outline=th["outer"] if on else th["paper"], tags=("ui", "fmtbar", "btn", tag))
        for x, ch, tag, key, font in ((34, "B", "fb", "b", (F, 10, "bold")), (58, "I", "fi", "i", (F, 10, "italic")),
                                      (82, "U", "fu", "u", (F, 10, "underline"))):
            box(x - 11, x + 11, tag, st[key])
            c.create_text(x, y, text=ch, fill=th["btn"], font=font, tags=("ui", "fmtbar", "btn", tag))
        box(95, 119, "fc", False)                                      # 글자 색: A + 지금 색 막대
        c.create_text(107, y - 2, text="A", fill=th["btn"], font=(F, 10, "bold"), tags=("ui", "fmtbar", "btn", "fc"))
        c.create_rectangle(100, y + 6, 114, y + 9, fill=st["c"] or paper.INK, outline="", tags=("ui", "fmtbar", "btn", "fc"))
        hl = st.get("h")                                               # 형광펜: 형광 바탕 「가」 + 색 고르기 ▾
        box(122, 146, "fh", bool(hl))
        c.create_rectangle(127, y - 6, 141, y + 7, fill=hl or self.hl_color, outline="", tags=("ui", "fmtbar", "btn", "fh"))
        c.create_text(134, y, text="가", fill=th["btn"], font=(F, 9, "bold"), tags=("ui", "fmtbar", "btn", "fh"))
        box(146, 158, "fhm", False)
        c.create_text(152, y + 1, text="▾", fill=th["btn"], font=(F, 7), tags=("ui", "fmtbar", "btn", "fhm"))
        box(162, 220, "fz", False)                                     # 글자 크기
        size_name = {6: "더 크게"}.get(st["z"]) or notelogic.SIZE_NAMES.get(st["z"], f"{st['z']:+d}")   # 막대에서는 짧게
        c.create_text(191, y, text=size_name + " ▾", fill=th["btn"],
                      font=(F, 9, "bold"), tags=("ui", "fmtbar", "btn", "fz"))

    def color_menu(self, e):
        m = tk.Menu(self.win, tearoff=0)
        cur = self.current_style()["c"]
        for name, col in notelogic.FMT_COLORS:
            m.add_command(label=name + ("  ✓" if col == cur else ""), image=self.app.swatch(col), compound="left",
                          command=lambda c=col: self.set_format(c=c))
        m.tk_popup(e.x_root, e.y_root)

    def highlight_menu(self, e):
        m = tk.Menu(self.win, tearoff=0)
        cur = self.current_style().get("h")
        for name, col in notelogic.HL_COLORS:
            m.add_command(label=name + ("  ✓" if col == cur else ""), image=self.app.swatch(col), compound="left",
                          command=lambda c=col: self.set_highlight(c))
        m.add_separator()
        m.add_command(label="형광펜 지우기", command=lambda: self.set_highlight(None))
        m.tk_popup(e.x_root, e.y_root)

    def size_menu(self, e):
        m = tk.Menu(self.win, tearoff=0)
        cur, base = self.current_style()["z"], self.app.note_font()[1]
        for z in notelogic.SIZE_STEPS:
            m.add_command(label=f"{notelogic.SIZE_NAMES[z]}  ({base + z})" + ("  ✓" if z == cur else ""),
                          command=lambda z=z: self.set_format(z=z))
        m.tk_popup(e.x_root, e.y_root)

    def cursor(self):
        row, col = (int(v) for v in self.text.index("insert").split("."))
        return row, col

    def on_return(self, _e=None):
        """엔터: 휴대폰판과 같은 체크리스트 규칙(제목 줄은 그냥 줄바꿈). 할 일이 없으면 보통 엔터."""
        t = self.text
        if t.tag_ranges("sel"):
            return None
        row, col = self.cursor()
        act = notelogic.enter_action(t.get("1.0", "end-1c").split("\n"), row - 1, col)
        if act == "box_next":
            t.insert("insert", "\n" + notelogic.BOX)
        elif act == "box_remove":
            t.delete(f"{row}.0", f"{row}.end")
            t.mark_set("insert", f"{row}.0")
        else:
            return None
        t.see("insert")
        return "break"

    def after_backspace(self):
        """지우다가 ☐ 만 남으면 같이 지운다."""
        t = self.text
        if not t.winfo_exists() or t.tag_ranges("sel"):
            return
        row, col = self.cursor()
        if notelogic.lone_mark(t.get(f"{row}.0", f"{row}.end"), col):
            t.delete(f"{row}.0", f"{row}.end")

    def click_mark(self):
        """☐ 를 누르면 ☑ (한 번 더 누르면 ☐)."""
        t = self.text
        if not t.winfo_exists() or t.tag_ranges("sel"):
            return
        row, col = self.cursor()
        new = notelogic.flip_mark(t.get(f"{row}.0", f"{row}.end"), col)
        if new is not None:
            t.delete(f"{row}.0", f"{row}.1")
            t.insert(f"{row}.0", new[0])
            t.mark_set("insert", f"{row}.{col}")

    def toggle_boxes(self):
        """☑ 단추: 커서가 있는 줄(여러 줄 고르면 그 줄들)에 ☐ 를 붙이거나 뗀다. 제목 줄에 있으면 다음 줄에."""
        t = self.text
        if t.tag_ranges("sel"):
            r0 = int(t.index("sel.first").split(".")[0])
            last_row, last_col = (int(v) for v in t.index("sel.last").split("."))
            r1 = last_row - 1 if last_col == 0 and last_row > r0 else last_row
        else:
            r0 = r1 = self.cursor()[0]
        if r0 == 1:                                            # 제목 줄은 빼고, 제목뿐이면 아랫줄을 만들어서
            if r1 == 1:
                if int(t.index("end-1c").split(".")[0]) == 1:
                    t.insert("end", "\n")
                r1 = 2
            r0 = 2
        lines = [t.get(f"{r}.0", f"{r}.end") for r in range(r0, r1 + 1)]
        out = notelogic.toggle_lines(lines)
        t.tag_remove("sel", "1.0", "end")
        for r, (old, new) in enumerate(zip(lines, out), start=r0):
            if old == new:
                continue
            m = notelogic.MARK.match(old)
            if new == notelogic.BOX + old:                          # 글 서식이 남도록 ☐ 만 끼워 넣고 · 떼기
                t.insert(f"{r}.0", notelogic.BOX)
            elif m and new == old[m.end():]:
                t.delete(f"{r}.0", f"{r}.{m.end()}")
            else:
                t.delete(f"{r}.0", f"{r}.end")
                t.insert(f"{r}.0", new)
        t.mark_set("insert", f"{r1}.end")
        self.focus()

    def set_color(self, key):
        """쪽지 색 바꾸기 — 종이·글 칸·줄·단추를 새 색으로 다시 칠하고 저장."""
        self.color = key if key in paper.COLORS else "cream"
        bg = self.th["paper"]
        for wdg in (self.win, self.canvas, self.body, self.text):
            wdg.config(bg=bg)
        for r in self.rules:
            r.config(bg=self.th["rule"])
        self.draw()
        self.app.store.save()

    # --- 그리기
    def draw_later(self):
        if not self.draw_job:
            self.draw_job = self.win.after_idle(self.draw)

    # --- 크기 조절 테두리선: 쪽지를 다시 그리는 데 한 번에 수십 ms 라서(Tk) 끄는 동안 쪽지를 따라 늘리면 버벅인다.
    #     끄는 동안엔 가벼운 금색 테두리선 창만 마우스를 따라가고(한 번에 약 3ms), 손을 떼면 쪽지가 그 크기로 한 번에 바뀐다.
    def ghost_show(self):
        g = self.ghost = tk.Toplevel(self.app.root)
        g.overrideredirect(True)
        g.attributes("-topmost", True)
        g.attributes("-transparentcolor", BG)                # 안쪽은 비쳐 보이고 테두리 선만
        if self.app.test:
            g.attributes("-alpha", 0.0)
        g.cv = tk.Canvas(g, bg=BG, highlightthickness=0, bd=0)
        g.cv.pack(fill="both", expand=True)
        g.rect = g.cv.create_rectangle(0, 0, 0, 0, outline=self.th["outer"], width=3)
        self.ghost_move()

    def ghost_move(self):
        g = self.ghost
        w, h = int(self.w), paper.COLLAPSED_H if self.collapsed else int(self.h)
        g.geometry(f"{w}x{h}{int(self.x):+d}{int(self.y):+d}")
        g.cv.coords(g.rect, 2, 2, w - 2, h - 2)

    def ghost_hide(self):
        if self.ghost is not None:
            self.ghost.destroy()
            self.ghost = None

    def draw(self):
        self.draw_job = None
        c = self.canvas
        if not c.winfo_exists():
            return
        w, h = c.winfo_width(), c.winfo_height()
        dd = notelogic.dday_info(self.dday)
        paper.draw(c, w, h, self.collapsed, self.color, sun=not dd)      # 디데이가 있으면 해 자리에 표
        c.delete("ui")
        c.create_image(18, 14, image=self.app.icon("save", self.color), anchor="nw", tags=("ui", "btn", "save"))
        c.create_image(42, 14, image=self.app.icon("open", self.color), anchor="nw", tags=("ui", "btn", "open"))
        for i, (txt, tag) in enumerate((("✕", "del"), ("—", "fold"), ("+", "new"))):
            c.create_text(w - 22 - i * 20, 23, text=txt, fill=self.th["btn"], font=("맑은 고딕", 11, "bold"),
                          tags=("ui", "btn", tag))
        right = w - 78                                          # 접은 쪽지: 제목 글이 들어갈 수 있는 오른쪽 끝
        if dd:                                                  # 디데이 표: 펼치면 위쪽 가운데(해 자리), 접으면 + 단추 왼쪽
            label, cls = dd
            bgc, fgc = notelogic.DD_COLORS[cls]
            tid = c.create_text(0, 23, text=label, fill=fgc, font=("맑은 고딕", 9, "bold"), tags=("ui", "dd"))
            x0, _, x1, _ = c.bbox(tid)
            pw = (x1 - x0) + 16
            if self.collapsed and right - pw - 6 - 68 < 40:     # 좁게 접은 쪽지는 제목이 먼저(표는 펼치면 보임)
                c.delete(tid)
            else:
                cx = right - pw / 2 if self.collapsed else w / 2
                c.coords(tid, cx, 23)
                l, rr, r = cx - pw / 2, cx + pw / 2, 9
                c.create_oval(l, 14, l + 2 * r, 32, fill=bgc, outline=bgc, tags=("ui", "dd"))
                c.create_oval(rr - 2 * r, 14, rr, 32, fill=bgc, outline=bgc, tags=("ui", "dd"))
                c.create_rectangle(l + r, 14, rr - r, 32, fill=bgc, outline=bgc, tags=("ui", "dd"))
                c.tag_raise(tid)
                if self.collapsed:
                    right -= pw + 6
        if self.collapsed:
            first = notelogic.MARK.sub("", self.text.get("1.0", "1.end"), count=1).strip()
            room = max(4, int((right - 68) / 10))
            c.create_text(68, 23, text=first[:room] + ("…" if len(first) > room else ""), anchor="w",
                          fill=paper.INK, font=("맑은 고딕", 9, "bold"), tags="ui")
            c.itemconfigure(self.body_item, state="hidden")
        else:
            c.create_text(78, 23, text="☑", fill=self.th["btn"], font=("맑은 고딕", 12, "bold"),
                          tags=("ui", "btn", "check"))                # 체크박스 단추
            self.draw_toolbar()                                      # 서식 막대
            x, y, bw, bh = paper.text_box(w, h, self.app.fmtbar_on())
            c.coords(self.body_item, x, y)
            c.itemconfigure(self.body_item, state="normal", width=max(40, bw), height=max(20, bh))
        self.rules_later()

    def rules_later(self):
        if not self.rules_job:
            self.rules_job = self.win.after_idle(self.draw_rules)

    def draw_rules(self):
        """글 줄 바로 아래마다 가는 노란 줄. 스크롤·크기·글이 바뀌면 다시 긋는다.
        글자 크기를 줄마다 다르게 하면 줄 높이도 달라서, 보이는 글줄을 하나씩 따라가며 긋고 글 아래 빈 곳은 보통 높이로."""
        self.rules_job = None
        if not self.body.winfo_exists():
            return
        t = self.text
        base = int(t.tk.call("font", "metrics", t.cget("font"), "-linespace")) + GAP
        height = self.body.winfo_height()
        ys, idx, last = [], t.index("@0,0"), None
        for _ in range(400):
            info = t.dlineinfo(idx)
            if not info:
                break
            y = info[1] + info[3] - 1
            if y >= height - 1 or y == last:
                break
            ys.append(y)
            last = y
            nxt = t.index(f"{idx}+1displaylines")
            if nxt == idx:
                break
            idx = nxt
        y = (ys[-1] + base) if ys else 2 + base - 1
        while y < height - 1:
            ys.append(y)
            y += base
        n = 0
        at = self.rule_at                                    # 줄마다 지금 놓인 y(None = 숨김) — 자리가 같으면 건드리지 않음(빠르게)
        for y in ys:
            if n == len(self.rules):
                r = tk.Frame(self.body, bg=self.th["rule"], height=1)
                r.bind("<Button-1>", lambda e: self.click_rule(e))
                self.rules.append(r)
                at.append(None)
            if at[n] != int(y):
                self.rules[n].place(x=0, y=int(y), relwidth=1.0, height=1)
                if at[n] is None:
                    self.rules[n].lift()
                at[n] = int(y)
            n += 1
        for k in range(n, len(self.rules)):
            if at[k] is not None:
                self.rules[k].place_forget()
                at[k] = None

    def click_rule(self, e):
        """1px 노란 줄 위를 눌러도 글 칸을 누른 것처럼(빈 줄이면 그 줄에서 쓰기)."""
        self.focus()
        t = self.text
        self.unpad()
        x, y = e.x_root - t.winfo_rootx(), e.y_root - t.winfo_rooty()
        t.mark_set("insert", t.index(f"@{x},{y}"))
        t.tag_remove("sel", "1.0", "end")
        self.place_cursor(x, y)
        self.after_click()

    # --- 저장용
    def dump(self):
        return {"id": self.id, "x": self.x, "y": self.y, "w": self.w, "h": self.h, "collapsed": self.collapsed,
                "text": self.text.get("1.0", "end-1c"), "created": self.created, "path": self.path,
                "color": self.color, "dday": self.dday, "fmt": self.fmt_dump(), "updated": time.strftime("%Y-%m-%d %H:%M")}

    def rect(self):
        return self.x, self.y, self.x + self.w, self.y + (paper.COLLAPSED_H if self.collapsed else self.h)

    def apply(self, rect=None):
        x, y, w, h = rect or (self.x, self.y, self.w, paper.COLLAPSED_H if self.collapsed else self.h)
        self.win.geometry(f"{int(w)}x{int(h)}{int(x):+d}{int(y):+d}")
        if self.press is None or self.mode != "paper":           # 끌어서 옮기기만 할 땐 다시 그릴 것이 없음
            self.draw_later()

    def focus(self, _e=None):
        self.app.last_note = self
        self.win.focus_force()
        self.text.focus_set()

    # --- 마우스
    def hit(self, e):
        tags = self.canvas.gettags("current")
        if "btn" in tags:
            return next(t for t in tags if t not in ("ui", "btn", "current", "fmtbar"))     # 서식 막대 단추: fb fi fu fc fh fhm fz
        if "dd" in tags:                                        # 디데이 표 → 날짜 바꾸기
            return "dday"
        return self.edge_at(e.x, e.y) or "paper"

    EDGE, CORNER = 8, 20                                 # 테두리 몇 px 안을 잡으면 크기 조절 · 모서리로 치는 길이

    def edge_at(self, x, y):
        """쪽지 테두리 위치 → 크기 조절 방향 "rs:" + 위/아래(t·b) + 왼/오른(l·r). 테두리가 아니면 None.
        접힌 쪽지는 높이가 정해져 있어서 왼쪽 · 오른쪽만. 오른쪽 아래 손잡이 그림 자리(28px)는 예전처럼 모서리."""
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        E, C = self.EDGE, self.CORNER
        if self.collapsed:
            return "rs:l" if x < E else "rs:r" if x >= w - E else None
        if x > w - 28 and y > h - 28:
            return "rs:br"
        near_l, near_r, near_t, near_b = x < E, x >= w - E, y < E, y >= h - E
        if not (near_l or near_r or near_t or near_b):
            return None
        v = "t" if (near_t or ((near_l or near_r) and y < C)) else "b" if (near_b or ((near_l or near_r) and y >= h - C)) else ""
        s = "l" if (near_l or ((near_t or near_b) and x < C)) else "r" if (near_r or ((near_t or near_b) and x >= w - C)) else ""
        return "rs:" + v + s

    RESIZE_CURSOR = {"rs:l": "size_we", "rs:r": "size_we", "rs:t": "size_ns", "rs:b": "size_ns",
                     "rs:tl": "size_nw_se", "rs:br": "size_nw_se", "rs:tr": "size_ne_sw", "rs:bl": "size_ne_sw"}

    def on_hover(self, e):
        what = self.hit(e)
        self.canvas.config(cursor=self.RESIZE_CURSOR.get(what) or {"paper": "fleur"}.get(what, "hand2"))
        for item in self.canvas.find_withtag("btn"):
            if self.canvas.type(item) == "text":
                hot = what in self.canvas.gettags(item)
                self.canvas.itemconfigure(item, fill=self.th["hot"] if hot else self.th["btn"])

    def on_press(self, e):
        self.app.last_note = self
        self.mode = self.hit(e)
        self.press = (e.x_root, e.y_root, self.x, self.y, self.w, self.h)
        self.win.lift()
        if self.mode.startswith("rs:"):
            self.ghost_show()

    def on_motion(self, e):
        if not self.press:
            return
        px, py, x, y, w, h = self.press
        if self.mode == "paper":
            self.x, self.y = x + e.x_root - px, y + e.y_root - py
            self.apply()
        elif self.mode and self.mode.startswith("rs:"):          # 테두리 · 모서리를 잡고 크기 조절(왼쪽 · 위는 반대쪽이 그대로 있게)
            dx, dy, side = e.x_root - px, e.y_root - py, self.mode[3:]
            if "r" in side:
                self.w = max(MIN_W, w + dx)
            if "l" in side:
                self.w = max(MIN_W, w - dx)
                self.x = x + w - self.w
            if "b" in side:
                self.h = max(MIN_H, h + dy)
            if "t" in side:
                self.h = max(MIN_H, h - dy)
                self.y = y + h - self.h
            if self.ghost is not None:                           # 끄는 동안엔 테두리선만 따라감(쪽지는 손을 뗄 때 한 번에)
                self.ghost_move()
            else:
                self.apply()

    def on_release(self, e):
        mode, self.press = self.mode, None
        if self.ghost is not None:
            self.ghost_hide()
            self.apply()
        if mode == "paper" or (mode or "").startswith("rs:"):
            self.app.store.later()
        elif mode == "open":
            self.app.load_file()
        elif mode == "save":
            self.save_now()
        elif mode == "fold":
            self.toggle()
        elif mode == "del":
            self.delete()
        elif mode == "new":
            self.app.new_note()
        elif mode == "check":
            self.toggle_boxes()
        elif mode == "dday":
            self.app.open_dday(self)
        elif mode in ("fb", "fi", "fu"):
            self.toggle_fmt(mode[1])
        elif mode == "fc":
            self.color_menu(e)
        elif mode == "fz":
            self.size_menu(e)
        elif mode == "fh":
            self.toggle_highlight()
        elif mode == "fhm":
            self.highlight_menu(e)

    def on_menu(self, e):
        m = tk.Menu(self.win, tearoff=0)
        m.add_command(label="설정", command=self.app.open_settings)
        m.add_separator()
        m.add_command(label="저장  (Ctrl+S)", command=self.save_now)
        m.add_command(label="파일로 저장…  (Ctrl+Shift+S)", command=self.save_file)
        m.add_command(label="파일 불러오기…  (Ctrl+O)", command=self.app.load_file)
        m.add_command(label="새 쪽지  (Ctrl+P)", command=self.app.new_note)
        m.add_command(label="펴기" if self.collapsed else "접기", command=self.toggle)
        m.add_command(label="☑  체크박스 붙이기 · 떼기", command=self.toggle_boxes)
        m.add_command(label="디데이 바꾸기…" if self.dday else "디데이 달기…", command=lambda: self.app.open_dday(self))
        m.add_command(label="저장 목록…", command=self.app.open_saves)
        fm = tk.Menu(m, tearoff=0)
        fm.add_command(label="굵게  (Ctrl+B)", command=lambda: self.toggle_fmt("b"))
        fm.add_command(label="기울임  (Ctrl+I)", command=lambda: self.toggle_fmt("i"))
        fm.add_command(label="밑줄  (Ctrl+U)", command=lambda: self.toggle_fmt("u"))
        fm.add_command(label="형광펜  (Ctrl+H)", command=self.toggle_highlight)
        fm.add_command(label="글자 크게  (Ctrl+])", command=lambda: self.step_fmt(1))
        fm.add_command(label="글자 작게  (Ctrl+[)", command=lambda: self.step_fmt(-1))
        fm.add_command(label="서식 지우기  (Ctrl+역슬래시)", command=self.clear_format)
        fm.add_separator()
        fm.add_command(label="서식 막대 숨기기" if self.app.fmtbar_on() else "서식 막대 보이기", command=self.app.toggle_fmtbar)
        m.add_cascade(label="글자 서식", menu=fm)
        colors = tk.Menu(m, tearoff=0)
        self.color_var = tk.StringVar(value=self.color)
        for key, th in paper.COLORS.items():
            colors.add_radiobutton(label="■  " + th["name"], value=key, variable=self.color_var,
                                   foreground=th["btn"], command=lambda k=key: self.set_color(k))
        m.add_cascade(label="쪽지 색", menu=colors)
        m.add_command(label="지우기", command=self.delete)
        m.add_separator()
        m.add_command(label="사용 설명서", command=self.app.open_guide)
        m.tk_popup(e.x_root, e.y_root)
        return "break"

    def on_double(self, e):
        if self.hit(e) == "paper" and e.y < paper.TOP:
            self.toggle()

    # --- 일
    def on_edit(self, _e=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self.style_title()
            self.app.store.later()

    def save_now(self, _e=None):
        """저장 단추(또는 Ctrl+S): 바로 저장하고 잠깐 ✓ 로 바뀐다. 파일과 이어진 쪽지면 그 파일에도 쓴다.
        저장 목록에도 기록(같은 내용이면 한 번만)."""
        if notelogic.add_record(self.app.store.data.setdefault("saves", []), self.id, self.text.get("1.0", "end-1c"),
                                fmt=self.fmt_dump()):
            Toast(self.app, "저장했어요 · 저장 목록에 기록", self.x + self.w / 2, self.y + 4, ms=1600)
        self.app.store.save()
        if self.path and not self.write_file(self.path):
            return "break"
        self.flash()
        return "break"

    def suggest_name(self):
        first = self.text.get("1.0", "1.end").strip()
        name = "".join(ch for ch in first if ch not in '\\/:*?"<>|').strip()[:30]
        return (name or f"삐약메모_{time.strftime('%Y%m%d_%H%M')}") + ".txt"

    def write_file(self, path) -> bool:
        try:
            Path(path).write_text(self.text.get("1.0", "end-1c"), encoding="utf-8")
            return True
        except OSError as ex:
            messagebox.showwarning(APP, f"파일에 저장하지 못했어요.\n\n{path}\n{ex}", parent=self.win)
            return False

    def save_file(self, path=None):
        """파일로 저장: .txt 로 쓰고, 이 쪽지를 그 파일과 잇는다(다음부터 Ctrl+S 가 그 파일에도 저장)."""
        if not path:
            start = Path(self.path).parent if self.path else shell_folder(0x05, Path.home() / "Documents")
            path = filedialog.asksaveasfilename(parent=self.win, title="파일로 저장", defaultextension=".txt",
                                                initialdir=str(start), initialfile=Path(self.path).name if self.path else self.suggest_name(),
                                                filetypes=[("텍스트 파일", "*.txt"), ("모든 파일", "*.*")])
            if not path:
                return
        if self.write_file(path):
            self.path = str(path)
            self.app.store.save()
            self.flash()

    def flash(self):
        c = self.canvas
        c.itemconfigure("save", image=self.app.icon("saved", self.color))
        self.win.after(900, lambda: c.winfo_exists() and c.itemconfigure("save", image=self.app.icon("save", self.color)))
        return "break"

    def save_icon_now(self):
        items = self.canvas.find_withtag("save")
        return str(self.canvas.itemcget(items[0], "image")) if items else ""

    def toggle(self):
        self.collapsed = not self.collapsed
        self.apply()
        self.app.store.later()

    def delete(self):
        body = self.text.get("1.0", "end-1c").strip()
        if body and not self.app.test and not messagebox.askyesno(APP, "이 쪽지를 지울까요?", parent=self.win):
            return
        self.app.store.notes.remove(self)
        self.win.destroy()
        self.app.store.save()

    def unfold(self, start, steps=10, done=None):
        """새 부리에서 작은 쪽지가 펼쳐지듯 커진다."""
        self.win.deiconify()
        sx, sy, sw, sh = start

        def step(i):
            t = ease(i / steps)
            self.apply((sx + (self.x - sx) * t, sy + (self.y - sy) * t, sw + (self.w - sw) * t, sh + (self.h - sh) * t))
            if i < steps:
                self.app.root.after(TICK, step, i + 1)
            else:
                self.apply()
                if done:
                    done()
        step(0)


# ---------------------------------------------------------------- 휘파람 음표
class Music:
    """휘파람 음표 ♪ · zzz=True 면 잠잘 때 Z(더 천천히 떠오름)."""
    def __init__(self, app: "App", x, y, facing, zzz=False):
        s = max(1, app.scale - 1)
        if zzz:
            rows, pal = sprite.ZZZ, dict(sprite.PAL, Q=sprite.ZZZ_COLOR)
        else:
            rows, pal = sprite.MUSIC, dict(sprite.PAL, Q=random.choice(MUSIC_COLORS))
        self.app, self.img, self.zzz = app, pixel_image(rows, s, pal), zzz
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.config(bg=BG)
        self.win.attributes("-transparentcolor", BG)
        if app.test:
            self.win.attributes("-alpha", 0.0)
        tk.Label(self.win, image=self.img, bg=BG, bd=0).pack()
        self.x0, self.y0, self.dir, self.t = x, y, facing, 0
        self.tick()

    def tick(self):
        self.t += 1
        if self.zzz:
            x = self.x0 + self.dir * self.t * 0.7 + math.sin(self.t / 5) * 3
            y = self.y0 - self.t * 1.1
        else:
            x = self.x0 + self.dir * self.t * 1.6 + math.sin(self.t / 3) * 6
            y = self.y0 - self.t * 2.2
        self.win.geometry(f"{int(x):+d}{int(max(y, virtual_screen()[1])):+d}")
        if self.t < (34 if self.zzz else 26):
            self.app.root.after(TICK, self.tick)
        else:
            self.win.destroy()


class Heart:
    """날 때 가끔 뒤에 남는 작은 픽셀 하트 — 제자리에서 조금 떠오르며 흐려진다."""
    def __init__(self, app: "App", x, y):
        u = max(1, round(app.scale * 0.7))
        self.app, self.img = app, pixel_image(HEART, u, {"H": random.choice(HEART_COLORS)})
        app.hearts += 1
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.config(bg=BG)
        self.win.attributes("-transparentcolor", BG)
        tk.Label(self.win, image=self.img, bg=BG, bd=0).pack()
        self.x0, self.y0, self.t = x - 5 * u / 2, y, 0
        self.tick()

    def tick(self):
        self.t += 1
        try:
            if self.t >= 16:
                self.win.destroy()
                self.app.hearts -= 1
                return
            self.win.attributes("-alpha", 0.0 if self.app.test else 1 - self.t / 16)
            self.win.geometry(f"{int(self.x0):+d}{int(max(self.y0 - self.t * self.app.scale * 0.25, virtual_screen()[1])):+d}")
        except tk.TclError:
            self.app.hearts -= 1
            return
        self.app.root.after(TICK, self.tick)


class Toast:
    """병아리 곁에 잠깐 떴다 사라지는 작은 알림(크림색 말풍선)."""
    def __init__(self, app: "App", text, x, y, ms=3500):
        w = tk.Toplevel(app.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.config(bg=paper.OUTER)
        if app.test:
            w.attributes("-alpha", 0.0)
        tk.Label(w, text=text, bg=CARD, fg=paper.INK, font=("맑은 고딕", 9), justify="left",
                 padx=10, pady=6).pack(padx=2, pady=2)
        w.update_idletasks()
        l, t, r, b = virtual_screen()
        tx = min(max(int(x - w.winfo_reqwidth() / 2), l + 4), r - w.winfo_reqwidth() - 4)
        ty = min(max(int(y - w.winfo_reqheight() - 6), t + 4), b - w.winfo_reqheight() - 4)
        w.geometry(f"{tx:+d}{ty:+d}")
        w.after(ms, lambda: w.winfo_exists() and w.destroy())


# ---------------------------------------------------------------- 새
class Bird:
    def __init__(self, app: "App"):
        self.app = app
        self.root = win = tk.Toplevel(app.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.config(bg=BG)
        win.attributes("-transparentcolor", BG)
        if app.test:
            win.attributes("-alpha", 0.0)
        self.canvas = tk.Canvas(win, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack()
        self.item = self.canvas.create_image(0, 0, anchor="nw")
        self.frames = sprite.frames(app.store.data.get("character", "chick"))
        self.build(app.scale)
        self.state, self.timer, self.fi, self.facing = "walk", 60, 0, 1
        self.flight = None            # 나는 길: (시작, 끝, 틱 수, 지금 틱, 다 날면 할 일)
        self.perch = None             # 앉은 곳: ("icon", 사각형) · ("note", Note) · None(바닥)
        self.whistle_n = 0
        self.after_whistle = None     # 공중에서 휘파람 불면 끝나고 다시 공중에서 기다리기
        self.hover_y = 0.0
        self.web = False              # 웹 브라우저가 맨 앞이면 날지 않고 작업표시줄에서만 걷는다
        self.homing = False           # 바닥으로 내려가는 중
        self.paused = bool(app.pause_var.get())   # 「위치 고정」: 아무 데도 안 가고 그 자리에(끌어 옮기기는 됨)
        self.idle = 0                 # 위치 고정 동안 아무 일 없이 지난 틱(DOZE_AFTER 가 되면 졸기)
        self.sleeping = False         # 「재우기」: 클릭할 때까지 그 자리에서 잠
        self.sit = bool(app.sit_var.get())   # 「메모장 위에 앉아 있기」: 쪽지 위에 올라가 가만히(위치 고정과는 같이 못 씀)
        self.sky_hops = 0             # 이번에 하늘을 몇 곳 들렀나(날아다니는 정도에 따라 그만 내려옴)
        self.press = None
        self.click_job = None
        l, t, r, b = work_area()
        self.x, self.y = random.randint(l, max(l, r - self.w)), b - self.h
        rest = app.store.data.get("rest")
        if self.paused and rest:      # 위치 고정: 껐다 켜도 옮겨 둔 자리에서 시작
            self.x, self.y = self.clamp(*rest)
        self.place()
        c = self.canvas
        c.bind("<ButtonPress-1>", self.on_press)
        c.bind("<B1-Motion>", self.on_drag)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Button-3>", self.on_menu)
        self.root.after(TICK, self.loop)

    # --- 그림
    def build(self, scale):
        self.scale = scale
        self.images = {(k, f): [pixel_image(r, scale, sprite.PAL, f) for r in v]
                       for k, v in self.frames.items() for f in (False, True)}
        self.w = self.h = sprite.GW * scale
        self.canvas.config(width=self.w, height=self.h)

    def show(self, name, i=0):
        lst = self.images[(name, self.facing < 0)]
        img = lst[i % len(lst)]
        self.canvas.itemconfig(self.item, image=img)

    def place(self):
        """창 위치를 정한다. y 는 화면 맨 위 ~ 작업표시줄 바로 위 사이로만 — 날아오르는 길이 화면 위로 벗어나
        음수가 되면 윈도우가 「아래쪽 기준」으로 읽어 병아리가 화면 맨 아래에 번쩍이고, 작업표시줄 속으로도 안 들어감."""
        self.y = self.safe_y(self.y)
        self.root.geometry(f"{self.w}x{self.h}{int(self.x):+d}{int(self.y):+d}")

    def ground_y(self):
        return work_area()[3] - self.h

    def safe_y(self, y):
        return min(max(y, virtual_screen()[1]), self.ground_y())

    def clamp(self, x, y):
        l, t, r, b = virtual_screen()
        return min(max(x, l), r - self.w), min(max(y, t), self.ground_y())

    def level(self):
        return self.app.fly_var.get()

    def set_rest(self):
        """위치 고정: 지금 자리를 「옮겨 둔 자리」로 저장(껐다 켜도 여기서 시작)."""
        self.app.store.data["rest"] = [int(self.x), int(self.y)]
        self.app.store.later()

    def go_rest(self):
        """위치 고정 중에 쪽지를 물어다 준 뒤 등: 옮겨 둔 자리로 돌아가 가만히."""
        rest = self.app.store.data.get("rest")
        x, y = self.clamp(*rest) if rest else (self.x, self.ground_y())
        self.fly_to(x, y, self.stay)

    def stay(self):
        self.perch = None
        self.state, self.timer, self.idle = "stand", 60, 0

    def sit_target(self):
        """앉으러 갈 쪽지: 마지막으로 만진 쪽지, 없으면 가장 최근 쪽지(보이는 것만)."""
        notes = [n for n in self.app.store.notes if n.win.winfo_exists() and n.win.winfo_viewable()]
        if self.app.last_note in notes:
            return self.app.last_note
        return notes[-1] if notes else None

    def set_sit(self):
        """「메모장 위에 앉아 있기」 켜기·끄기(저장). 켜면 쪽지 위로 올라가 가만히, 끄면 다시 놀러 다님."""
        self.sit = self.app.sit_var.get()
        self.app.store.data["sit_note"] = self.sit
        if self.sit and self.paused:                            # 위치 고정과는 같이 못 씀 → 위치 고정을 끔
            self.app.pause_var.set(False)
            self.set_paused()
        if not self.sit and self.perch and self.perch[0] == "note":
            self.timer = 20                                     # 곧 다시 놀러 감
        self.idle = 0
        self.app.store.later()

    # --- 날기
    def fly_to(self, x, y, then, carry=False, fast=False, roam=False):
        """roam = 놀러 다니는 비행(날아다니는 정도에 따라 천천히). 아니면 할 일이 있는 비행(쪽지 나르기 등 — 예전 속도)"""
        dist = math.hypot(x - self.x, y - self.y)
        if fast:
            n = int(min(40, max(8, dist / 24)))
        elif roam:
            n = int(min(150, max(18, dist / FLY_SPEED[self.level()])))
        else:
            n = int(min(110, max(18, dist / 10)))
        self.facing = 1 if x >= self.x else -1
        self.perch = None
        self.flight = (self.x, self.y, x, y, n, 0, then)
        self.homing = False
        self.state = "carry" if carry else "fly"

    def fly_step(self):
        x0, y0, x1, y1, n, i, then = self.flight
        i += 1
        t = ease(i / n)
        lift = min(160, math.hypot(x1 - x0, y1 - y0) * 0.35)      # 포물선으로 살짝 떠올랐다 내려앉기
        self.x = x0 + (x1 - x0) * t
        self.y = y0 + (y1 - y0) * t - math.sin(math.pi * t) * lift
        self.flight = (x0, y0, x1, y1, n, i, then)
        self.show(self.state, (i // 3))
        if self.state == "fly" and self.fi % 6 == 0 and self.app.hearts < 3 and random.random() < 0.3:
            s = self.scale                                          # 날 때 가끔 뒤에 작은 하트 잔상
            Heart(self.app, self.x + (7 if self.facing > 0 else 20) * s, self.y + 15 * s)
        if i >= n:
            self.flight = None
            then()

    def perch_spot(self, kind, target):
        s = self.scale
        if kind == "icon":
            l, t, r, b = target
            return (l + r) / 2 - self.w / 2, self.safe_y(t - 28 * s)
        l, t, r, b = target.rect()
        return l + (r - l) * 0.3 - self.w / 2, self.safe_y(t - 28 * s)       # 쪽지가 작업표시줄 근처여도 병아리는 그 위로

    def land(self, kind, target):
        self.perch = (kind, target)
        self.sky_hops = 0
        self.state, self.timer = "perch", int(random.randint(120, 380) * PERCH_STAY[self.level()])

    def land_ground(self):
        self.perch = None
        self.sky_hops = 0
        self.y = self.ground_y()
        self.state, self.timer = "stand", random.randint(30, 80)

    def summon(self, cx, cy):
        """바탕화면을 두 번 클릭한 곳으로 빠르게 날아와 마우스 바로 위에서 기다린다. 숨었거나 자고 있어도 나옴."""
        self.app.unhide()
        self.sleeping = False
        if self.state in ("carry", "drop", "drag"):
            return
        a, b, c, d = virtual_screen()
        tx = min(max(cx - self.w / 2, a), c - self.w)
        ty = self.safe_y(cy - self.h * 0.55)                  # 작업표시줄 근처를 눌러도 그 위까지만
        self.flight = None
        self.perch = None
        self.fly_to(tx, ty, self.hover, fast=True)

    def hover(self):
        self.perch = None
        self.hover_y = self.y
        self.state, self.timer = "hover", 200          # 8초 기다리다가 다시 놀러 감

    def go_ground(self):
        """작업표시줄로 내려간다(이미 바닥이면 그냥 걷기)."""
        if not self.perch and not self.flight and abs(self.y - self.ground_y()) < 2:
            self.state, self.timer = "walk", random.randint(50, 160)
            return
        wl, _, wr, _ = work_area()
        self.fly_to(min(max(self.x, wl), wr - self.w), self.ground_y(), self.land_ground)
        self.homing = True

    def take_off(self):
        """어디로 날아갈지 고른다: 아이콘 · 쪽지 위 · 하늘 한 바퀴 · 바닥. 웹을 보는 중이면 바닥만."""
        if self.web:
            self.go_ground()
            return
        tgt = self.sit_target() if self.sit and not self.paused else None
        if tgt is not None:                                     # 메모장 위에 앉아 있기: 늘 쪽지 위로
            self.fly_to(*self.perch_spot("note", tgt), lambda t=tgt: self.land("note", t))
            return
        l, t, r, b = virtual_screen()
        roll = random.random()
        notes = [n for n in self.app.store.notes if n.win.winfo_viewable()]
        if roll < 0.40:
            try:
                spots = icons.desktop_icons()
            except Exception:
                spots = []
            if spots:
                ic = random.choice(spots)
                self.fly_to(*self.perch_spot("icon", ic), lambda: self.land("icon", ic), roam=True)
                return
        if roll < 0.60 and notes:
            n = random.choice(notes)
            self.fly_to(*self.perch_spot("note", n), lambda: self.land("note", n), roam=True)
            return
        if roll < 0.80 and self.sky_hops < FLY_HOPS[self.level()]:     # 하늘 한 바퀴(적게 1곳 · 보통 2곳 · 많게 3곳까지)
            self.sky_hops += 1
            x, y = random.randint(l, r - self.w), random.randint(t + 40, max(t + 41, b - 300))
            self.fly_to(x, y, self.take_off, roam=True)
            return
        wl, _, wr, _ = work_area()
        self.fly_to(random.randint(wl, wr - self.w), self.ground_y(), self.land_ground, roam=True)

    def still_there(self):
        """앉은 아이콘이 가려졌거나 쪽지가 없어지면 날아간다. 쪽지가 움직이면 따라 탄다."""
        kind, target = self.perch
        if kind == "note":
            if target not in self.app.store.notes:
                return False
            self.x, self.y = self.perch_spot("note", target)
            return True
        if self.timer % 50 == 0:
            try:
                return any(abs(ic[0] - target[0]) < 4 and abs(ic[1] - target[1]) < 4 for ic in icons.desktop_icons())
            except Exception:
                return False
        return True

    # --- 쪽지 물어 오기
    def carry_note(self, note: Note):
        s = self.scale
        hx, hy = note.x + note.w / 2 - self.w / 2, note.y - 16 * s      # 부리의 쪽지가 새 쪽지 윗머리에 오도록

        def drop():
            self.state, self.timer = "drop", 18
            self.show("drop")
            start = (self.x + 10 * s, self.y + 16 * s, 11 * s, 9 * s)
            note.unfold(start, done=lambda: (note.focus(), self.app.store.save()))
            if self.paused:                                         # 위치 고정: 쪽지를 주고 옮겨 둔 자리로 돌아감
                self.root.after(TICK * 14, self.go_rest)
            else:
                self.root.after(TICK * 14, lambda: self.fly_to(*self.perch_spot("note", note),
                                                              lambda: self.land("note", note)))
        self.fly_to(hx, hy, drop, carry=True)

    # --- 휘파람
    def whistle(self):
        if self.state in ("fly", "carry", "drop"):
            return
        self.after_whistle = "hover" if self.state == "hover" else None
        self.state, self.timer, self.whistle_n = "whistle", 70, 0
        self.idle = 0

    # --- 쉬는 몸짓: 모이 쪼기 · 날갯짓 · 졸기
    def doze(self):
        self.state, self.timer = "doze", random.randint(250, 500)

    def wake(self):
        """졸다 깨면 기지개(날갯짓)를 켠다."""
        self.sleeping = False
        self.state, self.timer, self.idle = "flap", 32, 0

    def sleep(self):
        """「재우기」: 그 자리에서 잠들어 클릭할 때까지 안 깸(앉은 곳에서도)."""
        if self.state in ("carry", "drop", "drag"):
            return
        if self.flight and not self.perch:                      # 날던 중이면 그 자리에서 멈춤
            self.flight = None
        self.sleeping = True
        self.state, self.timer = "doze", 10 ** 9

    def set_paused(self):
        """위치 고정 켜기·끄기(저장). 켜면 날던 중이어도 그 자리에서 멈추고, 끄면 다시 놀러 다님."""
        self.paused, self.idle = self.app.pause_var.get(), 0
        self.app.store.data["still"] = self.paused
        if self.paused and self.sit:                            # 둘은 같이 못 씀 → 앉아 있기를 끔
            self.sit = False
            self.app.sit_var.set(False)
            self.app.store.data["sit_note"] = False
        if self.paused:
            if self.state not in ("carry", "drop", "drag"):
                self.flight = None
                if self.state not in ("doze", "whistle", "flap", "peck"):
                    self.state = "perch" if self.perch else "stand"
            self.set_rest()
        else:
            if self.state == "doze" and not self.sleeping:
                self.wake()
            if not self.perch and not self.flight and abs(self.y - self.ground_y()) > 2 and self.state != "doze":
                self.go_ground()                                    # 공중에 놓여 있었으면 바닥으로 내려가서 놀기
        self.app.store.later()

    def motion(self):
        if self.perch and not self.still_there():
            self.take_off()
            return
        if self.state == "doze":
            self.show("doze_p" if self.perch else "doze", self.fi // 20)
            if self.fi % 40 == 0:
                s = self.scale
                Music(self.app, self.x + (14 * s if self.facing > 0 else 6 * s), self.y + 2 * s, self.facing, zzz=True)
            if self.timer <= 0 and not self.paused and not self.sleeping:
                self.wake()
        elif self.state == "flap":
            self.show("flap", self.fi // 4)
            if self.timer <= 0:
                self.state, self.timer = ("perch" if self.perch else "stand"), random.randint(40, 120)
        else:                                           # peck
            self.show("peck", self.fi // 6)
            if self.timer <= 0:
                self.state, self.timer = "stand", random.randint(30, 80)
        if not self.perch and not self.paused and not self.sleeping:   # 위치 고정·재우기는 공중이어도 그 자리
            self.y = self.ground_y()
        self.place()

    # --- 마우스
    def on_press(self, e):
        self.press = (e.x_root, e.y_root, self.x, self.y, False)

    def on_drag(self, e):
        if not self.press or self.state in ("carry", "drop"):     # 쪽지 나르는 중엔 못 잡음
            return
        px, py, x, y, moved = self.press
        if not moved and abs(e.x_root - px) + abs(e.y_root - py) < 5:
            return
        self.press = (px, py, x, y, True)
        self.sleeping = False
        self.flight, self.perch, self.state = None, None, "drag"
        self.x, self.y = x + e.x_root - px, y + e.y_root - py
        self.show("drag")
        self.place()

    def on_release(self, e):
        if not self.press:
            return
        moved = self.press[4]
        self.press = None
        if moved:
            if self.paused:                             # 위치 고정: 놓은 자리에 그대로(그 자리를 저장)
                self.x, self.y = self.clamp(self.x, self.y)
                self.stay()
                self.show("stand")
                self.place()
                self.set_rest()
                return
            self.fly_to(self.x, self.ground_y(), self.land_ground)     # 놓으면 아래로 파닥파닥 내려앉기
            return
        if self.click_job:                              # 두 번 누름 = 새 쪽지
            self.root.after_cancel(self.click_job)
            self.click_job = None
            self.app.new_note()
        else:
            self.click_job = self.root.after(260, self.single_click)

    def single_click(self):
        self.click_job = None
        if self.state == "doze":                        # 졸 때 누르면 깸
            self.wake()
        else:
            self.whistle()

    def on_menu(self, e):
        """오른쪽 클릭 = 휴대폰의 「꾹 누르면 뜨는 빠른 메뉴」와 같은 것 + PC 기능."""
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="새 쪽지", command=self.app.new_note)
        m.add_command(label="파일 불러오기…", command=self.app.load_file)
        m.add_command(label="쪽지 모두 앞으로", command=self.app.raise_notes)
        m.add_command(label="저장 목록…", command=self.app.open_saves)
        m.add_separator()
        m.add_checkbutton(label="위치 고정", onvalue=True, offvalue=False,
                          variable=self.app.pause_var, command=self.set_paused)
        m.add_checkbutton(label="메모장 위에 앉아 있기", onvalue=True, offvalue=False,
                          variable=self.app.sit_var, command=self.set_sit)
        hm = tk.Menu(m, tearoff=0)
        for txt, mins in HIDE_CHOICES:
            hm.add_command(label=txt, command=lambda mi=mins, t=txt: self.app.hide_for(mi, t))
        m.add_cascade(label="잠시 숨기기", menu=hm)
        sm = tk.Menu(m, tearoff=0)
        for txt, sc in SCALES:
            sm.add_radiobutton(label=txt, value=sc, variable=self.app.scale_var, command=self.app.set_scale)
        m.add_cascade(label="병아리 크기", menu=sm)
        fm = tk.Menu(m, tearoff=0)
        for txt, lv in FLY_LEVELS:
            fm.add_radiobutton(label=txt, value=lv, variable=self.app.fly_var, command=self.app.set_fly)
        m.add_cascade(label="날아다니는 정도", menu=fm)
        m.add_separator()
        m.add_command(label="설정 전체 보기…", command=self.app.open_settings)
        m.add_command(label="쪽지 저장 폴더 열기", command=lambda: os.startfile(self.app.store.dir))
        m.add_command(label="사용 설명서", command=self.app.open_guide)
        if installed() and not STORE:
            m.add_checkbutton(label="컴퓨터 켤 때 같이 켜기", onvalue=True, offvalue=False,
                              variable=self.app.autorun_var, command=lambda: set_autorun(self.app.autorun_var.get()))
            m.add_command(label="제거", command=self.app.remove)
        m.add_separator()
        m.add_command(label="끄기", command=self.app.quit)
        m.tk_popup(e.x_root, e.y_root)

    # --- 매 틱
    def loop(self):
        try:
            self.step()
        except tk.TclError:
            return
        self.root.after(TICK, self.loop)

    def step(self):
        self.fi += 1
        if self.app.hide_until:                         # 잠시 숨기기 중: 시간이 되면 저절로 다시 나옴
            if time.time() < self.app.hide_until:
                return
            self.app.unhide()
        if self.state == "drag":
            return
        if self.fi % 25 == 0:                           # 1초마다 맨 앞 창 확인
            self.web = browser_in_front()
        if (self.web and not self.paused and not self.sleeping and self.state not in ("carry", "drop")
                and (self.perch or (self.flight and not self.homing))):
            self.flight = None
            self.go_ground()
        if self.flight:
            self.fly_step()
            self.place()
            return
        self.timer -= 1
        if self.state == "drop":
            return
        if self.state == "hover":                       # 마우스 곁에서 파닥이며 기다리기
            self.show("fly", self.fi // 5)
            self.y = self.hover_y + math.sin(self.fi / 5) * self.scale * 1.5
            self.place()
            if self.timer <= 0:
                if self.paused:                         # 위치 고정: 불러 온 자리를 새 자리로 삼고 가만히
                    self.y = self.hover_y
                    self.stay()
                    self.set_rest()
                else:
                    self.take_off()
            return
        if self.state == "whistle":
            self.show("whistle_p" if self.perch else "whistle", self.fi // 6)
            if self.timer % 14 == 0:
                s = self.scale
                bx = self.x + (19 * s if self.facing > 0 else 5 * s)
                Music(self.app, bx, self.y + 8 * s, self.facing)
            if self.timer <= 0:
                if self.after_whistle == "hover":
                    self.state, self.timer, self.after_whistle = "hover", 120, None
                else:
                    self.state, self.timer = ("perch" if self.perch else "stand"), random.randint(60, 160)
            if self.perch and not self.still_there():
                self.take_off()
            self.place()
            return
        if self.state in ("doze", "flap", "peck"):
            self.motion()
            return
        if self.paused:                                 # 「가만히 있기」 — 오래 있으면 그 자리에서 졸기
            self.idle += 1
            if self.idle >= DOZE_AFTER:
                self.doze()
                return
        if self.sit and not self.paused and not self.web:       # 메모장 위에 앉아 있기: 마지막으로 만진 쪽지 위로
            tgt = self.sit_target()
            here = self.perch[1] if self.perch and self.perch[0] == "note" else None
            if tgt is not None and here is not tgt:
                self.fly_to(*self.perch_spot("note", tgt), lambda t=tgt: self.land("note", t))
                return
        if self.perch:                                  # 아이콘·쪽지 위에 앉아 있기
            if not self.still_there():
                self.take_off()
                return
            self.show("perch", 1 if self.fi % 70 < 4 else 0)
            self.place()
            if self.timer <= 0 and not self.paused:
                roll = random.random()
                if roll < 0.25:
                    self.whistle()
                elif roll < 0.35:
                    self.doze()
                elif self.sit and self.perch[0] == "note":      # 앉아 있기: 날아가지 않고 계속 앉아 있음
                    self.timer = random.randint(120, 380)
                else:
                    self.take_off()
            return
        if self.paused:                                 # 바닥에서 가만히
            self.show("stand", 1 if self.fi % 80 < 4 else 0)
            return
        if self.state == "walk":
            l, _, r, _ = work_area()
            self.x += self.facing * max(1, self.scale * 0.6)
            if self.x < l or self.x > r - self.w:
                self.facing *= -1
                self.x = min(max(self.x, l), r - self.w)
            self.show("walk", self.fi // 4)
        else:
            self.show("stand", 1 if self.fi % 80 < 4 else 0)
        self.y = self.ground_y()
        self.place()
        if self.timer <= 0:
            if random.random() < FLY_TAKE[self.level()]:     # 날아오르기: 적게 5% · 보통 12% · 많게 24%
                self.take_off()
                return
            roll = random.random() * 0.76                    # 나머지는 바닥에서: 걷기 · 서기 · 모이 · 날갯짓 · 졸기 · 휘파람
            if roll < 0.30:
                self.state, self.timer = "walk", random.randint(50, 160)
                self.facing = random.choice((1, -1))
            elif roll < 0.42:
                self.state, self.timer = "stand", random.randint(40, 100)
            elif roll < 0.54:
                self.state, self.timer = "peck", random.randint(36, 72)
            elif roll < 0.60:
                self.state, self.timer = "flap", 32
            elif roll < 0.65:
                self.doze()
            else:
                self.whistle()


# ---------------------------------------------------------------- 설정 창 부품(휴대폰 설정 화면과 같은 모양)
def _keep_trace(widget, var, fn):
    """변수가 바뀌면 다시 칠하고, 창이 닫히면 감시를 뗀다."""
    tid = var.trace_add("write", lambda *a: widget.winfo_exists() and fn())
    widget.bind("<Destroy>", lambda e: e.widget is widget and var.trace_remove("write", tid), add="+")


def switch(parent, var, command, bg=CARD):
    """노란 켜기·끄기 스위치."""
    c = tk.Canvas(parent, width=46, height=26, bg=bg, highlightthickness=0, bd=0, cursor="hand2")

    def draw():
        c.delete("all")
        on = bool(var.get())
        col = "#ffc400" if on else "#d9d5cb"
        c.create_oval(1, 1, 25, 25, fill=col, outline=col)
        c.create_oval(21, 1, 45, 25, fill=col, outline=col)
        c.create_rectangle(13, 1, 33, 25, fill=col, outline=col)
        kx = 23 if on else 3
        c.create_oval(kx, 3, kx + 20, 23, fill="#ffffff", outline="#e8e2d2")

    def click(_e):
        var.set(not var.get())
        command()
    c.bind("<Button-1>", click)
    _keep_trace(c, var, draw)
    draw()
    return c


def seg(parent, var, choices, command):
    """여러 개 중 하나 고르기(고른 칸이 노랗게)."""
    f = tk.Frame(parent, bg="#f4ead0", padx=3, pady=3)
    labels = []

    def paint():
        for lab, v in labels:
            on = var.get() == v
            lab.config(bg="#ffc400" if on else "#f4ead0", fg="#5a3a00" if on else "#7a6a4a",
                       font=("맑은 고딕", 9, "bold" if on else "normal"))

    for txt, v in choices:
        lab = tk.Label(f, text=txt, padx=8, pady=4, cursor="hand2")
        lab.pack(side="left", fill="x", expand=True)
        lab.bind("<Button-1>", lambda e, v=v: (var.set(v), command()))
        labels.append((lab, v))
    _keep_trace(f, var, paint)
    paint()
    return f


# ---------------------------------------------------------------- 앱
class App:
    def __init__(self, test=False):
        self.test = test
        self.root = tk.Tk()
        self.root.withdraw()
        self.store = Store(self.root, current_data_dir())
        self.scale = int(self.store.data.get("bird_scale", 2))
        self.scale_var = tk.IntVar(value=self.scale)
        self.char_var = tk.StringVar(value=self.store.data.get("character", "chick"))
        self.pause_var = tk.BooleanVar(value=bool(self.store.data.get("still", False)))   # 위치 고정(저장됨)
        self.sit_var = tk.BooleanVar(value=bool(self.store.data.get("sit_note", False)) and not self.pause_var.get())
        self.last_note = None                      # 마지막으로 만지거나 만든 쪽지(병아리가 앉으러 가는 쪽지)
        self.fly_var = tk.IntVar(value=min(2, max(0, int(self.store.data.get("fly", 1)))))   # 날아다니는 정도
        self.hearts = 0
        self.hide_until = float(self.store.data.get("hide_until", 0))   # 잠시 숨기기(껐다 켜도 이어짐)
        if self.hide_until and self.hide_until <= time.time():
            self.hide_until = 0
        self.autorun_var = tk.BooleanVar(value=installed() and autorun_on())
        self.font_var = tk.StringVar(value=self.store.data.get("font", "맑은 고딕"))
        self.size_var = tk.IntVar(value=int(self.store.data.get("font_size", 11)))
        self._icons = {}
        self._swatches = {}
        self.icons = {k: self.icon(k) for k in ("save", "open", "saved")}     # 크림 종이용(설정 창 등)
        self.make_notes()
        self.bird = Bird(self)
        if self.hide_until:
            self.bird.root.withdraw()
        self.watch = icons.DoubleClickWatcher()
        self.hotkeys = None
        if not test:
            self.hotkeys = hotkey.Hotkeys()                # Ctrl+P(바탕화면·쪽지) · Ctrl+Alt+P(어디서나)
            self.root.after(15, self.poll_mouse)

    def make_notes(self):
        vl, vt, vr, vb = virtual_screen()
        for d in self.store.data["notes"]:
            n = Note(self, d)
            n.x, n.y = min(max(n.x, vl), vr - 60), min(max(n.y, vt), vb - 30)   # 모니터가 바뀌어도 화면 안으로
            n.apply()
            self.store.notes.append(n)

    def change_data_dir(self, folder=None, choice=None) -> bool:
        """저장 폴더 바꾸기. 그 폴더에 쪽지가 이미 있으면 불러올지(choice="load")·덮어쓸지("overwrite") 묻는다."""
        old = self.store.dir
        if not folder:
            folder = filedialog.askdirectory(parent=self.settings_win if getattr(self, "settings_win", None) else None,
                                             title="쪽지 저장 폴더 고르기", initialdir=str(old), mustexist=False)
            if not folder:
                return False
        new = Path(folder)
        if new.resolve() == old.resolve():
            return False
        if not writable(new):
            messagebox.showwarning(APP, f"이 폴더에는 저장할 수 없어요.\n다른 폴더를 골라 주세요.\n\n{new}")
            return False
        self.store.save()                                       # 지금 쪽지는 옛 폴더에도 그대로 남겨 둔다
        if (new / "memos.json").exists():
            if choice is None:
                ans = messagebox.askyesnocancel(
                    APP, f"이 폴더에 이미 쪽지가 있어요.\n{new}\n\n"
                         "[예] 그 폴더의 쪽지를 불러와요\n"
                         "[아니요] 지금 쪽지로 바꿔요 (그 폴더의 쪽지는 memos.bak.json 으로 남겨요)\n"
                         "[취소] 바꾸지 않아요")
                if ans is None:
                    return False
                choice = "load" if ans else "overwrite"
            if choice == "load":
                for n in list(self.store.notes):
                    n.win.destroy()
                self.store.notes.clear()
                self.store.load(new)
                self.make_notes()
                self.set_font()
            else:
                (new / "memos.bak.json").write_bytes((new / "memos.json").read_bytes())
                self.store.dir, self.store.file = new, new / "memos.json"
                self.store.save()
        else:
            self.store.dir, self.store.file = new, new / "memos.json"
            self.store.save()
        write_config(data_dir=str(new))
        if getattr(self, "folder_label", None) and self.folder_label.winfo_exists():
            self.folder_label.config(text=str(new))
        return True

    def open_guide(self):
        """사용 설명서 창(앱 안)."""
        if getattr(self, "guide_win", None) and self.guide_win.winfo_exists():
            self.guide_win.deiconify()
            self.guide_win.lift()
            return
        cream, ink, gold = paper.PAPER, paper.INK, paper.OUTER
        w = self.guide_win = tk.Toplevel(self.root)
        w.title(f"{APP} 사용 설명서")
        w.config(bg=gold)
        w.attributes("-toolwindow", True)
        if self.test:
            w.attributes("-alpha", 0.0)
        box = tk.Frame(w, bg=cream)
        box.pack(fill="both", expand=True, padx=3, pady=3)
        t = tk.Text(box, bg=cream, fg=ink, relief="flat", bd=0, wrap="word", font=("맑은 고딕", 10),
                    padx=16, pady=12, width=62, height=34, highlightthickness=0, spacing1=1, spacing3=1)
        sb = tk.Scrollbar(box, command=t.yview)
        t.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.insert("1.0", guide.TEXT)
        t.tag_configure("head", font=("맑은 고딕", 11, "bold"), foreground="#c0793a", spacing1=8)
        t.tag_configure("title", font=("맑은 고딕", 15, "bold"), foreground=ink)
        t.tag_add("title", "1.0", "1.end")
        for i, line in enumerate(guide.TEXT.split("\n"), start=1):
            if line.startswith("■"):
                t.tag_add("head", f"{i}.0", f"{i}.end")
        t.config(state="disabled")
        w.bind("<Escape>", lambda e: w.destroy())
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        w.geometry(f"+{(sw - w.winfo_reqwidth()) // 2}+{max(0, (sh - w.winfo_reqheight()) // 3)}")
        w.lift()
        w.attributes("-topmost", True)                     # 처음 열 때 맨 앞에 보이게(잠깐만)
        w.after(300, lambda: w.winfo_exists() and w.attributes("-topmost", False))
        w.focus_force()

    def poll_mouse(self):
        """15ms 마다 왼쪽 단추를 살펴 바탕화면 빈 곳 두 번 클릭이면 새를 부른다."""
        try:
            down = icons.left_button_down()
            if down != self.watch.was_down:
                x, y = icons.cursor_pos()
                if self.watch.feed(down, x, y, time.time(), lambda: icons.desktop_at(x, y) and not icons.on_icon(x, y)):
                    self.bird.summon(x, y)
        except Exception:
            pass
        while self.hotkeys and not self.hotkeys.events.empty():
            if self.hotkeys.events.get_nowait() == "new":
                self.new_note(immediate=True)
        self.root.after(15, self.poll_mouse)

    def free_spot(self, w, h):
        """오른쪽 위부터 비어 있는 자리를 찾는다(못 찾으면 조금씩 비켜 겹치기)."""
        l, t, r, b = work_area()
        taken = [n.rect() for n in self.store.notes]
        y = t + 60
        while y + h < b - 20:
            x = r - w - 40
            while x > l + 20:
                if all(x + w + 14 < a or x > c + 14 or y + h + 14 < bb or y > d + 14 for a, bb, c, d in taken):
                    return x, y
                x -= 40
            y += 40
        k = len(taken) % 8
        return r - w - 60 - k * 28, t + 80 + k * 28

    def fmtbar_on(self):
        return bool(self.store.data.get("fmtbar", True))

    def toggle_fmtbar(self):
        self.store.data["fmtbar"] = not self.fmtbar_on()
        for n in self.store.notes:
            n.draw()
        self.store.later()

    def swatch(self, color):
        """색 고르기 메뉴에 붙이는 작은 색 견본 그림(색이 없으면 기본 글자 색)."""
        key = color or "default"
        if key not in self._swatches:
            img = tk.PhotoImage(width=14, height=14)
            img.put(color or paper.INK, to=(0, 0, 14, 14))
            self._swatches[key] = img
        return self._swatches[key]

    def hide_for(self, mins, label):
        """잠시 숨기기 — mins 분 뒤(-1 이면 오늘 자정)에 저절로 다시 나옴. 바탕화면 빈 곳 두 번 클릭이면 바로 나옴."""
        if mins < 0:
            t = time.localtime()
            until = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, 0, 0, 0, 0, 0, -1))
        else:
            until = time.time() + mins * 60
        b = self.bird
        Toast(self, f"{'자정까지' if mins < 0 else label + ' 동안'} 숨어 있을게요.\n"
                    "바탕화면 빈 곳을 두 번 클릭하면 바로 나와요.", b.x + b.w / 2, b.y)
        self.hide_until = until
        self.store.data["hide_until"] = until
        b.sleeping = False
        b.root.withdraw()
        self.store.save()

    def unhide(self):
        if not self.hide_until:
            return
        self.hide_until = 0
        self.store.data.pop("hide_until", None)
        self.bird.root.deiconify()
        self.bird.root.attributes("-topmost", True)
        self.store.later()

    def set_fly(self):
        self.store.data["fly"] = self.fly_var.get()
        self.bird.sky_hops = 0
        self.store.save()

    def new_note(self, text="", path=None, immediate=False, fmt=None):
        """새 쪽지. 보통은 새가 물어 오고, immediate(단축키)면 그 자리에 바로 펼친 뒤 새가 날아와 앉는다."""
        self.unhide()                                          # 숨어 있었어도 쪽지를 만들면 다시 나옴
        bird = self.bird
        bird.sleeping = False
        busy = bird.state in ("carry", "drop")
        if busy and not path and not immediate:
            return None
        x, y = self.free_spot(NOTE_W, NOTE_H)
        n = Note(self, {"x": x, "y": y, "text": text, "path": path, "fmt": fmt}, hidden=True)
        self.store.notes.append(n)
        if busy or immediate:
            n.unfold((x + NOTE_W / 2 - 20, y + 20, 40, 30), steps=6, done=lambda: (n.focus(), self.store.save()))
            if not busy and not bird.web and not bird.paused and bird.state != "drag":
                bird.fly_to(*bird.perch_spot("note", n), lambda: bird.land("note", n))
        else:
            bird.carry_note(n)
        return n

    def load_file(self, path=None):
        """파일 불러오기: .txt 를 골라 새 쪽지로(새가 물어 온다). 이미 열린 파일이면 그 쪽지를 앞으로."""
        if not path:
            last = next((n.path for n in reversed(self.store.notes) if n.path), None)
            start = Path(last).parent if last else shell_folder(0x05, Path.home() / "Documents")
            path = filedialog.askopenfilename(title="파일 불러오기", initialdir=str(start),
                                              filetypes=[("텍스트 파일", "*.txt"), ("모든 파일", "*.*")])
            if not path:
                return None
        for n in self.store.notes:
            if n.path and Path(n.path) == Path(path):
                n.win.deiconify()
                n.win.lift()
                n.focus()
                return n
        raw = Path(path).read_bytes()
        for enc in ("utf-8-sig", "cp949", "utf-16"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            text = raw.decode("utf-8", errors="replace")
        return self.new_note(text.replace("\r\n", "\n"), path=str(path))

    def note_font(self):
        return (self.font_var.get(), self.size_var.get())

    def icon(self, name, color="cream"):
        """쪽지 위 저장·불러오기 단추 그림 — 바탕을 쪽지 색으로 칠해 색마다 하나씩 만들어 둔다."""
        key = (name, color)
        if key not in self._icons:
            rows = {"save": SAVE_ICON, "open": OPEN_ICON, "saved": SAVED_ICON}[name]
            self._icons[key] = pixel_image(rows, 2, ICON_PAL, bg=paper.theme(color)["paper"])
        return self._icons[key]

    def font_choices(self):
        """이 PC 에 있는 한글 글꼴. 자주 쓰는 것을 앞에."""
        import tkinter.font as tkfont
        have = set(tkfont.families(self.root))
        first = ["맑은 고딕", "한컴 말랑말랑 Regular", "한컴산뜻돋움", "Noto Sans KR", "나눔고딕", "나눔손글씨 펜",
                 "Galmuri11", "DungGeunMo", "굴림", "돋움", "바탕", "궁서", "함초롬돋움", "함초롬바탕"]
        out = [f for f in first if f in have]
        for f in sorted(have):
            if f in out or f.startswith("@") or "세로" in f or "확장" in f:
                continue
            if any("\uac00" <= ch <= "\ud7a3" for ch in f):
                out.append(f)
        return out[:24]

    def open_settings(self):
        """설정 창 — 휴대폰 설정 화면과 같은 모양(묶음 카드 · 스위치 · 고르기 단추). 고르면 바로 반영·저장."""
        if getattr(self, "settings_win", None) and self.settings_win.winfo_exists():
            self.settings_win.deiconify()
            self.settings_win.lift()
            self.settings_win.focus_force()
            return
        ink = paper.INK
        w = self.settings_win = tk.Toplevel(self.root)
        w.title(f"{APP} 설정")
        w.config(bg=SET_BG)
        self.chromeless(w)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        if self.test:
            w.attributes("-alpha", 0.0)
        box = tk.Frame(w, bg=SET_BG, padx=16, pady=10)
        box.pack(fill="both")
        F = "맑은 고딕"

        head = tk.Frame(box, bg=SET_BG)
        head.pack(fill="x", pady=(0, 2))
        tk.Label(head, text="설정", bg=SET_BG, fg=ink, font=(F, 14, "bold")).pack(side="left")
        x = tk.Label(head, text="✕", bg=SET_BG, fg=ink, font=(F, 12), cursor="hand2")
        x.pack(side="right")
        x.bind("<Button-1>", lambda e: w.destroy())
        self.drag_by(w, head, *head.winfo_children()[:1])

        def section(title):
            tk.Label(box, text=title, bg=SET_BG, fg=SOFT, font=(F, 9, "bold"), anchor="w").pack(fill="x", pady=(10, 4))
            card = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=LINE, highlightcolor=LINE)
            card.pack(fill="x")
            card.rows = 0
            return card

        def row(card, title, small=None):
            if card.rows:
                tk.Frame(card, bg=LINE, height=1).pack(fill="x")
            card.rows += 1
            r = tk.Frame(card, bg=CARD, padx=14, pady=8)
            r.pack(fill="x")
            lab = tk.Frame(r, bg=CARD)
            lab.pack(side="left", fill="y")
            tk.Label(lab, text=title, bg=CARD, fg=ink, font=(F, 10), anchor="w").pack(anchor="w")
            sm = None
            if small is not None:
                sm = tk.Label(lab, text=small, bg=CARD, fg=SOFT, font=(F, 8), anchor="w")
                sm.pack(anchor="w")
            return r, sm

        # 병아리
        c1 = section("병아리")
        keys = list(sprite.CHARACTERS)
        if len(keys) > 1:                                  # 고를 것이 하나뿐이면(경찰 뺀 판) 숨김
            r, sm = row(c1, "캐릭터", sprite.CHARACTERS.get(self.char_var.get(), sprite.CHARACTERS["chick"])[0])
            pick_box = tk.Frame(r, bg=CARD)
            pick_box.pack(side="right")
            pic = tk.Label(pick_box, bg=CARD, bd=0)
            arrow = dict(bg=CARD, fg=paper.BTN, font=(F, 10), cursor="hand2", padx=6)

            def show_char():
                key = self.char_var.get() if self.char_var.get() in keys else keys[0]
                pic.img = pixel_image(sprite.frames(key)["stand"][0], 2, sprite.PAL, bg=CARD)
                pic.config(image=pic.img)
                sm.config(text=sprite.CHARACTERS[key][0])

            def turn(k):
                cur = self.char_var.get() if self.char_var.get() in keys else keys[0]
                self.char_var.set(keys[(keys.index(cur) + k) % len(keys)])
                self.set_character()
                show_char()

            for txt, k in (("◀", -1), (None, 0), ("▶", 1)):
                if txt is None:
                    pic.pack(side="left")
                    continue
                a = tk.Label(pick_box, text=txt, **arrow)
                a.pack(side="left")
                a.bind("<Button-1>", lambda e, k=k: turn(k))
            show_char()
        r, _ = row(c1, "병아리 크기")
        seg(r, self.scale_var, SCALES, self.set_scale).pack(side="right")

        # 움직임
        c2 = section("움직임")
        r, _ = row(c2, "위치 고정", "끌어서 놓은 자리에 그대로 있어요")
        switch(r, self.pause_var, self.bird.set_paused).pack(side="right")
        r, _ = row(c2, "메모장 위에 앉아 있기", "쪽지가 있으면 그 위에 올라가 가만히 있어요")
        switch(r, self.sit_var, self.bird.set_sit).pack(side="right")
        r, _ = row(c2, "날아다니는 정도")
        seg(r, self.fly_var, FLY_LEVELS, self.set_fly).pack(side="right")

        # 쪽지
        c3 = section("쪽지")
        r, _ = row(c3, "글씨체")
        fonts = self.font_choices()
        mb = tk.Menubutton(r, text=self.font_var.get() + "  ▾", bg=CARD, fg=SOFT, activebackground=CARD,
                           activeforeground=ink, relief="flat", font=(F, 9), cursor="hand2", bd=0)
        menu = tk.Menu(mb, tearoff=0)
        mb.config(menu=menu)
        mb.pack(side="right")
        r, _ = row(c3, "글자 크기")
        seg(r, self.size_var, (("작게", 10), ("보통", 11), ("크게", 13), ("아주 크게", 15)), lambda: pick()).pack(side="right")
        pv = tk.Frame(c3, bg=paper.INNER, padx=1, pady=1)
        pv.pack(fill="x", padx=14, pady=(0, 12))
        preview = tk.Label(pv, text="삐약삐약! 오늘 할 일\n· 우유 사기  · 3시 전화  123 ABC", bg="#fffdf6", fg=ink,
                           justify="left", anchor="w", padx=10, pady=8, font=self.note_font())
        preview.pack(fill="x")

        def pick():
            mb.config(text=self.font_var.get() + "  ▾")
            preview.config(font=self.note_font())
            self.set_font()

        for f in fonts:
            menu.add_radiobutton(label=f, value=f, variable=self.font_var, command=pick)

        # 저장 · 정보
        c4 = section("저장 · 정보")
        r, _ = row(c4, "저장 폴더")
        links = tk.Frame(r, bg=CARD)
        links.pack(side="right")
        for txt, fn in (("바꾸기…", self.change_data_dir), ("열기", lambda: os.startfile(self.store.dir))):
            a = tk.Label(links, text=txt, bg=CARD, fg=paper.BTN, font=(F, 9, "bold"), cursor="hand2", padx=6)
            a.pack(side="left")
            a.bind("<Button-1>", lambda e, fn=fn: fn())
        self.folder_label = tk.Label(c4, text=str(self.store.dir), bg=CARD, fg=SOFT, anchor="w", justify="left",
                                     font=(F, 8), wraplength=330, padx=14)
        self.folder_label.pack(fill="x", pady=(0, 8))
        if STORE:                                      # 스토어 판은 윈도우 「시작 프로그램」 설정에서 켜고 끔
            row(c4, "컴퓨터 켤 때 같이 켜기", "Windows 설정 → 앱 → 시작 프로그램에서 켜고 꺼요")
        elif installed():
            r, _ = row(c4, "컴퓨터 켤 때 같이 켜기")
            switch(r, self.autorun_var, lambda: set_autorun(self.autorun_var.get())).pack(side="right")
        r, _ = row(c4, "사용 설명서")
        go = tk.Label(r, text="›", bg=CARD, fg=SOFT, font=(F, 13), cursor="hand2")
        go.pack(side="right")
        for wdg in (r, go, *r.winfo_children()[0].winfo_children()):
            wdg.bind("<Button-1>", lambda e: self.open_guide())
            wdg.config(cursor="hand2")

        tk.Label(box, text=f"버전 {VERSION}", bg=SET_BG, fg=SOFT, font=(F, 8)).pack(pady=(12, 0))
        tk.Label(box, text="© 2026 몽글픽셀 · 무단 복제 · 배포 금지", bg=SET_BG, fg=SOFT, font=(F, 8)).pack()
        tk.Label(box, text="다예가 만들었지롱", bg=SET_BG, fg="#e8dfca", font=(F, 6)).pack(anchor="e")   # 숨은 글씨

        w.bind("<Escape>", lambda e: w.destroy())
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        w.geometry(f"+{(sw - w.winfo_reqwidth()) // 2}+{max(0, (sh - w.winfo_reqheight()) // 3)}")
        w.focus_force()

    # ---------------------------------------------------------- 디데이 · 저장 목록 창
    def small_window(self, attr, title):
        """설정 창과 같은 색의 작은 창(머리 줄 = 제목 + ✕). 이미 열려 있으면 닫고 새로."""
        old = getattr(self, attr, None)
        if old is not None and old.winfo_exists():
            old.destroy()
        w = tk.Toplevel(self.root)
        setattr(self, attr, w)
        w.title(f"{APP} {title}")
        w.config(bg=SET_BG)
        self.chromeless(w)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        if self.test:
            w.attributes("-alpha", 0.0)
        box = tk.Frame(w, bg=SET_BG, padx=16, pady=10)
        box.pack(fill="both", expand=True)
        head = tk.Frame(box, bg=SET_BG)
        head.pack(fill="x", pady=(0, 6))
        w.title_label = tk.Label(head, text=title, bg=SET_BG, fg=paper.INK, font=("맑은 고딕", 13, "bold"), anchor="w")
        w.title_label.pack(side="left", fill="x", expand=True)
        x = tk.Label(head, text="✕", bg=SET_BG, fg=paper.INK, font=("맑은 고딕", 12), cursor="hand2")
        x.pack(side="right")
        x.bind("<Button-1>", lambda e: w.destroy())
        self.drag_by(w, head, w.title_label)
        w.bind("<Escape>", lambda e: w.destroy())
        return w, box

    def chromeless(self, w):
        """Windows 제목 줄(× 단추)을 없애고 앱이 그린 머리 줄(제목 + ✕) 하나만. 테두리는 얇은 금색 선."""
        w.overrideredirect(True)
        w.config(highlightthickness=1, highlightbackground="#e0c98a", highlightcolor="#e0c98a")
        if not self.test:                                                  # Esc 로 닫을 수 있게(시험 중엔 키보드를 안 가져감)
            w.after(50, lambda: w.winfo_exists() and w.focus_force())

    def drag_by(self, w, *handles):
        """머리 줄을 잡고 끌면 창이 움직인다(제목 줄이 없으니)."""
        start = {}

        def press(e):
            start["x"], start["y"] = e.x_root - w.winfo_x(), e.y_root - w.winfo_y()

        def move(e):
            if start:
                w.geometry(f"+{e.x_root - start['x']}+{e.y_root - start['y']}")
        for h in handles:
            h.bind("<ButtonPress-1>", press, add="+")
            h.bind("<B1-Motion>", move, add="+")
            h.config(cursor="fleur")

    def place_window(self, w, near=None):
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        rw, rh = w.winfo_reqwidth(), w.winfo_reqheight()
        if near is not None:
            x, y = near.x + near.w / 2 - rw / 2, near.y + 40
        else:
            x, y = (sw - rw) / 2, (sh - rh) / 3
        l, t, r, b = virtual_screen()
        w.geometry(f"{int(min(max(x, l), r - rw)):+d}{int(min(max(y, t), b - rh)):+d}")
        w.focus_force()

    def flat_button(self, parent, text, cmd, kind="soft"):
        bg = {"main": paper.OUTER, "soft": "#fff3d6", "danger": "#ffd6d6"}[kind]
        fg = "#c0392b" if kind == "danger" else paper.INK
        b = tk.Label(parent, text=text, bg=bg, fg=fg, font=("맑은 고딕", 10, "bold" if kind == "main" else "normal"),
                     padx=12, pady=5, cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        return b

    def open_dday(self, note):
        """디데이 달기·바꾸기 — ▲▼ 로 년·월·일을 고른다(휴대폰판과 같은 창)."""
        from datetime import date
        w, box = self.small_window("dday_win", "디데이")
        st = {"d": notelogic.parse_ymd(note.dday) or date.today()}
        cols = tk.Frame(box, bg=SET_BG)
        cols.pack(pady=(4, 0))
        nums = {}
        F = "맑은 고딕"
        for unit, word in (("y", "년"), ("m", "월"), ("d", "일")):
            col = tk.Frame(cols, bg=SET_BG)
            col.pack(side="left", padx=8)
            up = self.flat_button(col, "▲", lambda u=unit: move(u, 1))
            up.pack(fill="x")
            nums[unit] = tk.Label(col, bg=SET_BG, fg=paper.INK, font=(F, 18, "bold"), width=5)
            nums[unit].pack()
            tk.Label(col, text=word, bg=SET_BG, fg=SOFT, font=(F, 8)).pack()
            self.flat_button(col, "▼", lambda u=unit: move(u, -1)).pack(fill="x", pady=(2, 0))
        week = tk.Label(box, bg=SET_BG, fg=paper.INK, font=(F, 10))
        week.pack(pady=(10, 0))
        big = tk.Label(box, bg=SET_BG, font=(F, 26, "bold"))
        big.pack()
        sub = tk.Label(box, bg=SET_BG, fg=SOFT, font=(F, 9))
        sub.pack(pady=(0, 8))
        quick = tk.Frame(box, bg=SET_BG)
        quick.pack()
        for txt, k in (("오늘", 0), ("7일 뒤", 7), ("30일 뒤", 30), ("100일 뒤", 100)):
            self.flat_button(quick, txt, lambda k=k: pick(notelogic.shift_date(date.today(), "d", k))).pack(side="left", padx=3)
        btns = tk.Frame(box, bg=SET_BG)
        btns.pack(pady=(12, 2))

        def paint():
            d = st["d"]
            nums["y"].config(text=d.year)
            nums["m"].config(text=d.month)
            nums["d"].config(text=d.day)
            week.config(text=f"{d.year}. {d.month:02d}. {d.day:02d} ({'월화수목금토일'[d.weekday()]})")
            label, cls = notelogic.dday_info(notelogic.ymd(d))
            big.config(text=label, fg=notelogic.DD_BIG[cls])
            sub.config(text=notelogic.dday_sub(notelogic.ymd(d)))

        def move(unit, k):
            st["d"] = notelogic.shift_date(st["d"], unit, k)
            paint()

        def pick(d):
            st["d"] = d
            paint()

        def done(value):
            note.dday = value
            note.draw()
            self.store.save()
            w.destroy()

        w.dday_set = lambda d: pick(d)                       # 시험용
        w.dday_ok = lambda: done(notelogic.ymd(st["d"]))
        self.flat_button(btns, "없애기", lambda: done(None), "danger").pack(side="left", padx=4)
        self.flat_button(btns, "취소", w.destroy).pack(side="left", padx=4)
        self.flat_button(btns, "확인", w.dday_ok, "main").pack(side="left", padx=4)
        paint()
        self.place_window(w, note)

    def open_saves(self):
        """저장 목록 — 쪽지에서 저장 단추를 누를 때마다 남은 기록. 누르면 그 기록 보기."""
        w, box = self.small_window("saves_win", "저장 목록")
        F = "맑은 고딕"
        tk.Label(box, text="저장 단추를 누를 때마다 여기에 기록돼요. 눌러서 불러오세요.", bg=SET_BG, fg=SOFT,
                 font=(F, 8), anchor="w").pack(fill="x", pady=(0, 6))
        frame = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        frame.pack(fill="both", expand=True)
        cv = tk.Canvas(frame, bg=CARD, highlightthickness=0, bd=0, width=330, height=380)
        sb = tk.Scrollbar(frame, command=cv.yview)
        cv.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(cv, bg=CARD)
        cv.create_window(0, 0, window=inner, anchor="nw", width=330)
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        w.bind("<MouseWheel>", lambda e: cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        saves = self.store.data.setdefault("saves", [])
        if not saves:
            tk.Label(inner, text="아직 기록이 없어요.\n쪽지의 저장 단추(분홍 디스켓)를 눌러 보세요.", bg=CARD, fg=SOFT,
                     font=(F, 9), pady=30).pack(fill="x")
        ids = {n.id for n in self.store.notes}
        for i, r in enumerate(saves):
            if i:
                tk.Frame(inner, bg=LINE, height=1).pack(fill="x")
            row = tk.Frame(inner, bg=CARD, padx=12, pady=7, cursor="hand2")
            row.pack(fill="x")
            parts = [tk.Label(row, text=notelogic.title_of(r["text"]), bg=CARD, fg=paper.INK, font=(F, 10, "bold"),
                              anchor="w")]
            pre = notelogic.preview_of(r["text"])
            if pre:
                parts.append(tk.Label(row, text=pre[:36] + ("…" if len(pre) > 36 else ""), bg=CARD, fg="#9a7650",
                                      font=(F, 8), anchor="w"))
            meta = tk.Frame(row, bg=CARD)
            parts.append(meta)
            tk.Label(meta, text=notelogic.fmt_time(r.get("time")), bg=CARD, fg="#c09060", font=(F, 8)).pack(side="left")
            if r.get("noteId") not in ids:
                tk.Label(meta, text="지운 쪽지", bg=CARD, fg="#e07070", font=(F, 8)).pack(side="left", padx=(6, 0))
            for p in parts:
                p.pack(fill="x", anchor="w")
            for wdg in (row, *parts, *meta.winfo_children()):
                wdg.bind("<Button-1>", lambda e, r=r: self.open_record(r))
        self.place_window(w)

    def open_record(self, r):
        """기록 하나 보기 — 새 쪽지로 열기 · 원래 쪽지를 이 내용으로 되돌리기 · 이 기록 지우기."""
        w, box = self.small_window("record_win", notelogic.title_of(r["text"]))
        F = "맑은 고딕"
        tk.Label(box, text=notelogic.fmt_time(r.get("time")) + " 저장", bg=SET_BG, fg="#c09060", font=(F, 8),
                 anchor="w").pack(fill="x")
        tf = tk.Frame(box, bg=paper.INNER, padx=1, pady=1)
        tf.pack(fill="both", expand=True, pady=(6, 10))
        t = tk.Text(tf, bg="#fffdf6", fg=paper.INK, relief="flat", bd=0, wrap="word", font=self.note_font(),
                    width=36, height=10, padx=8, pady=6, highlightthickness=0)
        t.insert("1.0", r["text"])
        t.config(state="disabled")
        t.pack(fill="both", expand=True)
        note = next((n for n in self.store.notes if n.id == r.get("noteId")), None)

        def open_new():
            w.destroy()
            if getattr(self, "saves_win", None) and self.saves_win.winfo_exists():
                self.saves_win.destroy()
            self.new_note(r["text"], immediate=True, fmt=r.get("fmt"))

        def restore():
            notelogic.add_record(self.store.data.setdefault("saves", []), note.id, note.text.get("1.0", "end-1c"),
                                 fmt=note.fmt_dump())
            note.text.delete("1.0", "end")                       # 되돌리기 전 글도 기록에 남겨 둠(위 한 줄)
            note.text.insert("1.0", r["text"])
            note.style_title()
            note.load_fmt(r.get("fmt"))
            note.update_toolbar()
            if note.collapsed:
                note.toggle()
            note.win.deiconify()
            note.win.lift()
            note.focus()
            self.store.save()
            w.destroy()
            if getattr(self, "saves_win", None) and self.saves_win.winfo_exists():
                self.saves_win.destroy()
            Toast(self, "기록으로 되돌렸어요", note.x + note.w / 2, note.y + 4, ms=1600)

        def delete():
            if not self.test and not messagebox.askyesno(APP, "이 기록을 지울까요?", parent=w):
                return
            saves = self.store.data.setdefault("saves", [])
            if r in saves:
                saves.remove(r)
            self.store.save()
            w.destroy()
            if getattr(self, "saves_win", None) and self.saves_win.winfo_exists():
                self.open_saves()

        w.rec_open, w.rec_restore, w.rec_delete = open_new, restore, delete      # 시험용
        btns = tk.Frame(box, bg=SET_BG)
        btns.pack(fill="x")
        self.flat_button(btns, "새 쪽지로 열기", open_new, "main").pack(fill="x", pady=2)
        if note is not None:
            self.flat_button(btns, "원래 쪽지를 이 내용으로 되돌리기", restore).pack(fill="x", pady=2)
        self.flat_button(btns, "이 기록 지우기", delete, "danger").pack(fill="x", pady=2)
        self.place_window(w)

    def set_font(self):
        self.store.data["font"], self.store.data["font_size"] = self.font_var.get(), self.size_var.get()
        for n in self.store.notes:
            n.text.config(font=self.note_font())
            n.style_title()
            n.refresh_fmt()
            n.rules_later()
        self.store.save()

    def raise_notes(self):
        for n in self.store.notes:
            n.win.attributes("-topmost", True)
            n.win.lift()
        self.root.after(80, lambda: [n.win.attributes("-topmost", False) for n in self.store.notes])

    def set_character(self):
        key = self.char_var.get()
        self.store.data["character"] = key
        self.bird.frames = sprite.frames(key)
        self.bird.build(self.scale)
        self.store.save()

    def set_scale(self):
        self.scale = self.scale_var.get()
        self.store.data["bird_scale"] = self.scale
        self.bird.build(self.scale)
        self.store.save()

    def remove(self):
        if messagebox.askyesno(APP, f"{APP}를 이 PC 에서 지울까요?\n\n쓴 쪽지는 지우지 않고 남겨 둬요.\n({self.store.dir})"):
            self.store.save()
            uninstall()
            self.root.destroy()

    def quit(self):
        if self.hotkeys:
            self.hotkeys.stop()
        self.store.save()
        self.root.destroy()


# ---------------------------------------------------------------- 실행
def render(folder):
    root = tk.Tk()
    root.withdraw()
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for name, lst in sprite.frames().items():
        for i, rows in enumerate(lst):
            pixel_image(rows, 4, sprite.PAL).write(str(out / f"{name}{i + 1}.png"), format="png")
    root.destroy()


def selftest():
    """보이지 않게(투명도 0) 띄워서: 쪽지 물어 오기 → 글쓰기 → 저장 → 다시 읽기 → 지우기 → 휘파람."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix="piyak_")
    global DATA_DIR, DATA
    DATA_DIR, DATA = Path(tmp), Path(tmp) / "memos.json"
    os.environ["PIYAK_DATA"] = tmp
    app = App(test=True)
    res = {}

    def s1():
        res["note"] = app.new_note()
        res["carry_state"] = app.bird.state

    def s2():
        n = res["note"]
        res["after_state"] = app.bird.state
        res["note_shown"] = bool(n.win.winfo_viewable())
        res["geom"] = n.win.geometry()
        n.text.insert("1.0", "우유 사기\n3시 전화")

    def s3():
        saved = json.loads(DATA.read_text(encoding="utf-8"))
        res["saved_text"] = saved["notes"][0]["text"] if saved["notes"] else None
        n = res["note"]
        n.text.insert("end", " 저장 단추")
        n.save_now()
        res["save_btn"] = "저장 단추" in json.loads(DATA.read_text(encoding="utf-8"))["notes"][0]["text"]
        res["save_icon"] = n.save_icon_now() == str(app.icons["saved"])
        app.bird.whistle()

    def s4():
        res["whistle_state"] = app.bird.state
        app.open_settings()
        app.font_var.set("굴림")
        app.size_var.set(13)
        app.set_font()
        res["font_applied"] = str(res["note"].text.cget("font"))
        res["font_saved"] = json.loads(DATA.read_text(encoding="utf-8")).get("font")
        app.char_var.set("police")
        app.set_character()
        res["character_saved"] = json.loads(DATA.read_text(encoding="utf-8")).get("character")
        # 경찰 뺀 판은 police 를 골라도 보통 병아리로 그려져야 함
        res["police_frames"] = (app.bird.frames["stand"][0][2].count("D") > 0) != sprite.NO_POLICE
        res["settings_open"] = app.settings_win.winfo_exists()
        f = DATA_DIR / "내보내기 시험.txt"
        res["note"].save_file(str(f))
        res["file_written"] = f.read_text(encoding="utf-8").startswith("우유 사기")
        res["note"].text.insert("end", " 더")
        res["note"].save_now()
        res["linked_ctrl_s"] = f.read_text(encoding="utf-8").endswith(" 더")
        g = DATA_DIR / "옛 파일.txt"
        g.write_bytes("한글 cp949 파일\r\n둘째 줄".encode("cp949"))
        n2 = app.load_file(str(g))
        res["loaded_text"] = n2.text.get("1.0", "end-1c") if n2 else None
        res["loaded_path_saved"] = any(x.get("path") == str(g) for x in json.loads(DATA.read_text(encoding="utf-8"))["notes"])
        res["same_file_again"] = app.load_file(str(g)) is n2
        n2.delete()
        res["note"].set_color("sky")                     # 쪽지 색: 저장 → 다시 불러와도 그대로인지 아래에서 확인
        res["color_saved"] = json.loads(DATA.read_text(encoding="utf-8"))["notes"][0].get("color")
        other = Path(tmp) / "다른 폴더"
        res["move_ok"] = app.change_data_dir(str(other))
        res["moved_file"] = (other / "memos.json").exists() and app.store.dir == other
        res["load_back"] = app.change_data_dir(tmp, choice="load") and app.store.dir == Path(tmp)
        res["notes_after_load"] = len(app.store.notes)
        res["note"] = app.store.notes[0]                 # 다시 불러온 쪽지로 이어서 시험
        res["color_loaded"] = (res["note"].color, res["note"].text.cget("bg") == paper.COLORS["sky"]["paper"])
        app.open_guide()
        res["guide_open"] = bool(app.guide_win.winfo_exists())
        n3 = app.new_note("단축키", immediate=True)
        res["immediate_note"] = n3 is not None and n3 in app.store.notes
        app.root.after(300, lambda: res.__setitem__("immediate_shown", bool(n3.win.winfo_viewable())))
        app.root.after(350, n3.delete)
        res["note_count"] = len(app.store.notes)
        res["note"].delete()
        res["after_delete"] = len(json.loads(DATA.read_text(encoding="utf-8"))["notes"])
        b = app.bird                                     # 쉬는 몸짓: 졸기 → 누르면 깨서 기지개 · 가만히 있기 15초 뒤 졸기
        b.flight, b.perch = None, None
        b.doze()
        b.fi = 39
        b.step()                                         # fi 40 → Z 하나 떠오름
        res["doze"] = b.state
        b.single_click()
        res["wake"] = b.state
        app.pause_var.set(True)
        b.set_paused()
        b.state, b.idle = "stand", DOZE_AFTER - 1
        b.step()
        res["paused_doze"] = b.state
        app.pause_var.set(False)
        b.set_paused()
        res["unpaused"] = b.state
        b.state, b.timer = "peck", 2
        b.step(); b.step()
        res["peck_done"] = b.state
        app.scale_var.set(4)
        app.set_scale()
        res["scale4"] = (b.w == sprite.GW * 4, json.loads(DATA.read_text(encoding="utf-8")).get("bird_scale"))
        app.scale_var.set(2)
        app.set_scale()
        app.bird.take_off()
        res["takeoff_state"] = app.bird.state
        # 2.5: 위치 고정(저장 · 놓은 자리 그대로) · 재우기 · 잠시 숨기기 · 날아다니는 정도 · 하트
        b.flight, b.perch = None, None
        app.pause_var.set(True)
        b.set_paused()
        res["still_saved"] = app.store.data.get("still")
        b.press, b.x, b.y, b.state = (0, 0, 300, 200, True), 300, 200, "drag"
        b.on_release(None)
        res["still_drop"] = (b.state, int(b.y), app.store.data.get("rest"))
        b.step()
        res["still_stays"] = int(b.y)
        app.pause_var.set(False)
        b.set_paused()
        b.flight = None
        b.sleep()
        b.timer = 0
        b.step()
        res["sleep_stays"] = (b.state, b.sleeping)
        b.single_click()
        res["sleep_wake"] = (b.state, b.sleeping)
        app.hide_for(5, "5분")
        res["hidden"] = (app.hide_until > time.time(), b.root.state(), "hide_until" in app.store.data)
        app.unhide()
        res["unhidden"] = (app.hide_until, b.root.state())
        app.fly_var.set(0)
        app.set_fly()
        res["fly_saved"] = json.loads(DATA.read_text(encoding="utf-8")).get("fly")
        Heart(app, 100, 100)
        res["heart"] = app.hearts == 1
        # 2.6: 제목 굵게 · 체크리스트 · 디데이 · 저장 목록
        from datetime import date, timedelta
        nn = app.new_note("장보기", immediate=True)
        t = nn.text
        res["title_tag"] = [str(i) for i in t.tag_ranges("title")]
        t.mark_set("insert", "1.end")
        nn.toggle_boxes()                               # 제목 줄에서 누르면 아랫줄에 ☐
        t.insert("insert", "우유")
        r1 = nn.on_return()
        r2 = nn.on_return()                             # 빈 ☐ 줄에서 엔터 → ☐ 사라짐
        res["checklist"] = (t.get("1.0", "end-1c"), r1, r2)
        t.mark_set("insert", "2.0")
        nn.click_mark()
        res["check_click"] = t.get("2.0", "2.end")
        t.mark_set("insert", "1.end")
        res["title_enter"] = nn.on_return()             # 제목 줄은 보통 엔터(None)
        app.open_dday(nn)
        app.dday_win.dday_set(date.today() + timedelta(days=3))
        app.dday_win.dday_ok()
        nn.draw()
        saved = json.loads(DATA.read_text(encoding="utf-8"))
        res["dday"] = (nn.dday, next(x.get("dday") for x in saved["notes"] if x["id"] == nn.id),
                       bool(nn.canvas.find_withtag("dd")), notelogic.dday_info(nn.dday)[0])
        before = len(app.store.data["saves"])
        nn.save_now()
        nn.save_now()                                   # 같은 내용은 한 번만
        t.insert("end", "\n계란")
        nn.save_now()
        res["saves"] = len(app.store.data["saves"]) - before
        app.open_saves()
        res["saves_win"] = bool(app.saves_win.winfo_exists())
        rec = app.store.data["saves"][1]                # 「계란」 넣기 전 기록
        app.open_record(rec)
        app.record_win.rec_restore()
        res["restored"] = t.get("1.0", "end-1c") == rec["text"]
        app.open_record(app.store.data["saves"][0])
        n_before = len(app.store.notes)
        app.record_win.rec_open()
        res["rec_open"] = len(app.store.notes) == n_before + 1
        k = len(app.store.data["saves"])
        app.open_record(app.store.data["saves"][0])
        app.record_win.rec_delete()
        res["rec_delete"] = len(json.loads(DATA.read_text(encoding="utf-8"))["saves"]) == k - 1
        # 2.7: 메모장 위에 앉아 있기 · 위치 고정과 같이 못 씀 · 작업표시줄 밑으로 안 내려감
        target = app.new_note("앉을 쪽지", immediate=True)
        for _ in range(20):
            app.root.update()
        app.last_note = target
        b.flight, b.perch, b.state, b.timer = None, None, "stand", 100
        b.web = False
        app.sit_var.set(True)
        b.set_sit()
        for _ in range(400):
            b.step()
            app.root.update()
        res["sit_on_note"] = (b.perch is not None and b.perch[1] is target, b.state)
        for _ in range(300):                             # 앉아 있는 동안 날아가지 않음
            b.timer = min(b.timer, 0)
            b.step()
            app.root.update()
        res["sit_stays"] = b.perch is not None and b.perch[1] is target
        target.x, target.y = 700, 300
        target.apply()
        app.root.update()
        b.state = "perch"
        b.step()
        res["sit_follows_note"] = abs(b.y - (300 - 28 * b.scale)) < 2
        app.pause_var.set(True)
        b.set_paused()
        res["sit_vs_still"] = (app.sit_var.get(), b.sit, app.store.data.get("sit_note"), b.paused)
        app.sit_var.set(True)
        b.set_sit()
        res["still_vs_sit"] = (app.pause_var.get(), b.paused, app.store.data.get("still"))
        app.sit_var.set(False)
        b.set_sit()
        res["sit_off"] = (b.sit, app.store.data.get("sit_note"))
        low = app.new_note("낮은 쪽지", immediate=True)       # 작업표시줄 근처 쪽지 위에도 작업표시줄 밑으론 안 내려감
        low.y = work_area()[3] + 10
        low.apply()
        app.root.update()
        b.flight = None
        b.fly_to(*b.perch_spot("note", low), lambda: b.land("note", low))
        worst = 0
        for _ in range(400):
            b.step()
            app.root.update()
            worst = max(worst, b.root.winfo_rooty() + b.h - work_area()[3])
        res["taskbar_clear"] = worst <= 0
        # 3.0: 글자 서식(굵게 · 크기 · 색) · 저장 · 불러오기 · 서식 지우기 · 줄 맞춤 · ☐ 가 서식을 안 지움
        fn = app.new_note("서식 시험\n굵게 쓸 글\n끝", immediate=True)
        for _ in range(30):
            app.root.update()
        ft = fn.text
        ft.tag_add("sel", "2.0", "2.end")
        fn.toggle_fmt("b")
        fn.set_format(z=6)
        fn.set_format(c="#d94848")
        ft.tag_remove("sel", "1.0", "end")
        want = ["fmt:1:0:6", "fmt:c#d94848"]
        res["fmt_apply"] = sorted(x for x in ft.tag_names("2.0") if x.startswith("fmt:")) == sorted(want)
        saved_fmt = fn.dump()["fmt"]
        fn2 = app.new_note(fn.dump()["text"], immediate=True, fmt=saved_fmt)
        for _ in range(30):
            app.root.update()
        res["fmt_reload"] = sorted(x for x in fn2.text.tag_names("2.0") if x.startswith("fmt:")) == sorted(want)
        ft.mark_set("insert", "2.2")
        fn.toggle_boxes()
        res["fmt_keeps_box"] = (ft.get("2.0", "2.2"), sorted(x for x in ft.tag_names("2.4") if x.startswith("fmt:")) == sorted(want))
        fn.draw_rules()
        app.root.update()
        ys = {int(r.place_info()["y"]) for r in fn.rules if r.winfo_manager()}
        res["fmt_rules"] = all(ft.dlineinfo(f"{r}.0")[1] + ft.dlineinfo(f"{r}.0")[3] - 1 in ys for r in (1, 2, 3))
        ft.tag_add("sel", "2.0", "2.end")
        fn.clear_format()
        ft.tag_remove("sel", "1.0", "end")
        res["fmt_clear"] = [x for x in ft.tag_names("2.3") if x.startswith("fmt:")] == []
        # 3.0.1: 서식 막대를 마우스로 눌렀을 때(함수를 직접 부르지 않고 진짜 클릭 이벤트로) — 단추 이름을 제대로 읽는지
        fn.draw_toolbar()
        app.root.update()
        cv = fn.canvas
        names = {}
        for tag in ("fb", "fi", "fu", "fc", "fh", "fhm", "fz"):
            x0, y0, x1, y1 = cv.bbox(next(i for i in cv.find_withtag(tag) if cv.type(i) == "text"))
            cv.event_generate("<Motion>", x=int((x0 + x1) / 2), y=int((y0 + y1) / 2))
            app.root.update()
            names[tag] = fn.hit(type("E", (), {"x": 0, "y": 0})())
        res["fmt_bar_hit"] = names == {k: k for k in names}
        ft.tag_add("sel", "3.0", "3.end")
        bx0, by0, bx1, by1 = cv.bbox(next(i for i in cv.find_withtag("fb") if cv.type(i) == "text"))
        px, py = int((bx0 + bx1) / 2), int((by0 + by1) / 2)
        cv.event_generate("<Motion>", x=px, y=py)
        cv.event_generate("<ButtonPress-1>", x=px, y=py)
        cv.event_generate("<ButtonRelease-1>", x=px, y=py)
        app.root.update()
        res["fmt_bar_click_bold"] = any(x.startswith("fmt:1") for x in ft.tag_names("3.0"))
        ft.tag_remove("sel", "1.0", "end")

        # 3.2: 형광펜 — 서식 막대 단추를 진짜 클릭 → 칠하기 · 다시 클릭 → 지우기 · Ctrl+H · 저장 뒤 다시 읽어도 남음
        ft.tag_add("sel", "2.0", "2.2")
        hx0, hy0, hx1, hy1 = cv.bbox(next(i for i in cv.find_withtag("fh") if cv.type(i) == "text"))
        hx, hy = int((hx0 + hx1) / 2), int((hy0 + hy1) / 2)
        for _ in range(2):
            cv.event_generate("<Motion>", x=hx, y=hy)
            cv.event_generate("<ButtonPress-1>", x=hx, y=hy)
            cv.event_generate("<ButtonRelease-1>", x=hx, y=hy)
            app.root.update()
            res.setdefault("hl_click", []).append([x for x in ft.tag_names("2.0") if x.startswith("fmt:h")])
        res["hl_click"] = res["hl_click"] == [["fmt:h" + notelogic.HL_DEFAULT], []]
        ft.focus_force()
        ft.focus_set()
        ft.event_generate("<Control-h>")
        app.root.update()
        res["hl_ctrl_h"] = ("fmt:h" + notelogic.HL_DEFAULT in ft.tag_names("2.1"), ft.get("2.0", "2.2") != "")
        fn.set_highlight("#b3e2ff")
        res["hl_color"] = ("fmt:h#b3e2ff" in ft.tag_names("2.0") and fn.hl_color == "#b3e2ff"
                           and app.store.data.get("hl_color") == "#b3e2ff")
        res["hl_sel_on_top"] = ft.tag_names("2.0").index("sel") > ft.tag_names("2.0").index("fmt:h#b3e2ff")
        dumped = fn.fmt_dump()
        ft.tag_remove("sel", "1.0", "end")
        fn.load_fmt([])
        fn.load_fmt(dumped)
        res["hl_reload"] = "fmt:h#b3e2ff" in ft.tag_names("2.0")

        # 3.1: 글 아래 빈 줄을 마우스로 누르면 그 줄에서 바로 쓰기(진짜 클릭 이벤트로)
        pn = app.new_note("제목\n둘째 줄", immediate=True)
        for _ in range(60):                                         # 쪽지가 다 펼쳐질 때까지 기다린 뒤에 누름
            app.root.update()
            app.root.after(20)
        pn.collapsed = False
        pn.h = 330
        pn.apply()
        for _ in range(30):
            app.root.update()
        pt = pn.text
        info = pt.dlineinfo("end-1c")
        base = int(pt.tk.call("font", "metrics", pt.cget("font"), "-linespace")) + GAP
        cy = info[1] + info[3] + base * 2 + base // 2              # 글 끝 아래 셋째 빈 줄 한가운데
        pt.event_generate("<ButtonPress-1>", x=30, y=cy)
        res["blank_press_now"] = pt.index("insert")                 # 손을 떼기 전에 벌써 그 줄(다른 줄에 갔다 오지 않음)
        pt.event_generate("<ButtonRelease-1>", x=30, y=cy)
        app.root.update()
        res["blank_click_row"] = (pt.index("insert"), pt.get("1.0", "end-1c") == "제목\n둘째 줄\n\n\n")
        y1 = pt.dlineinfo("1.0")[1] + 3                              # 아무것도 안 쓰고 첫 줄을 누르면 붙인 줄은 다시 떨어짐
        pt.event_generate("<ButtonPress-1>", x=10, y=y1)
        pt.event_generate("<ButtonRelease-1>", x=10, y=y1)
        app.root.update()
        res["blank_click_undo"] = pt.get("1.0", "end-1c") == "제목\n둘째 줄"
        pt.event_generate("<ButtonPress-1>", x=30, y=cy)
        pt.event_generate("<ButtonRelease-1>", x=30, y=cy)
        app.root.update()
        pt.insert("insert", "다섯째")                                  # 쓰면 남음
        pt.event_generate("<ButtonPress-1>", x=10, y=y1)
        pt.event_generate("<ButtonRelease-1>", x=10, y=y1)
        app.root.update()
        res["blank_click_keep"] = pt.get("1.0", "end-1c") == "제목\n둘째 줄\n\n\n다섯째"
        mid = pt.dlineinfo("2.0")
        pt.event_generate("<ButtonPress-1>", x=200, y=mid[1] + mid[3] // 2)   # 글이 있는 줄 끝 오른쪽 → 그 줄 끝(줄 안 늘어남)
        res["row_press_now"] = pt.index("insert") == pt.index("2.end")
        pt.event_generate("<ButtonRelease-1>", x=200, y=mid[1] + mid[3] // 2)
        app.root.update()
        res["text_click_same"] = (pt.index("insert") == pt.index("2.end"), pt.get("1.0", "end-1c").count("\n") == 4)

        # 3.2.2: 쪽지 테두리 네 변 · 네 모서리를 잡고 크기 조절(진짜 마우스 이벤트로)
        pn.x, pn.y, pn.w, pn.h = 400, 200, 300, 340
        pn.apply()
        for _ in range(10):
            app.root.update()
        pc = pn.canvas

        def drag(cx, cy, dx, dy):
            rx, ry = pc.winfo_rootx() + cx, pc.winfo_rooty() + cy
            pc.event_generate("<Motion>", x=cx, y=cy, rootx=rx, rooty=ry)
            pc.event_generate("<ButtonPress-1>", x=cx, y=cy, rootx=rx, rooty=ry)
            pc.event_generate("<B1-Motion>", x=cx + dx, y=cy + dy, rootx=rx + dx, rooty=ry + dy)
            pc.event_generate("<ButtonRelease-1>", x=cx + dx, y=cy + dy, rootx=rx + dx, rooty=ry + dy)
            for _ in range(5):
                app.root.update()
            return pn.x, pn.y, pn.w, pn.h
        res["edge_hit"] = [pn.edge_at(*p) for p in ((3, 170), (297, 170), (150, 3), (150, 337), (3, 3), (297, 3),
                                                   (3, 337), (290, 330), (150, 170))]
        res["edge_left"] = drag(3, 170, -30, 0) == (370, 200, 330, 340)          # 왼쪽 변: 오른쪽 끝은 그대로
        res["edge_top"] = drag(150, 3, 0, -20) == (370, 180, 330, 360)           # 위쪽 변: 아래쪽 끝은 그대로
        res["edge_right_bottom"] = drag(326, 356, 25, 15) == (370, 180, 355, 375)
        res["edge_min"] = drag(3, 170, 400, 0)[2] == MIN_W                       # 너무 줄이면 최소 폭에서 멈춤
        pc.event_generate("<Motion>", x=3, y=170)
        app.root.update()
        res["edge_cursor"] = str(pc.cget("cursor"))

        # 3.2.3: 끄는 동안엔 테두리선 창만 따라가고(쪽지는 그대로), 손을 떼면 쪽지가 그 크기로
        w0 = pn.win.winfo_width()
        cy0 = pn.h // 2
        rx, ry = pc.winfo_rootx() + w0 - 3, pc.winfo_rooty() + cy0
        pc.event_generate("<Motion>", x=w0 - 3, y=cy0, rootx=rx, rooty=ry)
        pc.event_generate("<ButtonPress-1>", x=w0 - 3, y=cy0, rootx=rx, rooty=ry)
        pc.event_generate("<B1-Motion>", x=w0 + 47, y=cy0, rootx=rx + 50, rooty=ry)
        for _ in range(5):
            app.root.update()
        during = (pn.ghost is not None and pn.ghost.winfo_width() == w0 + 50, pn.win.winfo_width() == w0)
        pc.event_generate("<ButtonRelease-1>", x=w0 + 47, y=cy0, rootx=rx + 50, rooty=ry)
        for _ in range(5):
            app.root.update()
        res["resize_ghost"] = (during, pn.ghost is None, pn.win.winfo_width() == w0 + 50)
        app.root.after(800, app.root.destroy)

    app.root.after(300, s1)
    app.root.after(300 + 90 * TICK * 2, s2)
    app.root.after(300 + 90 * TICK * 2 + 1200, s3)
    app.root.after(300 + 90 * TICK * 2 + 1600, s4)
    app.root.after(300 + 90 * TICK * 2 + 120000, app.root.destroy)   # 보통은 s4 끝에서 닫음(아래)
    app.root.mainloop()
    for k, v in res.items():
        print(k, "=", v)


def main():
    dpi_aware()
    if len(sys.argv) >= 3 and sys.argv[1] == "--render":
        render(sys.argv[2])
        return
    if len(sys.argv) >= 2 and sys.argv[1] == "--selftest":
        selftest()
        return
    if getattr(sys, "frozen", False) and not installed() and not STORE:   # 설치 파일로 처음 실행(스토어 판은 윈도우가 설치)
        root = tk.Tk()
        root.withdraw()
        yes = messagebox.askyesno(APP, f"{APP}를 이 PC 에 설치할까요?\n\n"
                                       "· 바탕화면과 시작 메뉴에 바로가기를 만들어요\n"
                                       "· 컴퓨터를 켤 때 자동으로 나와요(메뉴에서 끌 수 있어요)\n"
                                       "· 관리자 권한은 필요 없어요\n\n"
                                       "[아니요]를 누르면 설치 없이 이번만 실행해요.")
        if yes:
            ok = install(root)
            root.destroy()
            if ok:
                return
        else:
            root.destroy()
    if not single_instance():
        return
    first = not read_config().get("data_dir")
    if first:
        if (DATA_DIR / "memos.json").exists():              # 전부터 쓰던 사람은 묻지 않고 원래 자리
            write_config(data_dir=str(DATA_DIR))
        else:
            write_config(data_dir=str(ask_first_folder()))
    app = App()
    if first and getattr(sys, "frozen", False):
        app.root.after(1500, app.open_guide)               # 처음 한 번 사용 설명서 보여 주기
    app.root.mainloop()


def ask_first_folder() -> Path:
    """처음 실행: 쪽지를 저장할 폴더를 고른다(그냥 닫으면 추천 폴더)."""
    suggest = shell_folder(0x05, Path.home() / "Documents") / APP
    root = tk.Tk()
    root.title(f"{APP} — 저장 폴더")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    cream, ink, gold = paper.PAPER, paper.INK, paper.OUTER
    root.config(bg=gold)
    box = tk.Frame(root, bg=cream, padx=20, pady=16)
    box.pack(padx=3, pady=3)
    chosen = {"dir": suggest}
    tk.Label(box, text="쪽지를 어디에 저장할까요?", bg=cream, fg=ink, font=("맑은 고딕", 12, "bold")).pack(anchor="w")
    tk.Label(box, text="잘 모르겠으면 그냥 [여기에 저장]을 누르세요.\n나중에 「설정」에서 언제든 바꿀 수 있어요.",
             bg=cream, fg=ink, font=("맑은 고딕", 9), justify="left").pack(anchor="w", pady=(4, 8))
    lb = tk.Label(box, text=str(suggest), bg="#fffdf6", fg=ink, font=("맑은 고딕", 9), anchor="w", justify="left",
                  wraplength=360, padx=6, pady=4, relief="solid", bd=1, width=48)
    lb.pack(fill="x")

    def other():
        d = filedialog.askdirectory(parent=root, title="쪽지 저장 폴더 고르기", initialdir=str(suggest.parent), mustexist=False)
        if d:
            if writable(Path(d)):
                chosen["dir"] = Path(d)
                lb.config(text=d)
            else:
                messagebox.showwarning(APP, "이 폴더에는 저장할 수 없어요. 다른 폴더를 골라 주세요.", parent=root)

    def ok():
        if not writable(chosen["dir"]):
            chosen["dir"] = DATA_DIR
        root.destroy()

    bf = tk.Frame(box, bg=cream)
    bf.pack(pady=(12, 0))
    tk.Button(bf, text="다른 폴더 고르기…", command=other, bg="#fff3d6", fg=ink, relief="flat", activebackground=gold,
              font=("맑은 고딕", 10), padx=10, cursor="hand2").pack(side="left", padx=4)
    tk.Button(bf, text="여기에 저장", command=ok, bg=gold, fg=ink, relief="flat", activebackground=paper.BTN,
              font=("맑은 고딕", 10, "bold"), padx=14, cursor="hand2").pack(side="left", padx=4)
    root.protocol("WM_DELETE_WINDOW", ok)
    root.update_idletasks()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"+{(sw - root.winfo_reqwidth()) // 2}+{(sh - root.winfo_reqheight()) // 3}")
    root.mainloop()
    return chosen["dir"]


if __name__ == "__main__":
    main()
