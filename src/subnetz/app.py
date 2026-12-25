"""The main window."""
import json
import os
import sys
import urllib.request
from importlib import resources

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QGridLayout,
                               QHBoxLayout, QLineEdit, QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from subnetz import __version__, strings, theme
from subnetz.board import Board
from subnetz.cli import system_language
from subnetz.engine import EngineError, ask
from subnetz.pages import Concepts, Divide, Lessons, Practice, Workbench, copy
from subnetz.strings import tr
from subnetz.widgets import LinkLabel, Popover, button, label, segments

REPO = "https://github.com/bayramkotan/subnetz"
PAGES = [("bench", Workbench), ("lessons", Lessons), ("divide", Divide), ("practice", Practice), ("concepts", Concepts)]
SIZES = [.85, .92, 1.0, 1.1, 1.22, 1.35]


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
        self.lang = store.value("lang") or system_language()
        self.theme = store.value("theme", "cat6")
        self.size_ = float(store.value("scale", 1.0))
        self.deep = store.value("deep", "true") in (True, "true")
        self.net = store.value("net", "192.168.10.77/26")
        self.page = 0
        self.setWindowTitle("subnetz")
        self.setMinimumSize(1040, 680)
        self.build()

    # ---------------------------------------------------------------- building
    def build(self):
        """Draw everything again; used at start and after a change of language, theme or text size."""
        strings.LANG = self.lang
        theme.use(self.theme, self.size_)
        QApplication.instance().setStyleSheet(theme.sheet())
        QApplication.instance().setFont(theme.font(15))
        self.concepts = ask("concepts", self.lang)
        self.popover = Popover(self)
        self.info = None
        root = QWidget()
        root.setObjectName("page")
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        nav = QFrame()
        nav.setObjectName("nav")
        nav.setFixedWidth(theme.px(188))
        col = QVBoxLayout(nav)
        col.setContentsMargins(0, 18, 0, 18)
        col.setSpacing(2)
        self.nav = QButtonGroup(self)
        for i, (key, _) in enumerate(PAGES):
            b = QPushButton(tr(key))
            b.setObjectName("nav")
            b.setCheckable(True)
            self.nav.addButton(b, i)
            col.addWidget(b)
        self.nav.idClicked.connect(self.open)
        col.addStretch()
        row.addWidget(nav)
        main = QVBoxLayout()
        main.setSpacing(0)
        row.addLayout(main, 1)

        self.panel = QWidget()
        box = QVBoxLayout(self.panel)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(30, 14, 30, 14)
        bar.setSpacing(18)
        self.entry = QLineEdit()
        self.entry.setObjectName("address")
        self.entry.setAccessibleName(tr("address_name"))
        self.entry.setFixedWidth(theme.px(270))
        self.entry.textEdited.connect(self.typed)
        self.entry.editingFinished.connect(self.settle)
        bar.addWidget(self.entry)
        self.legend = [LinkLabel(self.concept, "prefix"), LinkLabel(self.concept, "host")]
        for lab, color in zip(self.legend, ("net", "host")):
            lab.setStyleSheet(f"color: {theme.current[color]}; font-weight: 700; font-size: {theme.px(16)}px;")
            bar.addWidget(lab)
        self.error = label(kind="bad", wrap=True)
        bar.addWidget(self.error, 1)
        box.addLayout(bar)
        self.board = Board()
        self.board.changed.connect(self.board_moved)
        box.addWidget(self.board)
        main.addWidget(self.panel)

        self.stack = QStackedWidget()
        self.pages = [cls(self) for _, cls in PAGES]
        for p in self.pages:
            self.stack.addWidget(p)
        main.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.build_menu()
        self.open(self.page)
        self.board.setFocus()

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
            group.addAction(add(sub, tr("t_" + name), lambda n=name: self.change(theme=n), check=name == self.theme))
        sub = m.addMenu(tr("language"))
        group = QActionGroup(sub)
        for code, name in (("en", "English"), ("tr", "Türkçe")):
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
        try:
            info = ask("inspect", self.lang, net=net, prefix=self.board.prefix)
        except EngineError as e:
            self.error.setText(str(e))
            return False
        self.error.setText("")
        self.info = info
        self.board.show_net(info["value"], info["prefix"], rows, focus)
        for lab, key, n in zip(self.legend, ("net_bits", "host_bits"), (info["prefix"], 32 - info["prefix"])):
            lab.setText(tr(key, n=n))
        if not self.entry.hasFocus() or not self.entry.isModified():
            self.entry.setText(self.board.text())
        page = self.pages[self.page]
        if self.page == 0:
            self.net = self.board.text()
            self.store.setValue("net", self.net)
        page.net_changed(info)
        return True

    def board_moved(self, *_):
        self.entry.setModified(False)
        self.show_net(self.board.text())

    def typed(self, text):
        self.show_net(text)

    def settle(self):
        self.entry.setModified(False)
        if self.show_net(self.entry.text()):
            self.entry.setText(self.board.text())

    def focus_entry(self):
        if not self.panel.isVisible():
            self.open(0)
        self.entry.setFocus()
        self.entry.selectAll()

    def show_board(self, on):
        self.panel.setVisible(on)

    # ---------------------------------------------------------------- moving around
    def open(self, i):
        self.page = i
        self.nav.button(i).setChecked(True)
        self.stack.setCurrentIndex(i)
        self.entry.setModified(False)
        self.error.setText("")
        self.show_board(self.pages[i].board)
        if i == 0:
            self.show_net(self.net, ["mask", "network"], None)
        self.pages[i].opened()

    def step(self, d):
        if self.page != 1:
            self.open(1)
        else:
            self.pages[1].move_(d)

    def concept(self, key):
        self.popover.show_concept(key)

    def open_concept_page(self, key):
        self.open(4)
        self.pages[4].jump(key)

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
        for code, name in (("en", "English"), ("tr", "Türkçe")):
            lang.addItem(name, code)
        lang.setCurrentIndex(lang.findData(self.lang))
        look = QComboBox()
        for name in theme.THEMES:
            look.addItem(tr("t_" + name), name)
        look.setCurrentIndex(look.findData(self.theme))
        size = QComboBox()
        for s in SIZES:
            size.addItem(f"{round(s * 100)}%", s)
        size.setCurrentIndex(min(range(len(SIZES)), key=lambda k: abs(SIZES[k] - self.size_)))
        depth = segments([tr("simple"), tr("in_depth")], int(self.deep), lambda i: None)
        for key, w in (("language", lang), ("theme", look), ("text_size", size), ("level_text", depth)):
            form.addRow(tr(key), w)
        box.addLayout(form)

        def wipe():
            for key in ("seen", "lesson"):
                self.store.remove(key)
            self.pages[1].at = (0, 0)
            self.pages[1].fill_list()
            p = self.pages[3]
            p.correct = p.total = p.streak = 0
            p.score.setText("")
            self.statusBar().showMessage(tr("cleared"), 4000)
        box.addWidget(button(tr("clear"), wipe))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button(tr("close"), d.accept, "main"))
        box.addLayout(row)
        d.exec()
        new = dict(lang=lang.currentData(), theme=look.currentData(), size_=size.currentData(), deep=bool(depth.group.checkedId()))
        new = {k: v for k, v in new.items() if v != getattr(self, k)}
        if new:
            self.change(**new)

    # ---------------------------------------------------------------- commands
    def copy(self, text):
        copy(text)
        self.statusBar().showMessage(tr("copied"), 3000)

    def save_board(self):
        folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        name = self.board.text().replace("/", "_")
        path, _ = QFileDialog.getSaveFileName(self, tr("save_board"), os.path.join(folder, f"subnetz-{name}.png"), "PNG (*.png)")
        if path:
            self.statusBar().showMessage(tr("saved" if self.write_board(path) else "save_failed", x=path), 6000)

    def write_board(self, path):
        image = QPixmap(self.board.size() * 2)
        image.setDevicePixelRatio(2)
        self.board.render(image)
        return image.save(path)

    def shortcuts(self):
        d, box = self.dialog(tr("shortcuts"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(8)
        for r, line in enumerate(tr("keys").split("\n")):
            keys, text = line.split("\t")
            grid.addWidget(label(keys, "mono"), r, 0)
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
