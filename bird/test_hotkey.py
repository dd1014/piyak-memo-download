"""점검: 단축키가 등록되는가 · Ctrl+Alt+P 신호가 오면 바로 새 쪽지가 열리는가(키를 실제로 누르지 않고 신호만 흉내)."""
import os
import tempfile

os.environ["PIYAK_DATA"] = tempfile.mkdtemp(prefix="piyak_hotkey_")
import hotkey  # noqa: E402
import memo_bird  # noqa: E402

memo_bird.dpi_aware()
app = memo_bird.App(test=True)
app.hotkeys = hotkey.Hotkeys()          # 시험 모드에서도 단축키 스레드만 켬
app.root.after(15, app.poll_mouse)
res = {}


def fire():
    res["registered"] = dict(app.hotkeys.ok)
    hotkey.user32.PostThreadMessageW(app.hotkeys.tid, hotkey.WM_HOTKEY, hotkey.ID_CTRL_ALT_P, 0)
    app.root.after(700, check)


def check():
    res["notes_after_hotkey"] = len(app.store.notes)
    if app.store.notes:
        n = app.store.notes[0]
        res["shown"] = bool(n.win.winfo_viewable())
        res["bird_going_to_note"] = app.bird.state in ("fly", "perch")
    app.quit()


app.root.after(500, fire)
app.root.mainloop()
print(res)
