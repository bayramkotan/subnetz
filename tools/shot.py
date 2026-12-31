"""Screenshots without a screen: python tools/shot.py OUT.png [page] [lang] [theme] [lesson.step] [4|6]"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings  # noqa: E402

from subnetz.app import Window, make_app  # noqa: E402

out, page, lang, look, step, family = (sys.argv[1:] + [None] * 6)[:6]
app = make_app()
store = QSettings(os.path.join(tempfile.mkdtemp(), "s.ini"), QSettings.IniFormat)
store.setValue("lang", lang or "en")
store.setValue("theme", look or "sunset")
store.setValue("family", family or 4)
store.setValue("motion", "false")
if step and page == "2":
    store.setValue(f"journey{family or 4}", step.replace(".", "/"))
elif step:
    store.setValue(f"lesson{family or 4}", step.replace(".", "/"))
w = Window(store)
w.resize(1320, 860)
w.show()
w.open(int(page or 0))
if page == "4":
    w.pages[4].fit() if family != "6" else w.pages[4].cut_equal(3)
if page == "5":
    p = w.pages[5]
    p.kind.setCurrentIndex(5)
    p.ask_new(7)
    p.input.setText("10.0.0.1" if family != "6" else "2001:db8::")
    p.enter()
app.processEvents()
app.processEvents()
w.grab().save(out)
