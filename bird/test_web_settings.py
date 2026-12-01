"""점검: ① 브라우저가 앞이면 새가 바닥으로 내려와 날지 않는가 ② 설정 창 모양 찍기(임시 저장 폴더)."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["PIYAK_DATA"] = tempfile.mkdtemp(prefix="piyak_web_")
import memo_bird  # noqa: E402
from PIL import ImageGrab  # noqa: E402

memo_bird.dpi_aware()
app = memo_bird.App(test=True)
bird = app.bird
fake = {"web": False}
memo_bird.browser_in_front = lambda: fake["web"]
log = {"flew_while_web": 0}


def start():
    bird.take_off()                       # 하늘로 날아오르게 한 뒤
    app.root.after(400, web_on)


def web_on():
    log["before"] = (bird.state, bool(bird.flight))
    fake["web"] = True                    # 브라우저를 연 것처럼
    watch(0)


def watch(i):
    ground = abs(bird.y - bird.ground_y()) < 2 and not bird.perch
    if i > 60 and bird.flight and not bird.homing:
        log["flew_while_web"] += 1
    if i == 60:
        log["at_1_5s_on_ground"] = ground and not bird.flight
    if i < 400:                           # 16초 동안 지켜보기(그사이 take_off 기회가 여러 번)
        if i % 40 == 0:
            bird.timer = 0                # 다음 행동을 일부러 자주 고르게
        app.root.after(memo_bird.TICK, watch, i + 1)
    else:
        log["end_on_ground"] = abs(bird.y - bird.ground_y()) < 2 and not bird.perch
        shot()


def shot():
    app.open_settings()
    w = app.settings_win
    w.attributes("-alpha", 1.0)
    w.update()
    app.root.after(600, lambda: grab(w))


def grab(w):
    x, y = w.winfo_rootx(), w.winfo_rooty()
    ImageGrab.grab((x - 8, y - 32, x + w.winfo_width() + 8, y + w.winfo_height() + 8), all_screens=True).save(sys.argv[1])
    app.root.destroy()


app.root.after(300, start)
app.root.mainloop()
print(log)
