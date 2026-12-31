"""Two pages about packets on their way: the journey through a small network and the choice of a route."""
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLineEdit, QPlainTextEdit, QSizePolicy, QVBoxLayout,
                               QWidget)

from subnetz import theme
from subnetz.board import Meter
from subnetz.engine import EngineError, number_of
from subnetz.pages import Page
from subnetz.strings import WITH_LESSONS, bare, ltr, tr
from subnetz.widgets import Text, button, clear, english, label, scroller, segments

WIDE = {"pc": (.09, .28), "second": (.09, .76), "switch": (.28, .52), "r1": (.48, .52), "r2": (.70, .52), "server": (.91, .52)}
NEAR = {"pc": (.16, .28), "second": (.16, .76), "switch": (.5, .52), "r1": (.84, .52)}
LINKS = (("pc", "switch"), ("second", "switch"), ("switch", "r1"), ("r1", "r2"), ("r2", "server"))


def fit(p, text, width, sizes, bold=False, mono=False):
    """The largest of `sizes` in which the text fits; cut off with dots only when none does."""
    for size in sizes:
        p.setFont(theme.font(size, bold, mono))
        if p.fontMetrics().horizontalAdvance(text) <= width:
            return text
    return p.fontMetrics().elidedText(text, Qt.ElideRight, int(width))


class Scene(QWidget):
    """The network, with the packet moving through it."""
    arrived = Signal()

    def __init__(self):
        super().__init__()
        self.setLayoutDirection(Qt.LeftToRight)
        self.story, self.step, self.t = None, None, 1.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(theme.px(232))
        self.move_ = QVariantAnimation(self)
        self.move_.setStartValue(0.0)
        self.move_.setEndValue(1.0)
        self.move_.setEasingCurve(QEasingCurve.InOutSine)
        self.move_.valueChanged.connect(self.glide)
        self.move_.finished.connect(self.arrived)

    def show_step(self, story, step):
        self.story, self.step = story, step
        hops = max((len(p) for p in step["paths"]), default=1) - 1
        self.move_.stop()
        if theme.motion and hops and self.isVisible():
            self.t = 0.0
            self.move_.setDuration(500 + 520 * hops)
            self.move_.start()
        else:
            self.t = 1.0
        self.update()

    def glide(self, t):
        self.t = t
        self.update()

    def spots(self):
        places = WIDE if len(self.story["nodes"]) > 4 else NEAR
        return {n["id"]: QPointF(places[n["id"]][0] * self.width(), places[n["id"]][1] * self.height() - theme.px(12)) for n in self.story["nodes"]}

    def along(self, points, t):
        """The point at part t of a path, and the corners passed so far."""
        lengths = [((b.x() - a.x()) ** 2 + (b.y() - a.y()) ** 2) ** .5 for a, b in zip(points, points[1:])]
        left, passed = t * sum(lengths), [points[0]]
        for a, b, n in zip(points, points[1:], lengths):
            if left <= n:
                return a + (b - a) * (left / n if n else 1), passed
            left -= n
            passed.append(b)
        return points[-1], passed

    def paintEvent(self, _):
        if not self.story:
            return
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        px, col, spots, s = theme.px, theme.color, self.spots(), self.step
        p.setPen(Qt.NoPen)
        p.setBrush(col("frame"))
        p.drawRoundedRect(QRectF(self.rect()), px(12), px(12))
        tone = col({"data": "f_net", "control": "f_host", "bad": "f_bad"}[s["tone"]])
        for a, b in LINKS:
            if a in spots and b in spots:
                narrow = self.story["mtu"] and (a, b) == ("r1", "r2")
                p.setPen(QPen(col("f_muted"), px(2 if narrow else 4), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(spots[a], spots[b])
                if narrow:
                    p.setPen(col("f_ink"))
                    p.setFont(theme.font(13, True))
                    middle = (spots[a] + spots[b]) / 2
                    p.drawText(QRectF(middle.x() - px(60), middle.y() - px(46), px(120), px(20)), Qt.AlignCenter, f"MTU {self.story['mtu']}")
        heads = []
        for path in s["paths"]:
            head, passed = self.along([spots[n] for n in path], self.t)
            heads.append(head)
            p.setPen(QPen(tone, px(4), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([*passed, head])
        busy = set(s["at"]) | ({x[-1] for x in s["paths"]} if self.t >= 1 else {x[0] for x in s["paths"]})
        for node in self.story["nodes"]:
            self.node(p, node, spots[node["id"]], node["id"] in busy)
        for head in heads:
            self.letter(p, head - QPointF(0, px(27) if self.t >= 1 else 0), tone, s["dropped"] and self.t >= 1)

    def node(self, p, node, at, busy):
        px, col, kind = theme.px, theme.color, node["id"]
        color = col("f_bad") if node["bad"] else col("f_ink")
        box = QRectF(at.x() - px(25), at.y() - px(21), px(50), px(42))
        p.setPen(QPen(color if busy else col("f_muted"), px(3) if busy else 1.5))
        p.setBrush(col("jack"))
        p.drawRoundedRect(box, px(9), px(9))
        p.setPen(QPen(color, px(2), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        x, y, u = at.x(), at.y(), px(10) / 10
        if kind in ("pc", "second"):
            p.drawRoundedRect(QRectF(x - 11 * u, y - 10 * u, 22 * u, 14 * u), 2, 2)
            p.drawLine(QPointF(x - 15 * u, y + 9 * u), QPointF(x + 15 * u, y + 9 * u))
        elif kind == "switch":
            for dy, d in ((-5, 1), (5, -1)):
                self.arrow(p, QPointF(x - 12 * u * d, y + dy * u), QPointF(x + 12 * u * d, y + dy * u), u)
        elif kind == "server":
            for dy in (-9, 1):
                p.drawRoundedRect(QRectF(x - 12 * u, y + dy * u, 24 * u, 8 * u), 2, 2)
                p.drawPoint(QPointF(x + 7 * u, y + (dy + 4) * u))
        else:
            p.drawEllipse(at, 13 * u, 13 * u)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                self.arrow(p, QPointF(x + 2 * dx * u, y + 2 * dy * u), QPointF(x + 9 * dx * u, y + 9 * dy * u), u * .7)
        p.setPen(color)
        wide = self.width() * (.19 if len(self.story["nodes"]) > 4 else .3)
        name = fit(p, node["name"], wide, (14, 13, 12, 11), True)
        p.drawText(QRectF(x - wide / 2, y + px(23), wide, px(19)), Qt.AlignCenter, name)
        p.setPen(col("f_muted"))
        address = fit(p, node["address"], wide, (13, 12, 11, 10), mono=True)
        p.drawText(QRectF(x - wide / 2, y + px(41), wide, px(17)), Qt.AlignCenter, address)

    @staticmethod
    def arrow(p, a, b, u):
        p.drawLine(a, b)
        d = (b - a) / max(1e-6, ((b.x() - a.x()) ** 2 + (b.y() - a.y()) ** 2) ** .5) * 4 * u
        for side in (1, -1):
            p.drawLine(b, b - d + QPointF(-d.y(), d.x()) * side)

    def letter(self, p, at, tone, dropped):
        px = theme.px
        box = QRectF(at.x() - px(15), at.y() - px(10), px(30), px(20))
        p.setPen(QPen(theme.color("frame"), px(2)))
        p.setBrush(tone)
        p.drawRoundedRect(box, px(4), px(4))
        p.drawPolyline([box.topLeft() + QPointF(px(4), px(4)), QPointF(at.x(), at.y() + px(3)), box.topRight() + QPointF(-px(4), px(4))])
        if dropped:
            for color, w in (("frame", 9), ("f_bad", 4)):
                p.setPen(QPen(theme.color(color), px(w), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(box.topLeft() - QPointF(px(3), px(3)), box.bottomRight() + QPointF(px(3), px(3)))
                p.drawLine(box.topRight() + QPointF(px(3), -px(3)), box.bottomLeft() + QPointF(-px(3), px(3)))


class Packet(QWidget):
    """Frame and packet as they are on the wire, 32 bits to a row; press a field to read about it."""
    picked = Signal(str)

    def __init__(self):
        super().__init__()
        self.setLayoutDirection(Qt.LeftToRight)
        self.data, self.words, self.cells, self.heads, self.current, self.hover = None, {}, [], [], None, None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(theme.px(410))

    def show_packet(self, data, words):
        self.data, self.words = data, words
        self.arrange()
        keys = [c[0] for c in self.cells]
        if self.current not in keys:
            self.current = next(k for k in [*data["changed"], "arp_tip", "dst", *keys] if k in keys)
        self.update()

    def rows(self):
        """Title and rows of (key, value, share of the width)."""
        d = self.data
        cell = {part: {f["key"]: f for f in d.get(part) or []} for part in ("ether", "ip", "arp", "ext")}

        def row(part, *keys, shares=None):
            return [(k, cell[part][k]["value"], s) for k, s in zip(keys, shares or [cell[part][k]["bits"] for k in keys])]
        yield "Ethernet", [row("ether", "mac_dst", "mac_src", "ethertype", shares=(41, 41, 31))]
        if d.get("arp"):
            yield "ARP", [row("arp", "arp_op", "arp_smac", "arp_sip", shares=(25, 42, 40)), row("arp", "arp_tmac", "arp_tip")]
        elif d["family"] == 4:
            yield f"IPv4, {d['size']} B", [row("ip", *k) for k in (("version", "ihl", "dscp", "length"), ("id", "flags", "offset"),
                                                                 ("ttl", "protocol", "checksum"), ("src",), ("dst",))]
        else:
            yield f"IPv6, {d['size']} B", [row("ip", *k) for k in (("version", "class", "flow"), ("payload", "next", "hop"), ("src",), ("dst",))]
        if d.get("ext"):
            yield "Fragment", [row("ext", "f_next", "f_reserved", "f_offset", "f_res", "f_more", shares=(8, 8, 9, 4, 5)), row("ext", "f_id")]
        if not d.get("arp"):
            yield "", [[("content", d["content"], 1)]]

    def arrange(self):
        self.cells, self.heads, y = [], [], 0
        px = theme.px
        for title, rows in self.rows():
            if title:
                self.heads.append((title, y))
                y += px(21)
            for row in rows:
                total, x = sum(c[2] for c in row), 0.0
                # an IPv6 address has four times the bits of an IPv4 address, and takes more room
                h = px(50 if len(row) == 1 and row[0][0] in ("src", "dst") and self.data["family"] == 6 else 40)
                for key, value, share in row:
                    w = share / total * (self.width() - 2)
                    self.cells.append((key, value, QRectF(1 + x, y + 1, w, h)))
                    x += w
                y += h
            y += px(9)
        self.setFixedHeight(round(y))

    def resizeEvent(self, _):
        if self.data:
            self.arrange()

    def paintEvent(self, _):
        if not self.data:
            return
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        px, col = theme.px, theme.color
        p.setPen(col("muted"))
        for title, y in self.heads:
            p.setFont(theme.font(14, True))
            p.drawText(QRectF(0, y, self.width(), px(19)), Qt.AlignLeft | Qt.AlignVCenter, title)
        for key, value, box in self.cells:
            changed = key in self.data["changed"]
            p.setPen(QPen(col("rule"), 1))
            p.setBrush(theme.color("pick") if changed else col("sheet" if key == self.hover else "plate"))
            p.drawRect(box)
            if changed:
                p.fillRect(QRectF(box.x(), box.bottom() - px(3), box.width(), px(3)), col("net"))
            inner = box.adjusted(px(6), px(3), -px(4), -px(4))
            p.setPen(col("muted"))
            name = fit(p, self.words[key]["title"], inner.width(), (12, 11, 10, 9))
            p.drawText(inner, Qt.AlignLeft | Qt.AlignTop, name)
            p.setPen(col("ink"))
            text = fit(p, value, inner.width(), (15, 14, 13, 12, 11, 10), True, key != "content")
            p.drawText(inner, Qt.AlignLeft | Qt.AlignBottom, text)
        for key, _, box in self.cells:
            if key == self.current:
                p.setPen(QPen(col("host") if self.hasFocus() else col("ink"), px(2)))
                p.setBrush(Qt.NoBrush)
                p.drawRect(box)

    def field(self, key):
        for part in ("ether", "ip", "arp", "ext"):
            for f in self.data.get(part) or []:
                if f["key"] == key:
                    return f
        return None

    def pick(self, key):
        self.current = key
        self.setAccessibleName(self.words[key]["title"])
        self.update()
        self.picked.emit(key)

    def at(self, pos):
        return next((key for key, _, box in self.cells if box.contains(pos)), None)

    def mousePressEvent(self, e):
        if key := self.at(e.position()):
            self.pick(key)

    def mouseMoveEvent(self, e):
        self.hover = self.at(e.position())
        self.setCursor(Qt.PointingHandCursor if self.hover else Qt.ArrowCursor)
        self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.update()

    def keyPressEvent(self, e):
        d = {Qt.Key_Right: 1, Qt.Key_Down: 1, Qt.Key_Left: -1, Qt.Key_Up: -1}.get(e.key())
        if d is None or e.modifiers() & Qt.AltModifier or not self.data:
            return super().keyPressEvent(e)
        keys = [c[0] for c in self.cells]
        self.pick(keys[(keys.index(self.current) + d) % len(keys)])

    def focusInEvent(self, _):
        self.update()

    def focusOutEvent(self, _):
        self.update()


class Journey(Page):
    board = False

    def __init__(self, window):
        super().__init__(window)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 22, 34, 22)
        box.setSpacing(12)
        top = QHBoxLayout()
        self.choice = QComboBox()
        self.choice.setAccessibleName(tr("journey"))
        for j in self.ask("journey")["journeys"]:
            if j["family"] == self.family:
                self.choice.addItem(j["title"], j["id"])
        self.choice.activated.connect(lambda _: self.start(self.choice.currentData()))
        self.summary = Text(window.concept, "muted")
        top.addWidget(self.choice)
        top.addSpacing(8)
        top.addWidget(self.summary, 1)
        top.addWidget(segments([tr("simple"), tr("in_depth")], int(window.deep), lambda i: window.set_deep(bool(i))))
        box.addLayout(top)
        self.scene = Scene()
        box.addWidget(self.scene)
        bar = QHBoxLayout()
        self.back = button(tr("back"), lambda: self.move_(-1))
        self.play = button(tr("play"), self.toggle)
        self.next = button(tr("next"), lambda: self.move_(1), "main")
        self.meter = Meter(width=13, height=20, clickable=True)
        self.meter.picked.connect(self.jump)
        self.count = label(kind="muted")
        for w in (self.back, self.play, self.next):
            bar.addWidget(w)
        bar.addSpacing(12)
        bar.addWidget(self.meter)
        bar.addWidget(self.count)
        bar.addStretch()
        box.addLayout(bar)
        cols = QHBoxLayout()
        cols.setSpacing(26)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(10)
        self.title = label(kind="h1", wrap=True)
        self.simple = Text(window.concept, "lead")
        self.deep = Text(window.concept)
        self.known = QFrame()
        self.known.setObjectName("tint")
        self.tables = QVBoxLayout(self.known)
        self.tables.setContentsMargins(16, 12, 16, 12)
        self.tables.setSpacing(4)
        for w in (self.title, self.simple, self.deep, self.known):
            left.addWidget(w)
        left.addStretch()
        right.setSpacing(6)
        self.packet = Packet()
        self.packet.picked.connect(self.explain)
        self.field = label(kind="h2", wrap=True)
        self.raw = label(kind="mono", wrap=True, select=True)
        self.about = Text(window.concept)
        self.hint = label(tr("header_hint"), "muted", wrap=True)
        for w in (self.packet, self.field, self.raw, self.about, self.hint):
            right.addWidget(w)
        right.addStretch()
        cols.addLayout(left, 5)
        cols.addLayout(right, 6)
        box.addLayout(cols)
        if window.lang not in WITH_LESSONS:
            english(self.choice, self.summary, self.title, self.simple, self.deep, self.field, self.about)
        self.note_untranslated(box)
        box.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.advance)
        self.scene.arrived.connect(self.wait)
        self.playing, self.at = False, 0
        name, step = (str(window.store.value(f"journey{self.family}", "web/0" if self.family == 4 else "web6/0")).split("/") + ["0"])[:2]
        self.load(name if self.choice.findData(name) >= 0 else self.choice.itemData(0))
        self.at = min(int(step), len(self.steps) - 1)

    def load(self, name):
        self.choice.setCurrentIndex(self.choice.findData(name))
        self.story = self.ask("journey", name=name)
        self.steps = self.story["steps"]
        self.summary.say(self.story["summary"])

    def start(self, name):
        self.load(name)
        self.stop()
        self.go(0)

    def opened(self):
        self.go(self.at)

    def hideEvent(self, _):
        self.stop()

    def go(self, i):
        self.at, s = i, self.steps[i]
        self.w.store.setValue(f"journey{self.family}", f"{self.story['id']}/{i}")
        self.timer.stop()
        self.scene.show_step(self.story, s)
        self.title.setText(s["title"])
        self.simple.say(s["simple"])
        self.deep.say(s["deep"])
        self.deep.setVisible(self.w.deep)
        self.meter.show_values([True if k <= i else None for k in range(len(self.steps))], i, [x["title"] for x in self.steps])
        self.count.setText(tr("step_of", i=i + 1, n=len(self.steps)))
        self.back.setEnabled(i > 0)
        self.next.setEnabled(i < len(self.steps) - 1)
        self.show_known(s)
        for w in (self.packet, self.field, self.raw, self.about, self.hint):
            w.setVisible(s["packet"] is not None)
        if s["packet"]:
            self.packet.show_packet(s["packet"], self.story["fields"])
            self.explain(self.packet.current)
        if self.playing and not self.scene.move_.state():
            self.wait()

    def show_known(self, s):
        """What the devices have in their tables after this step; new lines are marked."""
        clear(self.tables)
        before = self.steps[self.at - 1] if self.at else {"neighbours": [], "nat": [], "config": []}
        for key, title in (("config", "t_config"), ("neighbours", "t_neigh4" if self.family == 4 else "t_neigh6"), ("nat", "t_nat")):
            if not s[key]:
                continue
            self.tables.addWidget(label(tr(title), "h2"))
            for a, b in s[key]:
                line = label(f"{a}  {b}", "mono", wrap=True, select=True)
                if [a, b] not in before[key]:
                    line.setStyleSheet(f"color: {theme.current['net']}; font-weight: 700;")
                self.tables.addWidget(line)
        self.known.setVisible(bool(s["config"] or s["neighbours"] or s["nat"]))

    def explain(self, key):
        words, f = self.story["fields"][key], self.packet.field(key)
        self.field.setText(words["title"] + (f"  ({tr('changed')})" if key in self.packet.data["changed"] else ""))
        self.raw.setVisible(f is not None)
        if f:
            digits = f["hex"]
            bits = f"{int(digits, 16):0{f['bits']}b}" if f["bits"] <= 16 else ""
            self.raw.setText(f"{f['bits']} bit   0x{digits}" + (f"   {bits}" if bits else ""))
        else:
            self.raw.setText("")
        self.about.say(words["text"] if f else f"**{self.packet.data['content']}**\n{words['text']}")

    # ---------------------------------------------------------------- moving through the story
    def move_(self, d):
        if 0 <= self.at + d < len(self.steps):
            self.go(self.at + d)

    def jump(self, i):
        self.go(i)

    def toggle(self):
        if self.playing:
            return self.stop()
        self.playing = True
        self.play.setText(tr("pause"))
        self.go(0 if self.at == len(self.steps) - 1 else self.at)

    def stop(self):
        self.playing = False
        self.timer.stop()
        self.play.setText(tr("again") if self.at == len(self.steps) - 1 else tr("play"))

    def wait(self):
        """Time to read before the next step."""
        if self.playing:
            s = self.steps[self.at]
            self.timer.start(1500 + 45 * len(s["simple"] + (s["deep"] if self.w.deep else "")))

    def advance(self):
        if self.at < len(self.steps) - 1:
            self.go(self.at + 1)
        else:
            self.stop()


class RouteTable(QWidget):
    """One row for each route: its bits, how far they agree with the destination, and who wins."""

    def __init__(self):
        super().__init__()
        self.setLayoutDirection(Qt.LeftToRight)
        self.rows, self.best, self.bits, self.addr = [], None, 32, 0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(theme.px(560))

    def show_routes(self, name, addr, bits, rows, best):
        self.name, self.addr, self.bits, self.rows, self.best = name, addr, bits, rows, best
        self.setFixedHeight(theme.px(34 + 54 * len(rows)))
        self.update()

    def paintEvent(self, _):
        if not self.rows:
            return
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        px, col = theme.px, theme.color
        n = self.bits
        x0, x1 = px(12), self.width() - px(12)
        gap = px(5) if n == 32 else px(3)
        w = (x1 - x0 - (3 if n == 32 else 7) * gap) / n

        def x(i):
            return x0 + i * w + i // (8 if n == 32 else 16) * gap

        def digits(y, value, color):
            if n == 32:
                p.setFont(theme.font(13, True, True))
                p.setPen(color)
                for i in range(n):
                    p.drawText(QRectF(x(i), y, w, px(20)), Qt.AlignCenter, str(value >> (n - 1 - i) & 1))
            else:
                p.setFont(theme.font(13, True, True))
                p.setPen(color)
                for d in range(32):
                    p.drawText(QRectF(x(4 * d), y, 4 * w, px(20)), Qt.AlignCenter, f"{value >> (124 - 4 * d) & 15:x}")
        digits(px(6), self.addr, col("ink"))
        for r, row in enumerate(self.rows):
            y = px(34 + 54 * r)
            won = r == self.best
            if won:
                p.setPen(Qt.NoPen)
                p.setBrush(col("pick"))
                p.drawRoundedRect(QRectF(0, y, self.width(), px(50)), px(7), px(7))
            for i in range(n):
                cell = QRectF(x(i) + w * .06, y + px(25), w * .88, px(18))
                if i >= row["prefix"]:
                    p.fillRect(QRectF(cell.x(), cell.center().y() - 1, cell.width(), 2), col("rule"))
                elif i < row["common"]:
                    p.fillRect(cell, col("net"))
                elif i == row["common"]:
                    p.fillRect(cell, col("ink"))
                else:
                    p.fillRect(cell, col("rule"))
            if n == 32:
                p.setFont(theme.font(12, True, True))
                for i in range(row["prefix"]):
                    p.setPen(col("on") if i < row["common"] else col("bench") if i == row["common"] else col("ink"))
                    p.drawText(QRectF(x(i), y + px(24), w, px(20)), Qt.AlignCenter, str(row["value"] >> (n - 1 - i) & 1))
            p.setPen(col("ink"))
            p.setFont(theme.font(15, won, True))
            p.drawText(QRectF(x0, y + px(3), self.width() * .62, px(21)), Qt.AlignLeft | Qt.AlignVCenter, f"{row['net']}  {row['via'] or ''}")
            text = tr("r_hit", n=row["prefix"]) if row["matches"] else tr("r_miss", i=row["common"] + 1)
            p.setPen(col("muted") if row["matches"] else col("bad"))
            text = fit(p, text, self.width() * .36, (14, 13, 12, 11), won)
            p.drawText(QRectF(self.width() * .62, y + px(3), self.width() * .38 - px(12), px(21)), Qt.AlignRight | Qt.AlignVCenter, text)


class Routes(Page):
    board = False
    TABLE = {4: "0.0.0.0/0  203.0.113.1\n10.0.0.0/8  10.255.0.1\n10.1.0.0/16  10.255.0.2\n10.1.5.0/24  10.255.0.3\n10.1.5.128/25  10.255.0.4",
             6: "::/0  fe80::1\n2001:db8::/32  fe80::2\n2001:db8:a::/48  fe80::3\n2001:db8:a:1::/64  fe80::4\n2001:db8:a:1:8000::/65  fe80::5"}
    TRY = {4: ["10.1.5.20", "10.1.5.200", "10.1.9.9", "10.77.0.1", "198.51.100.7", "10.1.4.255"],
           6: ["2001:db8:a:1::25", "2001:db8:a:1:9000::1", "2001:db8:a:2::1", "2001:db8:b::80", "2001:db9::1"]}

    def __init__(self, window):
        super().__init__(window)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 24, 34, 24)
        box.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(label(tr("r_dest"), "h2"))
        self.dest = QLineEdit(self.TRY[self.family][0])
        self.dest.setObjectName("mono")
        self.dest.setLayoutDirection(Qt.LeftToRight)
        self.dest.setAccessibleName(tr("r_dest"))
        self.dest.setFixedWidth(theme.px(210 if self.family == 4 else 320))
        self.dest.textEdited.connect(lambda _: self.show_choice())
        top.addWidget(self.dest)
        top.addWidget(button(tr("r_another"), self.another))
        top.addStretch()
        box.addLayout(top)
        self.result = Text(window.concept, "lead")
        box.addWidget(self.result)
        cols = QHBoxLayout()
        cols.setSpacing(26)
        self.view = RouteTable()
        cols.addWidget(self.view, 2, Qt.AlignTop)
        side = QVBoxLayout()
        side.addWidget(label(tr("r_table"), "h2", wrap=True))
        side.addWidget(label(tr("r_hint"), "muted", wrap=True))
        self.table = QPlainTextEdit(self.TABLE[self.family])
        self.table.setLayoutDirection(Qt.LeftToRight)
        self.table.setAccessibleName(tr("r_table"))
        self.table.setTabChangesFocus(True)
        self.table.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.table.setMinimumHeight(theme.px(210))
        self.table.textChanged.connect(self.show_choice)
        side.addWidget(self.table)
        self.about = Text(window.concept)
        side.addWidget(self.about)
        side.addStretch()
        holder = QWidget()
        holder.setLayout(side)
        side.setContentsMargins(0, 0, 0, 0)
        holder.setMinimumWidth(theme.px(216))
        holder.setMaximumWidth(theme.px(330))
        cols.addWidget(holder, 1)
        box.addLayout(cols)
        box.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))
        lpm = window.concepts["lpm"]
        self.about.setVisible(window.lang in WITH_LESSONS)
        self.about.say(f"[[lpm|{lpm['title']}]]: {lpm['simple']}")
        self.show_choice()

    def another(self):
        choices = self.TRY[self.family]
        i = choices.index(self.dest.text()) if self.dest.text() in choices else -1
        self.dest.setText(choices[(i + 1) % len(choices)])
        self.show_choice()

    def show_choice(self):
        routes = [(line.split(None, 1) + [""])[:2] for line in bare(self.table.toPlainText()).splitlines() if line.strip()]
        try:
            addr = self.ask("inspect", net=bare(self.dest.text()).split("/")[0])
            v = self.ask("route", addr=addr["address"], routes=[{"net": net, "via": via.strip()} for net, via in routes])
            for r in v["routes"]:
                r["value"] = number_of(self.ask("inspect", net=r["net"])["start"])
        except EngineError as e:
            self.result.say(ltr(str(e)))
            return
        self.view.show_routes(addr["address"], number_of(addr["value"]), 32 if v["family"] == 4 else 128, v["routes"], v["best"])
        if v["best"] is None:
            self.result.say(tr("r_none"))
        else:
            best = v["routes"][v["best"]]
            self.result.say(tr("r_best", net=best["net"], p=best["prefix"], via=best["via"] or "?"))
