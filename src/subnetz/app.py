"""The main window."""
import json
import os
import sys
import urllib.request
from importlib import resources

from PySide6.QtCore import QLocale, QPoint, QSettings, QSize, QStandardPaths, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeySequence, QPixmap, QRegion
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QGridLayout,
                               QCheckBox, QHBoxLayout, QLineEdit, QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from subnetz import __version__, strings, theme
from subnetz.board import Board, Meter, icon
from subnetz.engine import EngineError, ask, number_of
from subnetz.journey import Journey, Routes
from subnetz.pages import Concepts, Divide, Lessons, Practice, Workbench, copy
from subnetz.strings import LANGUAGES, bare, ltr, rtl, tr
from subnetz.widgets import LinkLabel, Popover, button, label, segments

REPO = "https://github.com/bayramkotan/subnetz"
PAGES = [("bench", Workbench), ("lessons", Lessons), ("journey", Journey), ("routes", Routes), ("divide", Divide), ("practice", Practice), ("concepts", Concepts)]
BENCH, LESSONS, JOURNEY, ROUTES, DIVIDE, PRACTICE, CONCEPTS = range(7)
SIZES = [.85, .92, 1.0, 1.1, 1.22, 1.35]


def desktop_language():
    """The first language of the desktop that subnetz speaks."""
    names = [name.replace("_", "-").split("-")[0].lower() for name in QLocale.system().uiLanguages()]
    return next((name for name in names if name in LANGUAGES), "en")


class Check(QThread):
    done = Signal(str)

    def run(self):
        try:
            with urllib.request.urlopen("https://pypi.org/pypi/subnetz/json", timeout=8) as r:
                self.done.emit(json.load(r)["info"]["version"])
        except Exception:       # no network, proxy, odd answer: all mean "could not check"
            self.done.emit("")


class Window(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.lang = store.value("lang") if store.value("lang") in LANGUAGES else desktop_language()
        self.theme = store.value("theme", theme.DEFAULT)
        self.size_ = float(store.value("scale", 1.0))
        self.deep = store.value("deep", "true") in (True, "true")
        self.motion = store.value("motion", "true") in (True, "true")
        self.family = 6 if str(store.value("family", 4)) == "6" else 4
        self.nets = {4: store.value("net4", "192.168.10.77/26"), 6: store.value("net6", "2001:db8:a:1::25/64")}
        self.results = []       # this session's practice answers, right or wrong
        self.page = 0
        self.setWindowTitle("subnetz")
        self.setMinimumSize(1080, 700)
        self.build()

    # ---------------------------------------------------------------- building
    def build(self):
        """Draw everything again; used at start and after a change of language, theme or text size."""
        strings.LANG = self.lang
        theme.use(self.theme, self.size_, self.motion)
        QApplication.instance().setLayoutDirection(Qt.RightToLeft if rtl() else Qt.LeftToRight)
        QApplication.instance().setStyleSheet(theme.sheet())
        QApplication.instance().setFont(theme.font(15))
        self.concepts = ask("concepts", self.lang)
        if old := getattr(self, "popover", None):
            old.deleteLater()
        self.popover = Popover(self)
        self.info = None
        root = QWidget()
        root.setObjectName("frame")
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.build_side())
        main = QVBoxLayout()
        main.setSpacing(0)
        row.addLayout(main, 1)

        self.panel = QWidget()
        self.panel.setObjectName("frame")
        box = QVBoxLayout(self.panel)
        box.setContentsMargins(0, 0, 0, theme.px(8))
        box.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(30, 14, 30, 12)
        bar.setSpacing(18)
        self.entry = QLineEdit()
        self.entry.setObjectName("address")
        self.entry.setLayoutDirection(Qt.LeftToRight)
        self.entry.setAccessibleName(tr("address_name"))
        self.entry.textEdited.connect(self.typed)
        self.entry.editingFinished.connect(self.settle)
        bar.addWidget(self.entry, 4)
        self.legend = [LinkLabel(self.concept, "prefix"), LinkLabel(self.concept, "host")]
        for lab, color in zip(self.legend, ("f_net", "f_host")):
            lab.setStyleSheet(f"color: {theme.current[color]}; font-weight: 700; font-size: {theme.px(16)}px;")
            bar.addWidget(lab)
        self.error = label(kind="framebad", wrap=True)
        bar.addWidget(self.error, 1)
        box.addLayout(bar)
        self.board = Board()
        self.board.changed.connect(self.board_moved)
        box.addWidget(self.board)
        main.addWidget(self.panel)
        self.air = QWidget()        # a strip of frame above the page when the board is away
        self.air.setFixedHeight(theme.px(10))
        main.addWidget(self.air)

        sheet = QWidget()
        sheet.setObjectName("sheet")
        inner = QVBoxLayout(sheet)
        inner.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        inner.addWidget(self.stack)
        self.pages = [cls(self) for _, cls in PAGES]
        for p in self.pages:
            self.stack.addWidget(p)
        main.addWidget(sheet, 1)
        self.setCentralWidget(root)
        self.build_menu()
        self.open(self.page)
        self.board.setFocus()

    def build_side(self):
        side = QWidget()
        side.setObjectName("frame")
        side.setFixedWidth(theme.px(206))
        col = QVBoxLayout(side)
        col.setContentsMargins(16, 16, 12, 18)
        col.setSpacing(3)
        col.addWidget(label("subnetz", "brand"))
        col.addSpacing(theme.px(14))
        pair = QHBoxLayout()
        pair.setSpacing(0)
        self.switch = QButtonGroup(self)
        for family in (4, 6):
            b = QPushButton(f"IPv{family}")
            b.setObjectName("family")
            b.setCheckable(True)
            b.setChecked(family == self.family)
            self.switch.addButton(b, family)
            pair.addWidget(b)
        self.switch.idClicked.connect(self.set_family)
        col.addLayout(pair)
        col.addSpacing(theme.px(14))
        self.nav = QButtonGroup(self)
        for i, (key, _) in enumerate(PAGES):
            b = QPushButton("  " + tr(key))
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setIcon(icon(key))
            b.setIconSize(QSize(theme.px(20), theme.px(20)))
            self.nav.addButton(b, i)
            col.addWidget(b)
        self.nav.idClicked.connect(self.open)
        col.addStretch()
        self.progress = label(kind="frame", wrap=True)
        self.meter = Meter(on_frame=True, width=12, height=26)
        col.addWidget(self.progress)
        col.addSpacing(theme.px(6))
        col.addWidget(self.meter)
        return side

    def show_progress(self):
        """One contact for each lesson; it lights up when every step has been seen."""
        page = self.pages[LESSONS]
        seen = page.seen()
        steps = [[f"{x['id']}.{k}" in seen for k in range(len(x["steps"]))] for x in page.lessons]
        self.progress.setText(tr("progress", n=sum(map(sum, steps)), all=sum(map(len, steps))))
        self.meter.show_values([True if all(x) else None for x in steps])

    def build_menu(self):
        bar = self.menuBar()
        bar.clear()
        for old in getattr(self, "actions_", []):
            old.deleteLater()
        self.actions_ = []

        def add(menu, text, action, keys=None, check=None):
            a = QAction(text, self)
            if keys:
                a.setShortcuts([QKeySequence(k) for k in (keys if isinstance(keys, list) else [keys])])
            if check is not None:
                a.setCheckable(True)
                a.setChecked(check)
            a.triggered.connect(lambda _=False: action())
            menu.addAction(a)
            self.actions_.append(a)
            return a

        m = bar.addMenu(tr("file"))
        add(m, tr("copy_address"), lambda: self.copy(self.board.text()), "Ctrl+Shift+C")
        add(m, tr("copy_summary"), lambda: self.copy(ask("cli", self.lang, args=[self.board.text()])["text"]))
        add(m, tr("save_board"), self.save_board, "Ctrl+S")
        m.addSeparator()
        add(m, tr("settings"), self.settings, "Ctrl+,")
        m.addSeparator()
        add(m, tr("quit"), self.close, "Ctrl+Q").setMenuRole(QAction.QuitRole)
        m = bar.addMenu(tr("view"))
        sub = m.addMenu(tr("theme"))
        group = QActionGroup(sub)
        for name in theme.THEMES:
            a = add(sub, tr("t_" + name), lambda n=name: self.change(theme=n), check=name == self.theme)
            group.addAction(a)
        sub = m.addMenu(tr("language"))
        group = QActionGroup(sub)
        for code, name in LANGUAGES.items():
            group.addAction(add(sub, name, lambda c=code: self.change(lang=c), check=code == self.lang))
        m.addSeparator()
        add(m, tr("deep"), lambda: self.set_deep(not self.deep), "Ctrl+D", self.deep)
        m.addSeparator()
        add(m, tr("larger"), lambda: self.zoom(1), ["Ctrl++", "Ctrl+="])
        add(m, tr("smaller"), lambda: self.zoom(-1), "Ctrl+-")
        add(m, tr("normal"), lambda: self.change(size_=1.0), "Ctrl+0")
        m.addSeparator()
        add(m, tr("fullscreen"), lambda: self.showNormal() if self.isFullScreen() else self.showFullScreen(), "F11")
        m = bar.addMenu(tr("go"))
        for i, (key, _) in enumerate(PAGES):
            add(m, tr(key), lambda i=i: self.open(i), f"Ctrl+{i + 1}")
        m.addSeparator()
        add(m, tr("switch"), lambda: self.set_family(10 - self.family), "Ctrl+I")
        m.addSeparator()
        add(m, tr("next_step"), lambda: self.step(1), "Alt+Right")
        add(m, tr("prev_step"), lambda: self.step(-1), "Alt+Left")
        m.addSeparator()
        add(m, tr("address_name"), self.focus_entry, "Ctrl+L")
        m = bar.addMenu(tr("help"))
        add(m, tr("shortcuts"), self.shortcuts, "F1")
        add(m, tr("updates"), self.updates)
        m.addSeparator()
        add(m, tr("about"), self.about).setMenuRole(QAction.AboutRole)

    # ---------------------------------------------------------------- the current address
    def show_net(self, net, rows=None, focus=None):
        net = bare(net)
        six = ":" in net
        extra = {"prefix": self.board.prefix} if six == (self.board.family == 6) else {}
        try:
            info = ask("inspect", self.lang, net=net, **extra)
        except EngineError as e:
            self.error.setText(ltr(str(e)))
            return False
        self.error.setText("")
        self.info = info
        family, prefix = info["family"], info["prefix"]
        self.board.show_net(number_of(info["value"]), prefix, family, rows, focus, info.get("hidden", ()))
        self.entry.setMinimumWidth(theme.px(290 if family == 4 else 340))
        self.entry.setMaximumWidth(theme.px(290 if family == 4 else 470))
        rest = "host_bits" if family == 4 else "iid_bits64" if prefix == 64 else "iid_bits"
        for lab, key, n in zip(self.legend, ("net_bits", rest), (prefix, self.board.bits - prefix)):
            lab.setText(tr(key, n=n))
        self.legend[1].concept = "host" if family == 4 else "interface-id"
        if not self.entry.hasFocus() or not self.entry.isModified():
            self.entry.setText(f"{info['address']}/{prefix}")
        if self.page == BENCH:
            self.nets[family] = f"{info['address']}/{prefix}"
            self.store.setValue(f"net{family}", self.nets[family])
            if family != self.family:
                self.set_family(family, keep=True)
        self.pages[self.page].net_changed(info)
        return True

    def set_family(self, family, keep=False):
        """Switch between IPv4 and IPv6. `keep`: the board already shows the new address."""
        if family == self.family:
            return
        self.family = family
        self.store.setValue("family", family)
        self.switch.button(family).setChecked(True)
        self.refresh(self.page)
        self.refresh(LESSONS)
        self.show_progress()
        if not keep:
            self.open(self.page)

    def refresh(self, i):
        """Pages belong to one IP version; build the page again if it is for the other."""
        if self.pages[i].family == self.family:
            return
        old, self.pages[i] = self.pages[i], PAGES[i][1](self)
        self.stack.insertWidget(i, self.pages[i])
        self.stack.removeWidget(old)
        old.deleteLater()
        if i == self.page:
            self.stack.setCurrentIndex(i)

    def board_moved(self, *_):
        self.entry.setModified(False)
        self.show_net(self.board.text())

    def typed(self, text):
        self.show_net(text)

    def settle(self):
        self.entry.setModified(False)
        if self.show_net(self.entry.text()):
            self.entry.setText(f"{self.info['address']}/{self.info['prefix']}")

    def focus_entry(self):
        if not self.panel.isVisible():
            self.open(BENCH)
        self.entry.setFocus()
        self.entry.selectAll()

    def show_board(self, on):
        self.panel.setVisible(on)
        self.air.setVisible(not on)

    # ---------------------------------------------------------------- moving around
    def open(self, i):
        self.page = i
        self.refresh(i)
        self.nav.button(i).setChecked(True)
        self.stack.setCurrentIndex(i)
        self.entry.setModified(False)
        self.error.setText("")
        self.show_board(self.pages[i].board)
        if i == BENCH:
            self.show_net(self.nets[self.family], ["mask", "network"], None)
        self.pages[i].opened()
        self.show_progress()

    def step(self, d):
        if self.page not in (LESSONS, JOURNEY):
            self.open(LESSONS)
        else:
            self.pages[self.page].move_(d)

    def concept(self, key):
        self.popover.show_concept(key)

    def open_concept_page(self, key):
        self.open(CONCEPTS)
        self.pages[CONCEPTS].jump(key)

    def open_journey(self, name):
        self.open(JOURNEY)
        self.pages[JOURNEY].start(name)

    # ---------------------------------------------------------------- settings
    def change(self, **what):
        for k, v in what.items():
            setattr(self, k, v)
            self.store.setValue({"size_": "scale"}.get(k, k), v)
        QTimer.singleShot(0, self.build)     # let the menu or button that asked for it finish first

    def zoom(self, d):
        i = min(range(len(SIZES)), key=lambda k: abs(SIZES[k] - self.size_))
        self.change(size_=SIZES[max(0, min(len(SIZES) - 1, i + d))])

    def set_deep(self, on):
        if on != self.deep:
            self.change(deep=on)

    def dialog(self, title):
        d = QDialog(self)
        d.setWindowTitle(title)
        box = QVBoxLayout(d)
        box.setContentsMargins(28, 24, 28, 22)
        box.setSpacing(14)
        return d, box

    def settings(self):
        d, box = self.dialog(tr("settings").rstrip("…"))
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(14)
        lang = QComboBox()
        for code, name in LANGUAGES.items():
            lang.addItem(name, code)
        lang.setCurrentIndex(lang.findData(self.lang))
        look = QComboBox()
        for name in theme.THEMES:
            look.addItem(theme.swatch(name), tr("t_" + name), name)
        look.setIconSize(QSize(theme.px(35), theme.px(21)))
        look.setCurrentIndex(look.findData(self.theme))
        size = QComboBox()
        for s in SIZES:
            size.addItem(f"{round(s * 100)}%", s)
        size.setCurrentIndex(min(range(len(SIZES)), key=lambda k: abs(SIZES[k] - self.size_)))
        depth = segments([tr("simple"), tr("in_depth")], int(self.deep), lambda i: None)
        for key, w in (("language", lang), ("theme", look), ("text_size", size), ("level_text", depth)):
            form.addRow(tr(key), w)
        moving = QCheckBox(tr("motion"))
        moving.setChecked(self.motion)
        form.addRow("", moving)
        box.addLayout(form)

        def wipe():
            for key in ("seen", "lesson4", "lesson6"):
                self.store.remove(key)
            self.pages[LESSONS].at = (0, 0)
            self.pages[LESSONS].fill_list()
            self.results.clear()
            self.pages[PRACTICE].show_score()
            self.show_progress()
            self.statusBar().showMessage(tr("cleared"), 4000)
        box.addWidget(button(tr("clear"), wipe))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button(tr("close"), d.accept, "main"))
        box.addLayout(row)
        d.exec()
        new = dict(lang=lang.currentData(), theme=look.currentData(), size_=size.currentData(), deep=bool(depth.group.checkedId()),
                   motion=moving.isChecked())
        new = {k: v for k, v in new.items() if v != getattr(self, k)}
        if new:
            self.change(**new)

    # ---------------------------------------------------------------- commands
    def copy(self, text):
        copy(text)
        self.statusBar().showMessage(tr("copied"), 3000)

    def save_board(self):
        folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        name = self.board.text().replace("/", "_").replace(":", "-")
        path, _ = QFileDialog.getSaveFileName(self, tr("save_board"), os.path.join(folder, f"subnetz-{name}.png"), "PNG (*.png)")
        if path:
            self.statusBar().showMessage(tr("saved" if self.write_board(path) else "save_failed", x=path), 6000)

    def write_board(self, path):
        self.board.settle()
        image = QPixmap(self.board.size() * 2)
        image.setDevicePixelRatio(2)
        image.fill(theme.color("frame"))
        self.board.render(image, QPoint(), QRegion(), QWidget.DrawChildren)
        return image.save(path)

    def shortcuts(self):
        d, box = self.dialog(tr("shortcuts"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(8)
        for r, line in enumerate(tr("keys").split("\n")):
            keys, text = line.split("\t")
            grid.addWidget(label(keys, "" if rtl() else "mono"), r, 0)
            grid.addWidget(label(text), r, 1)
        box.addLayout(grid)
        box.addWidget(button(tr("close"), d.accept, "main"), 0, Qt.AlignRight)
        d.exec()

    def updates(self):
        self.statusBar().showMessage(tr("checking"))
        self.checker = Check(self)
        self.checker.done.connect(self.update_answer)
        self.checker.start()

    def update_answer(self, latest):
        self.statusBar().clearMessage()

        def parts(v):
            return [int(x) for x in v.split(".") if x.isdigit()]
        if not latest:
            text = tr("offline")
        elif parts(latest) > parts(__version__):
            text = (tr("newer", v=latest, mine=__version__) + "\n\npip install -U subnetz\npipx upgrade subnetz\n"
                    f"npm install -g subnetz@latest\ncargo install subnetz\n\n{REPO}/releases")
        else:
            text = tr("latest", v=__version__)
        box = QMessageBox(QMessageBox.NoIcon, "subnetz", text, QMessageBox.Close, self)
        box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.button(QMessageBox.Close).setText(tr("close"))
        box.open()

    def about(self):
        d, box = self.dialog(tr("about"))
        link = theme.current["host"]
        box.addWidget(label(f"subnetz {__version__}", "h1"))
        box.addWidget(label(tr("about_text"), wrap=True))
        box.addWidget(label(tr("install"), "h2"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        for r, (cmd, key) in enumerate((("pip install subnetz", "ins_pip"), ("npm install -g subnetz", "ins_npm"),
                                        ("cargo install subnetz", "ins_cargo"))):
            grid.addWidget(label(cmd, "mono", select=True), r, 0)
            grid.addWidget(label(tr(key), "muted"), r, 1)
        box.addLayout(grid)
        foot = label(f'<a style="color:{link}" href="{REPO}/releases">{tr("portable")}</a><br><br>'
                     f'<a style="color:{link}" href="{REPO}">{REPO.removeprefix("https://")}</a><br>MIT © Bayram Kotan')
        foot.setOpenExternalLinks(True)
        box.addWidget(foot)
        box.addWidget(button(tr("close"), d.accept, "main"), 0, Qt.AlignRight)
        d.exec()

    def closeEvent(self, e):
        self.store.setValue("window", self.saveGeometry())
        e.accept()


def make_app(argv=()):
    app = QApplication.instance() or QApplication(list(argv) or ["subnetz"])
    app.setStyle("Fusion")
    app.setApplicationName("subnetz")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("subnetz")
    theme.load_fonts()
    icon = QPixmap()
    icon.loadFromData(resources.files("subnetz").joinpath("icon.png").read_bytes())
    app.setWindowIcon(QIcon(icon))
    return app


def run():
    app = make_app(sys.argv)
    store = QSettings(QSettings.IniFormat, QSettings.UserScope, "subnetz", "subnetz")
    w = Window(store)
    if not (store.value("window") and w.restoreGeometry(store.value("window"))):
        w.resize(1320, 860)
    w.show()
    return app.exec()
