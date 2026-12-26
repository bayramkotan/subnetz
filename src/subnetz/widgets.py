"""Small shared pieces: rich text with concept links, the concept popover, labels and buttons."""
import re

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from subnetz import theme
from subnetz.strings import ltr, rtl, tr

SUP = dict(zip("ⁿʰ⁰¹²³⁴⁵⁶⁷⁸⁹", "nh0123456789"))


def rich(text):
    """`[[id|label]]`, `**bold**` and backticks to HTML."""
    c = theme.current
    text = ltr(text).replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br>")
    text = re.sub("|".join(SUP), lambda m: f"<sup>{SUP[m[0]]}</sup>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", rf'<span style="font-family:{theme.MONO};font-weight:700">\1</span>', text)
    text = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", rf'<a href="concept:\1" style="color:{c["host"]}">\2</a>', text)
    return f'<div style="line-height:135%">{text}</div>'


def label(text="", kind="", wrap=False, select=False):
    w = QLabel(text)
    w.setObjectName(kind)
    w.setWordWrap(wrap)
    if select:
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if kind == "mono" and rtl():        # addresses and keys: read from the left, but placed at the right
        w.setLayoutDirection(Qt.LeftToRight)
        w.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    return w


def english(*widgets):
    """Texts that are still in English keep their own direction in a right-to-left window."""
    if rtl():
        for w in widgets:
            w.setLayoutDirection(Qt.LeftToRight)


class Text(QLabel):
    """Wrapped text whose links open concepts."""

    def __init__(self, open_concept, kind=""):
        super().__init__()
        self.setObjectName(kind)
        self.setWordWrap(True)
        self.setTextFormat(Qt.RichText)
        self.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.linkActivated.connect(lambda url: open_concept(url.removeprefix("concept:")))
        self.source = ""

    def say(self, text):
        self.source = text
        self.setText(rich(text))


class LinkLabel(QLabel):
    """A plain label that opens a concept when pressed or activated from the keyboard."""

    def __init__(self, open_concept, concept, text=""):
        super().__init__(text)
        self.concept, self.open = concept, open_concept
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)

    def mousePressEvent(self, _):
        self.open(self.concept)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.open(self.concept)
        else:
            super().keyPressEvent(e)

    def event(self, e):
        if e.type() in (e.Type.Enter, e.Type.Leave, e.Type.FocusIn, e.Type.FocusOut):
            f = self.font()
            f.setUnderline(e.type() in (e.Type.Enter, e.Type.FocusIn))
            self.setFont(f)
        return super().event(e)


def button(text, action, kind=""):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.clicked.connect(lambda _=False: action())
    return b


def segments(names, current, action):
    """A row of joined buttons, one of them pressed."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    group = QButtonGroup(box)
    for i, name in enumerate(names):
        b = QPushButton(name)
        b.setObjectName("seg")
        b.setCheckable(True)
        b.setChecked(i == current)
        group.addButton(b, i)
        row.addWidget(b)
    group.idClicked.connect(action)
    box.group = group
    return box


def scroller(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(widget)
    return area


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class Steps(QWidget):
    """Numbered reasoning, one line per step."""

    def __init__(self, open_concept):
        super().__init__()
        self.open = open_concept
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(theme.px(9))
        self.lines = []

    def say(self, lines):
        while len(self.lines) < len(lines):
            row = QWidget()
            r = QHBoxLayout(row)
            r.setContentsMargins(0, 0, 0, 0)
            r.setSpacing(theme.px(12))
            number, text = label(str(len(self.lines) + 1), "count"), Text(self.open)
            number.setFixedWidth(theme.px(16))
            r.addWidget(number, 0, Qt.AlignTop)
            r.addWidget(text, 1)
            self.box.addWidget(row)
            self.lines.append((row, text))
        for i, (row, text) in enumerate(self.lines):
            row.setVisible(i < len(lines))
            if i < len(lines):
                text.say(lines[i])

    def text(self):
        return "\n".join(t.source for row, t in self.lines if not row.isHidden())


def rfc_links(text):
    return ", ".join(f'<a href="https://www.rfc-editor.org/rfc/rfc{n}" style="color:{theme.current["host"]}">RFC {n}</a>'
                     for n in re.findall(r"\d+", text))


class Popover(QFrame):
    """A concept card at the mouse; links inside it lead to other cards."""

    def __init__(self, window):
        super().__init__(window, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)      # for the round corners
        self.window_, self.current = window, None
        english(self)
        self.setObjectName("popover")
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(9)
        self.title = label(kind="h2")
        self.simple = Text(self.show_concept)
        self.deep = Text(self.show_concept, "muted")
        self.rfc = label()
        self.rfc.setOpenExternalLinks(True)
        self.more = button("", self.open_page)
        foot = QHBoxLayout()
        foot.addWidget(self.rfc)
        foot.addStretch()
        foot.addWidget(self.more)
        for w in (self.title, self.simple, self.deep):
            box.addWidget(w)
        box.addLayout(foot)

    def show_concept(self, key, at=None):
        concept = self.window_.concepts.get(key)
        if not concept:
            return
        self.current = key
        moving = self.isVisible()
        self.title.setText(concept["title"])
        self.simple.say(concept["simple"])
        self.deep.say(concept["deep"])
        self.deep.setVisible(self.window_.deep)
        self.rfc.setText(rfc_links(concept.get("rfc", "")))
        self.more.setText(tr("open_concept"))
        self.setFixedWidth(theme.px(440))
        self.setFixedHeight(self.layout().heightForWidth(theme.px(440)))
        if not moving:
            pos = at or QCursor.pos() + QPoint(-40, 14)
            screen = (QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()).availableGeometry()
            self.move(max(screen.left() + 8, min(pos.x(), screen.right() - self.width() - 8)),
                      max(screen.top() + 8, min(pos.y(), screen.bottom() - self.height() - 8)))
        self.show()

    def open_page(self):
        self.hide()
        self.window_.open_concept_page(self.current)
