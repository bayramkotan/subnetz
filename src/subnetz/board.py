"""Everything drawn by hand: the address board, the ruler, the divided block, the meter and the icons."""
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from subnetz import theme
from subnetz.engine import spell
from subnetz.strings import tr


def blade(p, rect, color, solid, back):
    """A contact: solid like the full wire of a pair, or striped like its partner."""
    r = min(theme.px(3), rect.width() / 3)
    path = QPainterPath()
    path.addRoundedRect(rect, r, r)
    if solid:
        shine = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        shine.setColorAt(0, color.lighter(116))
        shine.setColorAt(1, color)
        p.fillPath(path, shine)
        return
    p.save()
    p.fillPath(path, back)
    p.setClipPath(path, Qt.IntersectClip)
    step = max(5.0, min(theme.px(9), rect.width() * .62))
    p.setPen(QPen(color, step * .5))
    y = rect.top() - rect.width()
    while y < rect.bottom() + rect.width():
        p.drawLine(QPointF(rect.left() - 2, y + rect.width() + 2), QPointF(rect.right() + 2, y - 2))
        y += step
    p.restore()
    p.setPen(QPen(color, 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


class Board(QWidget):
    """IPv4: four connectors with eight contacts. IPv6: two rows of four connectors with sixteen contacts."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setLayoutDirection(Qt.LeftToRight)     # bits are written from the left in every language
        self.family, self.addr, self.prefix = 4, 0xC0A80A4D, 26
        self.rows, self.focus, self.hidden = [], None, ()
        self.cursor, self.hover, self.drag, self.keys = 31, None, False, False
        self.shown = [0.0] * 32
        self.border = None
        self.move_ = QVariantAnimation(self)
        self.move_.setDuration(190)
        self.move_.setStartValue(0.0)
        self.move_.setEndValue(1.0)
        self.move_.setEasingCurve(QEasingCurve.OutCubic)
        self.move_.valueChanged.connect(self.glide)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.settle()

    @property
    def bits(self):
        return 32 if self.family == 4 else 128

    def bit(self, i):
        return self.addr >> (self.bits - 1 - i) & 1

    # ---------------------------------------------------------------- state
    def restyle(self):
        self.setFixedHeight(theme.px(236 + 26 * len(self.rows) if self.family == 4 else 292))
        self.setAccessibleName(tr("board_name", n=self.bits, p=self.prefix))
        self.update()

    def settle(self):
        """Jump to the final picture without moving."""
        self.move_.stop()
        self.shown = [float(self.bit(i)) for i in range(self.bits)]
        self.border = None
        self.restyle()

    def glide(self, t):
        self.shown = [a + (self.bit(i) - a) * t for i, a in enumerate(self.from_)]
        if self.border_from is not None:
            self.border = self.border_from + (self.place(self.prefix)[1] - self.border_from) * t if t < 1 else None
        self.update()

    def show_net(self, addr, prefix, family=4, rows=None, focus=None, hidden=()):
        same = family == self.family
        old = self.place(self.prefix) if self.width() > 200 else None
        old_x = self.border if self.border is not None else old[1] if old else None
        self.family, self.addr, self.prefix, self.hidden = family, addr, prefix, frozenset(hidden)
        if rows is not None:
            self.rows, self.focus = rows if family == 4 else [], focus
        self.cursor = min(self.cursor, self.bits - 1)
        if not same or not theme.motion or not self.isVisible():
            if not same:
                self.cursor = self.bits - 1
            return self.settle()
        self.move_.stop()
        self.from_ = list(self.shown)
        now = self.place(prefix)
        self.border_from = old_x if old and old[0] == now[0] and not self.drag else None
        self.border = self.border_from
        self.restyle()
        self.move_.start()

    # ---------------------------------------------------------------- geometry
    def layout_(self):
        px = theme.px
        left, gap = px(102), px(20)
        jack = (self.width() - left - px(26) - 3 * gap) / 4
        n = 8 if self.family == 4 else 16
        pad = px(10) if n == 8 else px(7)
        return left, gap, jack, pad, n, (jack - 2 * pad) / n

    def line(self, row):
        """Top of a row of connectors."""
        return theme.px(30) + row * theme.px(130)

    def cell(self, i):
        """Left edge, width and row of contact i."""
        left, gap, jack, pad, n, w = self.layout_()
        row, i = divmod(i, 4 * n)
        inner = 0 if n == 8 else (i % 16 // 4 - 1.5) * theme.px(2)      # a hair of space between hexadecimal digits
        return left + i // n * (jack + gap) + pad + i % n * w + inner, w, row

    def place(self, prefix):
        """Row and x of the border after `prefix` bits."""
        left, gap, jack, _, n, _ = self.layout_()
        row = min(max(prefix - 1, 0) // (4 * n), 1) if n == 16 else 0
        i = prefix - row * 4 * n
        if i % n == 0:
            return row, left + i // n * (jack + gap) - gap / 2
        return row, self.cell(prefix)[0]

    def jack_height(self):
        return theme.px(122 + 26 + 26 * len(self.rows)) if self.family == 4 else theme.px(74)

    def bit_at(self, pos):
        for i in range(self.bits):
            x, w, row = self.cell(i)
            top = self.line(row)
            if x <= pos.x() < x + w and top <= pos.y() <= top + (theme.px(138) if self.family == 4 else theme.px(74)):
                return i
        return None

    def digit_at(self, pos):
        """The octet or hexadecimal digit under the mouse, as (shift, highest value)."""
        left, gap, jack, _, _, _ = self.layout_()
        if self.family == 4:
            if pos.y() > self.line(0) + self.jack_height():
                for o in range(4):
                    if 0 <= pos.x() - left - o * (jack + gap) <= jack:
                        return 24 - 8 * o, 255
            return None
        for d in range(32):
            x, w, row = self.cell(4 * d)
            y = self.line(row) + self.jack_height()
            if x <= pos.x() < x + 4 * w and y <= pos.y() < y + theme.px(40):
                return 124 - 4 * d, 15
        return None

    # ---------------------------------------------------------------- painting
    def paintEvent(self, _):
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        px, col = theme.px, theme.color
        left, gap, jack, _, n, _ = self.layout_()
        for g in range(4 if n == 8 else 8):
            x, top = left + g % 4 * (jack + gap), self.line(g // 4)
            self.connector(p, x, top, jack, self.jack_height())
        for i in range(self.bits):
            self.contact(p, i)
        (self.octets if n == 8 else self.hexes)(p)
        self.edge(p)

    def connector(self, p, x, top, w, h):
        lip, mid, half = theme.px(8), x + w / 2, w * .17
        r = theme.px(7)
        body = QPainterPath()
        body.addRoundedRect(QRectF(x, top, w, h), r, r)
        latch = QPainterPath()
        latch.addRoundedRect(QRectF(mid - half, top - lip, 2 * half, 2 * lip), theme.px(4), theme.px(4))
        p.fillPath(body.united(latch), theme.color("jack"))

    def contact(self, p, i):
        px, col = theme.px, theme.color
        x, w, row = self.cell(i)
        four = self.family == 4
        top = self.line(row) + px(24 if four else 17)
        foot = self.line(row) + px(118 if four else 68)
        on = self.bit(i)
        network = i < self.prefix
        dim = self.focus and not self.focus[0] <= i < self.focus[1]
        slot = QRectF(x + w * .19, top, w * .62, foot - top)
        path = QPainterPath()
        path.addRoundedRect(slot, min(px(3), slot.width() / 3), min(px(3), slot.width() / 3))
        p.fillPath(path, col("slot"))
        p.setOpacity(.3 if dim else 1)
        short = px(15 if four else 9)
        h = short + (foot - top - short) * self.shown[i]
        lit = QColor(theme.mix(theme.current["f_net" if network else "f_host"], theme.current["rest_net" if network else "rest_host"], self.shown[i]))
        blade(p, QRectF(slot.x(), foot - h, slot.width(), h), lit, network, col("slot"))
        p.setFont(theme.font(11 if four and w > px(20) else 9))
        p.setPen(col("f_ink") if on else col("f_muted"))
        worth = 1 << (7 - i % 8) if four else 1 << (3 - i % 4)
        p.drawText(QRectF(x - 6, self.line(row) + px(6 if four else 3), w + 12, px(14)), Qt.AlignCenter, str(worth))
        if four:
            p.setFont(theme.font(17, bool(on), True))
            p.drawText(QRectF(x, foot + px(3), w, px(24)), Qt.AlignCenter, str(on))
        p.setOpacity(1)
        if i == self.hover or (self.keys and self.hasFocus() and i == self.cursor):
            p.setPen(QPen(col("f_ink"), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(x + w * .06, top - px(4), w * .88, foot - top + px(8)), 3, 3)

    def caption(self, p, y, text, h=24):
        for size in (14, 13, 12, 11, 10, 9):
            p.setFont(theme.font(size))
            if p.fontMetrics().horizontalAdvance(text) <= theme.px(82):
                break
        p.setPen(theme.color("f_muted"))
        p.drawText(QRectF(theme.px(12), y, theme.px(82), theme.px(h)), Qt.AlignRight | Qt.AlignVCenter, text)

    def octets(self, p):
        px, col = theme.px, theme.color
        left, gap, jack, _, _, _ = self.layout_()
        first = self.line(0) + px(121)
        self.caption(p, first, tr("row_addr"))
        mask = 0xFFFFFFFF << (32 - self.prefix) & 0xFFFFFFFF
        for r, row in enumerate(self.rows):
            bits, y = (mask if row == "mask" else self.addr & mask), first + px(26) * (r + 1)
            self.caption(p, y, tr("row_" + row))
            for i in range(32):
                x, w, _ = self.cell(i)
                on = bits >> (31 - i) & 1
                p.setFont(theme.font(17, bool(on), True))
                p.setPen(col("f_net") if on else col("f_muted"))
                p.drawText(QRectF(x, y, w, px(24)), Qt.AlignCenter, str(on))
        y = self.line(0) + self.jack_height() + px(3)
        for o in range(4):
            x, value = left + o * (jack + gap), self.addr >> (24 - 8 * o) & 255
            box = QRectF(x, y, jack, px(46))
            p.setFont(theme.font(35, True, True))
            p.setPen(col("f_ink"))
            p.drawText(box, Qt.AlignCenter, str(value))
            if o < 3:
                p.drawText(QRectF(x + jack, y, gap, px(46)), Qt.AlignCenter, ".")
            p.setFont(theme.font(13, mono=True))
            p.setPen(col("f_muted"))
            p.drawText(box.adjusted(0, px(6), -px(8), 0), Qt.AlignRight | Qt.AlignVCenter, f"{value:02X}")

    def hexes(self, p):
        px, col = theme.px, theme.color
        left, gap, jack, _, _, _ = self.layout_()
        for row, key in enumerate(("row_prefix", "row_iid")):
            self.caption(p, self.line(row) + px(26), tr(key))
            y = self.line(row) + self.jack_height() + px(1)
            for d in range(16 * row, 16 * row + 16):
                x, w, _ = self.cell(4 * d)
                faint = d in self.hidden
                p.setFont(theme.font(26, not faint, True))
                p.setPen(col("f_muted") if faint else col("f_ink"))
                p.setOpacity(.55 if faint else 1)
                p.drawText(QRectF(x, y, 4 * w, px(36)), Qt.AlignCenter, f"{self.addr >> (124 - 4 * d) & 15:x}")
            p.setOpacity(1)
            p.setPen(col("f_muted"))
            p.setFont(theme.font(24, True, True))
            for g in range(4 if row == 0 else 3):
                p.drawText(QRectF(left + g * (jack + gap) + jack, y - px(2), gap, px(36)), Qt.AlignCenter, ":")

    def edge(self, p):
        px, col = theme.px, theme.color
        row, x = self.place(self.prefix)
        if self.border is not None:
            x = self.border
        top = self.line(row)
        color = col("f_host") if self.drag or self.hover == "border" else col("f_ink")
        p.setPen(QPen(color, px(3), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, top - px(6)), QPointF(x, top + self.jack_height() + px(5)))
        tag = QRectF(x - px(26), top - px(28), px(52), px(24))
        tag.moveLeft(max(px(2), min(tag.left(), self.width() - tag.width() - px(2))))
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(tag, px(5), px(5))
        p.setPen(col("frame"))
        p.setFont(theme.font(16, True, True))
        p.drawText(tag, Qt.AlignCenter, f"/{self.prefix}")

    # ---------------------------------------------------------------- interaction
    def put(self, addr, prefix):
        addr &= (1 << self.bits) - 1
        prefix = max(0, min(self.bits, prefix))
        if (addr, prefix) != (self.addr, self.prefix):
            self.show_net(addr, prefix, self.family)
            self.changed.emit()

    def near_border(self, pos):
        px = theme.px
        row, x = self.place(self.prefix)
        y = pos.y() - self.line(row)
        if -px(29) <= y < -px(3):
            return abs(pos.x() - max(px(28), min(x, self.width() - px(28)))) < px(29)
        return abs(pos.x() - x) < px(5) and 0 <= y < self.jack_height()

    def border_for(self, pos):
        rows = 1 if self.family == 4 else 2
        row = min(range(rows), key=lambda r: abs(self.line(r) + theme.px(35) - pos.y()))
        return min((n for n in range(self.bits + 1) if self.place(n)[0] == row), key=lambda n: abs(self.place(n)[1] - pos.x()))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.near_border(e.position()):
            self.drag = True
        elif (i := self.bit_at(e.position())) is not None:
            self.cursor = i
            self.put(self.addr ^ 1 << (self.bits - 1 - i), self.prefix)
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self.drag:
            self.put(self.addr, self.border_for(pos))
            return
        self.hover = "border" if self.near_border(pos) else self.bit_at(pos)
        self.setCursor(Qt.SplitHCursor if self.hover == "border" else
                       Qt.PointingHandCursor if self.hover is not None else
                       Qt.SizeVerCursor if self.digit_at(pos) else Qt.ArrowCursor)
        if isinstance(self.hover, int):
            i = self.hover
            side = tr("bit_net") if i < self.prefix else tr("bit_host" if self.family == 4 else "bit_iid")
            worth = 1 << (7 - i % 8) if self.family == 4 else 1 << (3 - i % 4)
            QToolTip.showText(e.globalPosition().toPoint(), f"{tr('bit_tip', i=i + 1, w=worth)} ({side})", self)
        self.update()

    def mouseReleaseEvent(self, _):
        self.drag = False
        self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.update()

    def wheelEvent(self, e):
        digit = self.digit_at(e.position())
        turn = (e.angleDelta().y() > 0) - (e.angleDelta().y() < 0)
        if digit is None or not turn:
            e.ignore()
            return
        shift, top = digit
        value = (self.addr >> shift & top) + turn
        if 0 <= value <= top:
            self.put(self.addr & ~(top << shift) | value << shift, self.prefix)

    def keyPressEvent(self, e):
        k, self.keys = e.key(), True
        if k in (Qt.Key_Left, Qt.Key_Right) and not e.modifiers() & Qt.AltModifier:
            self.cursor = max(0, min(self.bits - 1, self.cursor + (1 if k == Qt.Key_Right else -1)))
        elif k in (Qt.Key_Up, Qt.Key_Down) and self.family == 6:
            self.cursor = self.cursor % 64 + (64 if k == Qt.Key_Down else 0)
        elif k == Qt.Key_Space:
            self.put(self.addr ^ 1 << (self.bits - 1 - self.cursor), self.prefix)
        elif k in (Qt.Key_Plus, Qt.Key_Minus):
            self.put(self.addr, self.prefix + (1 if k == Qt.Key_Plus else -1))
        else:
            return super().keyPressEvent(e)
        self.update()

    def focusInEvent(self, e):
        self.keys = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        self.update()

    def focusOutEvent(self, e):
        self.update()

    def resizeEvent(self, e):
        self.border = None

    def text(self):
        return f"{spell(self.addr, self.family)}/{self.prefix}"


class Ruler(QWidget):
    """The block from first to last address, with a pin where the address sits."""

    def __init__(self):
        super().__init__()
        self.setLayoutDirection(Qt.LeftToRight)
        self.info = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def show_info(self, info):
        self.info = info
        self.setFixedHeight(theme.px(106))
        self.update()

    def paintEvent(self, _):
        if not self.info:
            return
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        px, col, v = theme.px, theme.color, self.info
        x0, x1, y, h = px(2), self.width() - px(2), px(36), px(34)
        four = v["family"] == 4
        ends = four and v["prefix"] < 31
        cap = px(14) if ends else 0
        blade(p, QRectF(x0 + (cap + px(3) if cap else 0), y, x1 - x0 - (2 * cap + px(6) if cap else 0), h), col("tint2"), False, col("tint"))
        for x in (x0, x1 - cap):
            if cap:
                blade(p, QRectF(x, y, cap, h), col("brown"), True, None)
        inner0, inner1 = x0 + cap, x1 - cap
        if not four:
            x = x0 + px(8) + (x1 - x0 - px(16)) * v["place"]
        elif cap and v["position"] == 0:
            x = x0 + cap / 2
        elif cap and v["position"] == v["size"] - 1:
            x = x1 - cap / 2
        else:
            x = inner0 + (inner1 - inner0) * ((v["position"] - (1 if cap else 0) + .5) / v["usable"])
        p.setPen(QPen(col("ink"), px(3), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, px(26)), QPointF(x, y + h + px(4)))
        p.setPen(Qt.NoPen)
        p.setBrush(col("net"))
        p.drawEllipse(QPointF(x, y + h / 2), px(7), px(7))
        p.setPen(col("ink"))
        p.setFont(theme.font(16, True, True))
        width = p.fontMetrics().horizontalAdvance(v["address"]) + 4
        p.drawText(QRectF(max(0, min(x - width / 2, self.width() - width)), 0, width, px(24)), Qt.AlignCenter, v["address"])
        p.setFont(theme.font(14, mono=True))
        p.setPen(col("brown") if ends else col("muted"))
        row = QRectF(0, y + h + px(9), self.width(), px(22))
        p.drawText(row, Qt.AlignLeft, v["network"])
        last = v["broadcast"] if four else v["last"]
        if last != v["network"]:
            p.drawText(row, Qt.AlignRight, last)


class Blocks(QWidget):
    """A network drawn to scale and cut into pieces."""
    cut = Signal(int)
    join = Signal(int)

    def __init__(self, family):
        super().__init__()
        self.setLayoutDirection(Qt.LeftToRight)
        self.family, self.bits = family, 32 if family == 4 else 128
        self.parent_prefix, self.start, self.pieces, self.current, self.hover = 24, 0, [], None, None
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(theme.px(132))

    def show_pieces(self, start, prefix, pieces, current=None):
        self.start, self.parent_prefix, self.pieces, self.current = start, prefix, pieces, current
        self.update()

    def span(self, piece):
        total = 1 << (self.bits - self.parent_prefix)
        w = self.width() - 2
        return 1 + (piece["start"] - self.start) / total * w, (1 << (self.bits - piece["prefix"])) / total * w

    def at(self, pos):
        for i, piece in enumerate(self.pieces):
            x, w = self.span(piece)
            if x <= pos.x() < x + w:
                return i
        return None

    def name(self, piece):
        if self.family == 4 and self.parent_prefix >= 24:
            return f".{piece['start'] & 255}/{piece['prefix']}"
        return f"{spell(piece['start'], self.family)}/{piece['prefix']}"

    def own_part(self, piece):
        """Only the octet or group in which the pieces differ."""
        size = 8 if self.family == 4 else 16
        last = max(piece["prefix"] - 1, 0) // size
        value = piece["start"] >> (self.bits - size * (last + 1)) & ((1 << size) - 1)
        return (f".{value}" if self.family == 4 else f":{value:x}") + f"/{piece['prefix']}"

    def paintEvent(self, _):
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        px, col = theme.px, theme.color
        for i, piece in enumerate(self.pieces):
            x, w = self.span(piece)
            gap = min(px(2), w / 4)
            box = QRectF(x + gap / 2, px(20), w - gap, px(96))
            path = QPainterPath()
            r = min(px(6), box.width() / 3)
            path.addRoundedRect(box, r, r)
            taken = piece.get("name") is not None
            p.fillPath(path, col("host") if taken else col("pick") if i == self.hover else col("plate"))
            if not taken:
                p.setPen(QPen(col("muted"), 1))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
            if i == self.current:
                p.fillRect(QRectF(box.x(), px(121), box.width(), px(5)), col("net"))
            p.setPen(col("on") if taken else col("ink"))
            for text, size in [(self.name(piece), 17), (self.name(piece), 14), (self.own_part(piece), 16), (self.own_part(piece), 13)]:
                p.setFont(theme.font(size, True, True))
                if fits := p.fontMetrics().horizontalAdvance(text) < box.width() - px(12):
                    break
            if fits:
                p.drawText(box.adjusted(px(8), px(9), 0, 0), Qt.AlignLeft | Qt.AlignTop, text)
                p.setFont(theme.font(15))
                name = p.fontMetrics().elidedText(piece.get("name") or "", Qt.ElideRight, int(box.width() - px(14)))
                p.drawText(box.adjusted(px(8), px(34), 0, 0), Qt.AlignLeft | Qt.AlignTop, name)
            elif p.fontMetrics().height() < box.width() and p.fontMetrics().horizontalAdvance(text) < px(88):
                p.save()
                p.translate(x + w / 2, box.bottom() - px(7))
                p.rotate(-90)
                p.drawText(QRectF(0, -px(11), px(90), px(22)), Qt.AlignLeft | Qt.AlignVCenter, text)
                p.restore()
        # earlier cuts reach further out, so the order of halving stays visible
        for piece in self.pieces[1:]:
            low = piece["start"] - self.start
            depth = self.bits - self.parent_prefix - ((low & -low).bit_length() - 1)
            reach = max(0, 5 - depth) * px(4)
            if reach:
                x, _ = self.span(piece)
                p.setPen(QPen(col("ink"), px(2), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x, px(18) - reach), QPointF(x, px(18)))

    def mousePressEvent(self, e):
        i = self.at(e.position())
        if i is not None:
            (self.join if e.button() == Qt.RightButton else self.cut).emit(i)

    def mouseMoveEvent(self, e):
        self.hover = i = self.at(e.position())
        if i is not None:
            piece = self.pieces[i]
            QToolTip.showText(e.globalPosition().toPoint(),
                              f"{spell(piece['start'], self.family)}/{piece['prefix']}  {piece.get('name') or ''}", self)
        self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.update()


class Meter(QWidget):
    """A row of small contacts. Tall and solid: done or right. Short: wrong. Empty slot: still to come."""
    picked = Signal(int)

    def __init__(self, on_frame=False, width=11, height=22, clickable=False):
        super().__init__()
        self.values, self.current, self.on_frame, self.w, self.h = [], None, on_frame, width, height
        if clickable:
            self.setCursor(Qt.PointingHandCursor)
            self.setMouseTracking(True)
        self.clickable, self.tips = clickable, []

    def show_values(self, values, current=None, tips=()):
        self.values, self.current, self.tips = list(values), current, list(tips)
        self.setFixedSize(self.sizeHint())
        self.update()

    def sizeHint(self):
        return QSize(max(1, len(self.values)) * theme.px(self.w), theme.px(self.h + 6))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setLayoutDirection(Qt.LeftToRight)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, col = theme.px(self.w), theme.px(self.h), theme.color
        for i, v in enumerate(self.values):
            slot = QRectF(i * w + w * .16, 0, w * .68, h)
            path = QPainterPath()
            path.addRoundedRect(slot, slot.width() / 3, slot.width() / 3)
            p.fillPath(path, col("slot") if self.on_frame else col("rule"))
            if v is not None:
                full = QRectF(slot.x(), h - h * (1 if v else .4), slot.width(), h * (1 if v else .4))
                good, bad = ("f_net", "f_bad") if self.on_frame else ("green", "bad")
                blade(p, full, col(good if v else bad), True, None)
            if i == self.current:
                p.fillRect(QRectF(slot.x(), h + theme.px(3), slot.width(), theme.px(3)), col("f_ink") if self.on_frame else col("ink"))

    def mousePressEvent(self, e):
        i = int(e.position().x() // theme.px(self.w))
        if self.clickable and 0 <= i < len(self.values):
            self.picked.emit(i)

    def mouseMoveEvent(self, e):
        i = int(e.position().x() // theme.px(self.w))
        if 0 <= i < len(self.tips):
            QToolTip.showText(e.globalPosition().toPoint(), self.tips[i], self)


def icon(name):
    """Side bar icons in the board's own shapes; quiet when off, lit when the page is open."""
    result = QIcon()
    for state, a, b in ((QIcon.Off, "f_muted", "f_muted"), (QIcon.On, "f_net", "f_host")):
        side = 48
        im = QPixmap(side, side)
        im.fill(Qt.transparent)
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing)
        one, two = theme.color(a), theme.color(b)
        p.setPen(Qt.NoPen)

        def bar(x, y, w, h, c):
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x, y, w, h), 3, 3)
        if name == "bench":
            for x, y, c in ((5, 8, one), (16, 28, one), (27, 8, two), (38, 20, two)):
                bar(x, y, 7, 40 - y, c)
        elif name == "lessons":
            bar(5, 8, 17, 32, one)
            bar(26, 8, 17, 32, two)
        elif name == "journey":
            p.setPen(QPen(two, 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(12, 33), QPointF(36, 15))
            p.setPen(Qt.NoPen)
            for x, y, c in ((12, 34, one), (36, 14, one)):
                p.setBrush(c)
                p.drawEllipse(QPointF(x, y), 8.5, 8.5)
        elif name == "routes":
            p.setPen(QPen(two, 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(20, 24), QPointF(30, 37), QPointF(42, 37)])
            p.setPen(QPen(one, 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(6, 24), QPointF(20, 24), QPointF(30, 11), QPointF(42, 11)])
        elif name == "divide":
            bar(5, 8, 38, 14, one)
            bar(5, 26, 17, 14, two)
            bar(26, 26, 17, 14, two)
        elif name == "practice":
            p.setPen(QPen(one, 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(7, 26), QPointF(19, 38), QPointF(41, 11)])
        else:
            for y, w, c in ((8, 38, one), (21, 38, two), (34, 22, two)):
                bar(5, y, w, 7, c)
        p.end()
        for mode in (QIcon.Normal, QIcon.Active):
            result.addPixmap(im, mode, state)
    return result
