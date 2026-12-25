"""Screenshots without a screen: python tools/shot.py OUT.png [page] [lang] [theme] [lesson.step]"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings  # noqa: E402

from subnetz.app import Window, make_app  # noqa: E402

out, page, lang, look, step = (sys.argv[1:] + [None] * 5)[:5]
app = make_app()
store = QSettings(os.path.join(tempfile.mkdtemp(), "s.ini"), QSettings.IniFormat)
store.setValue("lang", lang or "en")
store.setValue("theme", look or "cat6")
if step:
    store.setValue("lesson", step.replace(".", "/"))
w = Window(store)
w.resize(1320, 860)
w.show()
w.open(int(page or 0))
if page == "2":
    w.pages[2].fit()
if page == "3":
    p = w.pages[3]
    p.kind.setCurrentIndex(5)
    p.ask_new(7)
    p.input.setText("10.0.0.1")
    p.enter()
app.processEvents()
app.processEvents()
w.grab().save(out)
