import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QFont, QFontInfo
from PySide6.QtTest import QTest

from subnetz import __version__, _engine, cli, strings, theme
from subnetz.app import Window, make_app
from subnetz.engine import EngineError, ask


@pytest.fixture(params=["en", "tr"])
def w(request, tmp_path):
    app = make_app()
    store = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    store.setValue("lang", request.param)
    window = Window(store)
    window.resize(1320, 860)
    window.show()
    app.processEvents()
    yield window
    window.close()


def click(widget, x, y, button=Qt.LeftButton):
    QTest.mouseClick(widget, button, Qt.NoModifier, QPoint(round(x), round(y)))


def test_versions_match():
    assert _engine.__version__ == __version__ == ask("version")["version"]


def test_errors_are_translated():
    with pytest.raises(EngineError, match="8 bite"):
        ask("inspect", "tr", net="1.2.3.256")


def test_cli(capsys):
    assert cli.main(["split", "10.0.0.0/24", "--to", "26", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 4
    assert cli.main(["1.2.3.999"]) == 1


def test_board_by_mouse_and_keyboard(w):
    b = w.board
    x, cw = b.cell(31)
    click(b, x + cw / 2, theme.px(100))
    assert b.text() == "192.168.10.76/26" == w.entry.text()
    b.setFocus()
    QTest.keyClick(b, Qt.Key_Space)
    QTest.keyClick(b, Qt.Key_Plus)
    assert b.text() == "192.168.10.77/27"
    for n in (0, 8, 13, 32):
        QTest.mousePress(b, Qt.LeftButton, Qt.NoModifier, QPoint(round(b.border_x()), theme.px(80)))
        QTest.mouseMove(b, QPoint(round(b.border_x(n)), theme.px(80)))
        QTest.mouseRelease(b, Qt.LeftButton, Qt.NoModifier, QPoint(round(b.border_x(n)), theme.px(80)))
        assert b.prefix == n
        assert b.near_border(QPointF(b.border_x(), theme.px(80)))


def test_typing_an_address(w):
    w.entry.setFocus()
    w.entry.selectAll()
    QTest.keyClicks(w.entry, "10.1.2.300")
    assert "300" in w.error.text() and w.entry.text() == "10.1.2.300"
    w.entry.selectAll()
    QTest.keyClicks(w.entry, "10.1.2.3 255.255.0.0")
    QTest.keyClick(w.entry, Qt.Key_Return)
    assert w.entry.text() == "10.1.2.3/16" and not w.error.text()


def test_every_lesson_goal_can_be_reached(w):
    w.open(1)
    page = w.pages[1]
    for i, lesson in enumerate(page.lessons):
        for k, step in enumerate(lesson["steps"]):
            page.go(i, k)
            goal = step.get("goal")
            if not goal:
                assert page.goal.isHidden()
                continue
            assert not page.reached, f"{lesson['id']} step {k + 1} starts solved"
            addr = goal.get("address") or goal.get("network") or step["net"].split("/")[0]
            prefixes = [goal["prefix"]] if "prefix" in goal else range(33)
            w.board.changed.disconnect()
            for p in prefixes:
                w.show_net(f"{addr}/{p}")
                if page.reached:
                    break
            w.board.changed.connect(w.board_moved)
            assert page.reached, f"{lesson['id']} step {k + 1}"
    assert all("✓" in page.list.item(r).text() for r in range(page.list.count()))


def test_divide(w):
    w.open(2)
    page = w.pages[2]
    page.cut(0)
    page.cut(1)
    assert [(p["start"] & 255, p["prefix"]) for p in page.pieces] == [(0, 25), (128, 26), (192, 26)]
    page.join(0)
    assert len(page.pieces) == 3 and page.note.objectName() == "bad"
    page.join(2)
    page.join(0)
    assert len(page.pieces) == 1
    page.fit()
    assert [p.get("name") is not None for p in page.pieces] == [True] * 3 + [False] * 4
    page.needs.setPlainText("office")
    page.fit()
    assert "1" in page.note.text() and page.note.objectName() == "bad"
    page.block.setText("0.0.0.0/0")
    page.start()
    page.cut(0)
    page.cut(1)
    assert w.board.text() == "128.0.0.0/2"
    assert not page.grab().isNull()


def test_practice_every_kind(w):
    w.open(3)
    page = w.pages[3]
    for i in range(page.kind.count()):
        page.kind.setCurrentIndex(i)
        page.ask_new(5)
        assert not w.panel.isVisible()
        page.show_hint()
        right = page.ask("check", answer="", **page.query)["answer"]
        if page.input:
            page.input.setText(right)
            QTest.keyClick(page.input, Qt.Key_Return)
        else:
            dict(page.choice_buttons)[right].click()
        assert page.verdict.objectName() == "good", page.query
        assert w.panel.isVisible()
    assert page.correct == page.total == page.streak == page.kind.count()


def test_concepts_and_popover(w):
    w.concept("mask")
    assert w.popover.isVisible() and "RFC 950" in w.popover.rfc.text()
    w.popover.open_page()
    page = w.pages[4]
    assert w.page == 4 and page.title.text() == w.concepts["mask"]["title"]
    page.search.setText("rfc 1918")
    assert page.list.count() == 1
    page.search.setText("zzzz")
    assert page.list.count() == 0 and page.empty.isVisible()


def test_rebuild_keeps_the_place(w, qtbot=None):
    w.open(1)
    w.pages[1].go(4, 2)
    for name in theme.THEMES:
        w.theme, w.size_ = name, 1.22
        w.build()
        assert w.page == 1 and w.pages[1].at == (4, 2)
        for i in range(5):
            w.open(i)
            assert not w.grab().isNull()
        w.open(1)
    w.lang = "en" if w.lang == "tr" else "tr"
    w.build()
    assert strings.LANG == w.lang


def test_save_board_and_updates(w, tmp_path):
    assert w.write_board(str(tmp_path / "b.png"))
    for answer in ("", __version__, "99.0.0"):
        w.update_answer(answer)


def test_fonts_are_bundled(w):
    for name in (theme.UI, theme.MONO):
        assert QFontInfo(QFont(name)).family() == name


def contrast(a, b):
    def lum(c):
        c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


@pytest.mark.parametrize("name", theme.THEMES)
def test_text_is_readable(name):
    c = theme.THEMES[name]
    for text in ("ink", "muted", "bad", "green", "host"):
        for back in ("bench", "plate", "sheet"):
            assert contrast(c[text], c[back]) >= 4.5, (text, back, round(contrast(c[text], c[back]), 2))
    assert contrast(c["on"], c["green"]) >= 4.5 and contrast(c["net"], c["bench"]) >= 3
