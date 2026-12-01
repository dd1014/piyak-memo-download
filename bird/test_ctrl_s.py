"""점검: 쪽지 글 칸에서 Ctrl+S 키를 눌렀을 때 바로 저장되고 ✓ 로 바뀌는가(임시 저장 폴더)."""
import json
import os
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="piyak_ctrls_"))
os.environ["PIYAK_DATA"] = str(tmp)
(tmp / "memos.json").write_text(json.dumps({"notes": [{"x": 60, "y": 60, "text": "처음"}]}, ensure_ascii=False),
                                encoding="utf-8")
import memo_bird  # noqa: E402

app = memo_bird.App(test=True)
note = app.store.notes[0]
res = {}


def go():
    note.text.insert("end", " 고침")
    note.store_job = app.store.job
    if app.store.job:                              # 저절로 저장이 먼저 돌지 않게 미뤄 둔 저장은 취소
        app.root.after_cancel(app.store.job)
        app.store.job = None
    note.text.focus_force()
    app.root.update()
    note.text.event_generate("<Control-s>")
    app.root.update()
    res["saved"] = json.loads((tmp / "memos.json").read_text(encoding="utf-8"))["notes"][0]["text"]
    res["icon_check"] = note.save_icon_now() == str(app.icons["saved"])
    res["no_s_typed"] = "s" not in note.text.get("1.0", "end-1c")
    app.root.destroy()


app.root.after(500, go)
app.root.mainloop()
print(res)
