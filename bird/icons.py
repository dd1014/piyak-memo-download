"""바탕화면 아이콘 위치 읽기 — 탐색기 바탕화면 목록(SysListView32)에서 아이콘 칸 좌표를 가져온다.

desktop_icons() → [(left, top, right, bottom), ...]  화면 좌표(픽셀), 창에 가려진 아이콘은 뺀다.
읽기만 한다(아이콘을 옮기거나 바꾸지 않음).
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.FindWindowW.restype = wt.HWND
user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowExW.restype = wt.HWND
user32.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
user32.SendMessageW.restype = ctypes.c_ssize_t
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_void_p]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
user32.WindowFromPoint.restype = wt.HWND
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.IsWindowVisible.argtypes = [wt.HWND]
EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [EnumProc, wt.LPARAM]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.VirtualAllocEx.restype = ctypes.c_void_p
kernel32.VirtualAllocEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD]
kernel32.VirtualFreeEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD]
kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
kernel32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
kernel32.CloseHandle.argtypes = [wt.HANDLE]

LVM_GETITEMCOUNT = 0x1004
LVM_GETITEMRECT = 0x100E
LVIR_ICON = 1


def desktop_listview():
    """바탕화면 아이콘 목록 창. 배경 슬라이드쇼 등으로 WorkerW 아래에 있을 때도 찾는다."""
    progman = user32.FindWindowW("Progman", None)
    view = user32.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
    if not view:
        found = []

        def cb(hwnd, _):
            v = user32.FindWindowExW(hwnd, None, "SHELLDLL_DefView", None)
            if v:
                found.append(v)
                return False
            return True
        user32.EnumWindows(EnumProc(cb), 0)
        view = found[0] if found else None
    if not view:
        return None
    return user32.FindWindowExW(view, None, "SysListView32", None)


def desktop_icons(only_visible=True):
    lv = desktop_listview()
    if not lv or not user32.IsWindowVisible(lv):
        return []
    count = user32.SendMessageW(lv, LVM_GETITEMCOUNT, 0, None)
    if count <= 0:
        return []
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(lv, ctypes.byref(pid))
    proc = kernel32.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid.value)
    if not proc:
        return []
    out = []
    mem = kernel32.VirtualAllocEx(proc, None, ctypes.sizeof(wt.RECT), 0x3000, 0x04)
    try:
        if not mem:
            return []
        for i in range(min(count, 300)):
            r = wt.RECT(LVIR_ICON, 0, 0, 0)
            kernel32.WriteProcessMemory(proc, mem, ctypes.byref(r), ctypes.sizeof(r), None)
            if not user32.SendMessageW(lv, LVM_GETITEMRECT, i, mem):
                continue
            kernel32.ReadProcessMemory(proc, mem, ctypes.byref(r), ctypes.sizeof(r), None)
            p1, p2 = wt.POINT(r.left, r.top), wt.POINT(r.right, r.bottom)
            user32.ClientToScreen(lv, ctypes.byref(p1))
            user32.ClientToScreen(lv, ctypes.byref(p2))
            rect = (p1.x, p1.y, p2.x, p2.y)
            if only_visible and not uncovered(lv, rect):
                continue
            out.append(rect)
    finally:
        if mem:
            kernel32.VirtualFreeEx(proc, mem, 0, 0x8000)
        kernel32.CloseHandle(proc)
    return out


def uncovered(lv, rect):
    """아이콘 윗부분 가운데가 다른 창에 가려지지 않았는가."""
    x = (rect[0] + rect[2]) // 2
    for y in (rect[1] + 2, (rect[1] + rect[3]) // 2):
        h = user32.WindowFromPoint(wt.POINT(x, y))
        if h != lv:
            return False
    return True


user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]


def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, buf, 64)
    return buf.value


def desktop_at(x, y) -> bool:
    """이 점이 바탕화면(다른 창·쪽지·새가 아닌 곳)인가."""
    h = user32.WindowFromPoint(wt.POINT(int(x), int(y)))
    if not h:
        return False
    root = user32.GetAncestor(h, 2)                    # GA_ROOT
    return class_name(root) in ("Progman", "WorkerW")


def on_icon(x, y) -> bool:
    """이 점이 바탕화면 아이콘(그림 + 아래 이름 자리) 위인가."""
    try:
        rects = desktop_icons(only_visible=False)
    except Exception:
        return False
    return any(l - 4 <= x <= r + 4 and t - 4 <= y <= b + 44 for l, t, r, b in rects)


def left_button_down() -> bool:
    return bool(user32.GetAsyncKeyState(0x01) & 0x8000)


def cursor_pos():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def double_click_limits():
    """(두 번 클릭 시간 초, 허용 거리 px) — 윈도우 설정값."""
    return user32.GetDoubleClickTime() / 1000.0, max(user32.GetSystemMetrics(36), user32.GetSystemMetrics(37), 4)


class DoubleClickWatcher:
    """마우스 왼쪽 단추를 짧게 자주 살펴 바탕화면 두 번 클릭을 알아챈다(전역 훅 없이)."""

    def __init__(self):
        self.was_down = False
        self.last = None                                   # (시각, x, y) 바탕화면 첫 클릭

    def feed(self, down, x, y, now, is_desktop):
        """단추 상태 한 번 넣기 → 바탕화면 두 번 클릭이 끝났으면 True."""
        pressed = down and not self.was_down
        self.was_down = down
        if not pressed:
            return False
        if not is_desktop():
            self.last = None
            return False
        limit_t, limit_d = double_click_limits()
        if self.last and now - self.last[0] <= limit_t and abs(x - self.last[1]) <= limit_d and abs(y - self.last[2]) <= limit_d:
            self.last = None
            return True
        self.last = (now, x, y)
        return False


if __name__ == "__main__":
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    icons = desktop_icons(only_visible=False)
    print("전체", len(icons), icons[:5])
    print("보이는 것", len(desktop_icons()))
