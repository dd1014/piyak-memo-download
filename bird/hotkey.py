"""전역 단축키 — Ctrl+P(바탕화면·삐약메모 창에서만) · Ctrl+Alt+P(어디서나) → 새 쪽지.

다른 프로그램이 맨 앞일 때 Ctrl+P 를 누르면 그 프로그램에 Ctrl+P 를 그대로 다시 보내서 인쇄가 원래대로 된다.
단축키는 따로 도는 스레드의 메시지 줄에서 받고, 결과는 queue 로 tk 쪽에 넘긴다(tk 는 15ms 마다 꺼내 봄).
"""
from __future__ import annotations

import ctypes
import os
import queue
import threading
import time
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.GetForegroundWindow.restype = wt.HWND
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
VK_P = 0x50
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
ID_CTRL_P, ID_CTRL_ALT_P = 1, 2


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]


def ours_or_desktop() -> bool:
    """맨 앞 창이 바탕화면이거나 삐약메모(이 프로그램) 창인가."""
    h = user32.GetForegroundWindow()
    if not h:
        return True
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    if pid.value == os.getpid():
        return True
    buf = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(user32.GetAncestor(h, 2), buf, 64)
    return buf.value in ("Progman", "WorkerW", "Shell_TrayWnd")


def send_p():
    """P 키 누름·뗌을 보낸다(사용자가 Ctrl 을 누르고 있으므로 앞 프로그램은 Ctrl+P 를 받는다)."""
    arr = (INPUT * 2)()
    for i, flags in enumerate((0, 0x0002)):          # 0 = 누름, KEYEVENTF_KEYUP
        arr[i].type = 1                               # INPUT_KEYBOARD
        arr[i].ki = KEYBDINPUT(VK_P, 0, flags, 0, 0)
    user32.SendInput(2, arr, ctypes.sizeof(INPUT))


class Hotkeys:
    def __init__(self):
        self.events: queue.Queue[str] = queue.Queue()
        self.ok = {}
        self.tid = None
        self.th = threading.Thread(target=self.run, daemon=True)
        self.th.start()

    def register_ctrl_p(self):
        self.ok["ctrl_p"] = bool(user32.RegisterHotKey(None, ID_CTRL_P, MOD_CONTROL | MOD_NOREPEAT, VK_P))

    def run(self):
        self.tid = kernel32.GetCurrentThreadId()
        self.register_ctrl_p()
        self.ok["ctrl_alt_p"] = bool(user32.RegisterHotKey(None, ID_CTRL_ALT_P, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_P))
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message != WM_HOTKEY:
                continue
            if msg.wParam == ID_CTRL_ALT_P:
                self.events.put("new")
            elif msg.wParam == ID_CTRL_P:
                if ours_or_desktop():
                    self.events.put("new")
                else:                                 # 다른 프로그램의 인쇄는 그대로 돌려준다
                    user32.UnregisterHotKey(None, ID_CTRL_P)
                    send_p()
                    time.sleep(0.05)
                    self.register_ctrl_p()
        user32.UnregisterHotKey(None, ID_CTRL_P)
        user32.UnregisterHotKey(None, ID_CTRL_ALT_P)

    def stop(self):
        if self.tid:
            user32.PostThreadMessageW(self.tid, WM_QUIT, 0, 0)
