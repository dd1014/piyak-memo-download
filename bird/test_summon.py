"""점검: ① 두 번 클릭 알아채기(가짜 입력) ② 부르면 새가 그 자리로 와서 기다리다 떠나는가 ③ 기다리다 휘파람."""
import os
import tempfile

os.environ["PIYAK_DATA"] = tempfile.mkdtemp(prefix="piyak_summon_")
import icons  # noqa: E402
import memo_bird  # noqa: E402

res = {}
w = icons.DoubleClickWatcher()
desk, other = (lambda: True), (lambda: False)
seq = [(True, 100, 100, 0.00, desk), (False, 100, 100, 0.05, desk), (True, 101, 100, 0.20, desk)]
res["double_on_desktop"] = [w.feed(*a) for a in seq][-1]
w = icons.DoubleClickWatcher()
seq = [(True, 100, 100, 0.00, desk), (False, 100, 100, 0.05, desk), (True, 100, 100, 2.00, desk)]
res["too_slow"] = [w.feed(*a) for a in seq][-1]
w = icons.DoubleClickWatcher()
seq = [(True, 100, 100, 0.00, desk), (False, 100, 100, 0.05, desk), (True, 300, 100, 0.20, desk)]
res["too_far"] = [w.feed(*a) for a in seq][-1]
w = icons.DoubleClickWatcher()
seq = [(True, 100, 100, 0.00, other), (False, 100, 100, 0.05, other), (True, 100, 100, 0.20, other)]
res["not_desktop"] = [w.feed(*a) for a in seq][-1]
x, y = icons.cursor_pos()
res["desktop_at_cursor_runs"] = isinstance(icons.desktop_at(x, y), bool)

memo_bird.dpi_aware()
app = memo_bird.App(test=True)
bird = app.bird
cx, cy = 700, 400


def go():
    bird.take_off()
    app.root.after(300, lambda: (bird.summon(cx, cy), app.root.after(1800, check)))


def check():
    res["state_after_summon"] = bird.state
    res["near_cursor"] = abs(bird.x + bird.w / 2 - cx) < 3 and abs(bird.y + bird.h * 0.55 - cy) < bird.scale * 2 + 3
    bird.whistle()
    app.root.after(3200, after_whistle)


def after_whistle():
    res["back_to_hover_after_whistle"] = bird.state
    res["still_near"] = abs(bird.x + bird.w / 2 - cx) < 3
    bird.timer = 1
    app.root.after(200, lambda: (res.__setitem__("leaves_after_wait", bird.state), app.root.destroy()))


app.root.after(300, go)
app.root.mainloop()
for k, v in res.items():
    print(k, "=", v)
