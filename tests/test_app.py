import json
import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QFont, QFontInfo, QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea

from subnetz import __version__, _engine, cli, strings, theme
from subnetz.app import Window, make_app
from subnetz.engine import EngineError, ask


@pytest.fixture(params=["en", "tr"])
def w(request, tmp_path):
    app = make_app()
    store = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    store.setValue("lang", request.param)
    store.setValue("motion", "false")
    window = Window(store)
    window.resize(1320, 860)
    window.show()
    app.processEvents()
    yield window
    window.close()
    window.deleteLater()      # or every later style change would repaint this one too
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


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
    x, cw, _ = b.cell(31)
    click(b, x + cw / 2, theme.px(100))
    assert b.text() == "192.168.10.76/26" == w.entry.text()
    b.setFocus()
    QTest.keyClick(b, Qt.Key_Space)
    QTest.keyClick(b, Qt.Key_Plus)
    assert b.text() == "192.168.10.77/27"
    turn_and_drag(w, (0, 8, 13, 32))


def test_v6_board(w):
    b = w.board
    w.set_family(6)
    assert b.bits == 128 and b.text() == "2001:db8:a:1::25/64"
    x, cw, row = b.cell(127)
    assert row == 1
    click(b, x + cw / 2, b.line(row) + theme.px(40))
    assert w.entry.text() == "2001:db8:a:1::24/64"
    assert b.digit_at(QPointF(x, b.line(1) + b.jack_height() + theme.px(10))) == (0, 15)
    turn_and_drag(w, (0, 48, 63, 64, 65, 100, 128))


def turn_and_drag(w, stops):
    b = w.board
    for n in stops:
        for event, (row, x) in ((QTest.mousePress, b.place(b.prefix)), (QTest.mouseMove, b.place(n)), (QTest.mouseRelease, b.place(n))):
            at = QPoint(round(x), b.line(row) + theme.px(30))
            event(b, at) if event is QTest.mouseMove else event(b, Qt.LeftButton, Qt.NoModifier, at)
        assert b.prefix == n
        assert b.near_border(QPointF(b.place(n)[1], b.line(b.place(n)[0]) + theme.px(30)))


def test_board_moves_and_arrives(w):
    theme.motion = True
    b = w.board
    b.put(0, 0)
    assert any(0 < x for x in b.shown)
    QTest.qWait(400)
    assert b.shown == [0.0] * 32 and b.border is None
    w.set_family(6)
    b.put(b.addr | 1 << 127, 3)
    b.put(b.addr, 100)
    QTest.qWait(400)
    assert b.shown == [float(b.bit(i)) for i in range(128)]


def test_switching_versions(w):
    seen = w.nets[6]
    w.set_family(6)
    assert w.entry.text() == seen and w.pages[0].family == 6
    for i in range(5):
        w.open(i)
        assert w.pages[i].family == 6 or i == 4
        assert not w.grab().isNull()
    w.set_family(4)
    assert w.pages[4].family == 4 and w.page == 4
    w.open(0)
    assert w.entry.text() == "192.168.10.77/26"
    # typing the other version switches by itself and keeps the cursor in the field
    w.activateWindow()
    w.entry.setFocus()
    w.entry.selectAll()
    QTest.keyClicks(w.entry, "fe80::21a:2bff:fe3c:4d5e")
    assert w.family == 6 and w.entry.text() == "fe80::21a:2bff:fe3c:4d5e"
    assert "00:1a:2b:3c:4d:5e" in w.pages[0].how.text()
    QTest.keyClick(w.entry, Qt.Key_Return)
    assert w.entry.text() == "fe80::21a:2bff:fe3c:4d5e/64"


@pytest.mark.parametrize("net", ["::/0", "::1/128", "2001:db8::/127", "ff02::1/16", "::ffff:192.0.2.1/96", "0.0.0.0/0", "1.2.3.4/32",
                                 "10.0.0.0/31", "255.255.255.255/8", "4000::/3", "fec0::1/64", "100::1/64"])
def test_workbench_explains_every_shape(w, net):
    assert w.show_net(net), w.error.text()
    page = w.pages[0]
    assert page.lead.text() and "{" not in page.lead.text() + page.how.text() + page.kind.source
    assert not page.grab().isNull()


def test_typing_an_address(w):
    w.entry.setFocus()
    w.entry.selectAll()
    QTest.keyClicks(w.entry, "10.1.2.300")
    assert "300" in w.error.text() and w.entry.text() == "10.1.2.300"
    w.entry.selectAll()
    QTest.keyClicks(w.entry, "10.1.2.3 255.255.0.0")
    QTest.keyClick(w.entry, Qt.Key_Return)
    assert w.entry.text() == "10.1.2.3/16" and not w.error.text()


@pytest.mark.parametrize("family", [4, 6])
def test_every_lesson_goal_can_be_reached(w, family):
    w.set_family(family)
    w.open(1)
    page = w.pages[1]
    special = {"gua": "2d12:3456:789a:1::10", "unspecified": "::"}
    for i, lesson in enumerate(page.lessons):
        for k, step in enumerate(lesson["steps"]):
            page.go(i, k)
            goal = step.get("goal")
            if not goal:
                assert page.goal.isHidden()
                continue
            assert not page.reached, f"{lesson['id']} step {k + 1} starts solved"
            start, prefix = step["net"].split("/")
            addr = goal.get("address") or goal.get("network") or special.get(goal.get("scope")) or start
            if "mac" in goal:
                addr = "fe80::1a:2bff:fe3c:4d5e"
            if "inner_v4" in goal:
                addr = "2002:cb00:7106::1"
            for p in [goal["prefix"]] if "prefix" in goal else [int(prefix), *range(33)]:
                w.show_net(f"{addr}/{p}")
                if page.reached:
                    break
            assert page.reached, f"{lesson['id']} step {k + 1}"
    assert all("✓" in page.list.item(r).text() for r in range(page.list.count()))
    assert w.meter.values == [True] * 11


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


def test_divide_v6(w):
    w.set_family(6)
    w.open(2)
    page = w.pages[2]
    page.cut_equal(4)
    assert len(page.pieces) == 16 and w.board.text() == "2001:db8:a::/52"
    page.cut(15)
    assert w.board.text() == "2001:db8:a:f000::/53"
    page.block.setText("10.0.0.0/8")
    page.start()
    assert page.note.objectName() == "bad" and "10.0.0.0/8" in page.note.text()
    page.block.setText("::/0")
    page.start()
    page.cut(0)
    assert page.table.item(1, 0).text() == "8000::/1"
    page.block.setText("::1/128")
    page.start()
    page.cut(0)
    assert page.note.objectName() == "bad"


@pytest.mark.parametrize("family", [4, 6])
def test_practice_every_kind(w, family):
    w.set_family(family)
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
        assert w.panel.isVisible() or page.q["kind"] == "v6_valid" and right == "invalid"
    assert w.results == [True] * page.kind.count()
    page.ask_new(9)
    page.answer("nonsense")
    assert w.results[-1] is False and page.verdict.objectName() == "miss"


def test_concepts_and_popover(w):
    w.concept("mask")
    assert w.popover.isVisible() and "RFC 950" in w.popover.rfc.text()
    w.popover.open_page()
    page = w.pages[4]
    assert w.page == 4 and page.title.text() == w.concepts["mask"]["title"]
    page.search.setText("rfc 1918")
    assert page.list.count() >= 1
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
    for texts, backs in ((("ink", "muted", "bad", "green", "host", "net"), ("bench", "plate", "sheet")),
                         (("f_ink", "f_muted", "f_net", "f_host", "f_green", "f_bad"), ("frame", "jack", "slot"))):
        for text in texts:
            for back in backs:
                if (text, back) != ("f_bad", "jack"):
                    assert contrast(c[text], c[back]) >= 4.5, (text, back, round(contrast(c[text], c[back]), 2))
    assert contrast(c["on"], c["green"]) >= 4.5 and contrast(c["on"], c["host"]) >= 4.5


@pytest.fixture
def one(tmp_path):
    app = make_app()
    store = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    store.setValue("motion", "false")
    window = Window(store)
    window.resize(1080, 700)
    window.show()
    yield window
    strings.LANG = "en"
    app.setLayoutDirection(Qt.LeftToRight)
    window.close()
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)


def test_every_language_fits_and_works(one):
    """Same keys and gaps as in English, no text cut off at the smallest window, addresses accepted, every glyph present."""
    w, english, wide = one, strings.table("en"), []
    gaps = re.compile(r"\{\w+\}|\[\[[\w-]+\|")
    assert set(strings.LANGUAGES) == {f.stem for f in (Path(__file__).parent.parent / "content").glob("*.json")} - {"lessons"}
    for lang in strings.LANGUAGES:
        words = strings.table(lang)
        assert words.keys() == english.keys(), lang
        for key, text in english.items():
            assert sorted(set(gaps.findall(text))) == sorted(set(gaps.findall(words[key]))), (lang, key)
        w.lang, w.family = lang, 4
        w.build()
        if lang not in ("zh", "ja", "ko"):
            metrics = QFontMetrics(theme.font(15))
            lost = {ch for text in words.values() for ch in text if ch > " " and not metrics.inFontUcs4(ord(ch))}
            assert not {ch for ch in lost if ch.isalpha()}, (lang, lost)
        for b in w.nav.buttons():
            assert b.sizeHint().width() <= b.width(), (lang, b.text(), b.sizeHint(), b.width())
        for family in (4, 6):
            w.set_family(family)
            for i in range(5):
                w.open(i)
                QApplication.processEvents()
                assert w.minimumSizeHint().width() <= 1080, (lang, family, i, w.minimumSizeHint())
                for area in w.pages[i].findChildren(QScrollArea):
                    if area.widget().minimumSizeHint().width() > area.viewport().width() + 1:
                        wide.append((lang, family, i, area.widget().minimumSizeHint().width() - area.viewport().width()))
                assert not w.grab().isNull()
        w.set_family(4)
        w.open(2)
        w.pages[2].fit()
        assert [p["name"] for p in w.pages[2].pieces if p.get("name")] == [x.rsplit(" ", 1)[0] for x in words["needs_sample"].split("\n")]
        w.open(3)
        page = w.pages[3]
        page.ask_new(3)
        page.answer(page.ask("check", answer="", **page.query)["answer"])
        assert page.verdict.objectName() == "good"
    assert not wide


def test_right_to_left_keeps_addresses_whole():
    strings.LANG = "ar"
    assert strings.ltr("256 − 192 = 64") == "\u2066256 − 192 = 64\u2069"
    assert "\u20662001:db8:a:1::/64\u2069" in strings.tr("how6_c", net="2001:db8:a:1::/64")
    assert strings.bare(strings.ltr("fe80::1/64")) == "fe80::1/64"
    strings.LANG = "en"
