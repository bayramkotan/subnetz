"""The board: an address as four connectors with eight contacts each, and a border you can drag."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from subnetz import theme
from subnetz.engine import dotted
from subnetz.strings import tr


def striped(p, rect, color):
    """Host contacts look like the striped wire of a pair: white with a coloured tracer."""
    p.save()
    p.fillRect(rect, theme.color("white") if theme.color("bench").lightness() > 128 else theme.color("bench"))
    p.setClipRect(rect)
    step = theme.px(9)
    p.setPen(QPen(color, step * 0.46))
    y = rect.top() - rect.width()
    while y < rect.bottom() + rect.width():
        p.drawLine(QPointF(rect.left() - 2, y + rect.width() + 2), QPointF(rect.right() + 2, y - 2))
        y += step
    p.restore()
    p.setPen(QPen(color, 1))
    p.setBrush(Qt.NoBrush)
    p.drawRect(rect)


class Board(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.addr, self.prefix = 0xC0A80A4D, 26
        self.rows, self.focus = [], None
        self.cursor, self.hover, self.drag, self.keys = 31, None, False, False
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.restyle()

    def restyle(self):
        self.setFixedHeight(theme.px(232 + 26 * len(self.rows)))
        self.setAccessibleName(tr("board_name", p=self.prefix))
        self.update()

    def show_net(self, addr, prefix, rows=None, focus=None):
        self.addr, self.prefix = addr, prefix
        if rows is not None:
            self.rows, self.focus = rows, focus
        self.restyle()

    # ---------------------------------------------------------------- geometry
    def geometry_(self):
        left, gap, pad = theme.px(82), theme.px(18), theme.px(9)
        jack = (self.width() - left - theme.px(22) - 3 * gap) / 4
        return left, gap, pad, jack, (jack - 2 * pad) / 8

    def cell(self, i):
        left, gap, pad, jack, w = self.geometry_()
        return left + (i // 8) * (jack + gap) + pad + (i % 8) * w, w

    def border_x(self, prefix=None):
        n = self.prefix if prefix is None else prefix
        left, gap, _, jack, _ = self.geometry_()
        if n % 8 == 0:
            return left + (n // 8) * (jack + gap) - gap / 2
        return self.cell(n)[0]

    def bit_at(self, pos):
        if theme.px(34) <= pos.y() <= theme.px(170):
            for i in range(32):
                x, w = self.cell(i)
                if x <= pos.x() < x + w:
                    return i
        return None

    def octet_at(self, pos):
        left, gap, _, jack, _ = self.geometry_()
        if pos.y() > self.height() - theme.px(56):
            for o in range(4):
                if 0 <= pos.x() - left - o * (jack + gap) <= jack:
                    return o
        return None

    # ---------------------------------------------------------------- painting
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.paint(p)

    def paint(self, p):
        px, col = theme.px, theme.color
        p.fillRect(self.rect(), col("plate"))
        left, gap, pad, jack, w = self.geometry_()
        ink, muted = col("ink"), col("muted")
        top, foot = px(52), px(142)

        p.setFont(theme.font(14))
        p.setPen(muted)
        p.drawText(QRectF(px(16), px(142), left - px(20), px(26)), Qt.AlignVCenter, tr("row_addr"))

        for o in range(4):
            x = left + o * (jack + gap)
            shell = QPainterPath()
            y0, y1, notch, mid = px(28), px(172) + px(26) * len(self.rows), px(9), x + jack / 2
            shell.moveTo(x, y0 + notch)
            for a, b in ((mid - jack * .2, y0 + notch), (mid - jack * .2, y0), (mid + jack * .2, y0),
                         (mid + jack * .2, y0 + notch), (x + jack, y0 + notch), (x + jack, y1), (x, y1)):
                shell.lineTo(a, b)
            shell.closeSubpath()
            p.setPen(QPen(col("rule"), 1.5))
            p.setBrush(col("bench"))
            p.drawPath(shell)
            value = self.addr >> (24 - 8 * o) & 255
            p.setPen(ink)
            p.setFont(theme.font(31, True, True))
            base = QRectF(x, self.height() - px(54), jack, px(42))
            p.drawText(base, Qt.AlignCenter, str(value))
            p.setFont(theme.font(13, mono=True))
            p.setPen(muted)
            p.drawText(base.adjusted(0, 0, -px(4), 0), Qt.AlignRight | Qt.AlignVCenter, f"{value:02X}")
            if o < 3:
                p.setPen(ink)
                p.setFont(theme.font(31, True, True))
                p.drawText(QRectF(x + jack, base.y(), gap, base.height()), Qt.AlignCenter, ".")

        for i in range(32):
            x, w = self.cell(i)
            on = self.addr >> (31 - i) & 1
            network = i < self.prefix
            dim = self.focus and not self.focus[0] <= i < self.focus[1]
            blade = QRectF(x + w * .2, top if on else foot - px(20), w * .6, foot - top if on else px(20))
            p.setOpacity(.38 if dim else 1)
            if network:
                p.fillRect(blade, col("net"))
            else:
                striped(p, blade, col("host"))
            p.setFont(theme.font(11 if w > px(20) else 9))
            p.setPen(ink if on else muted)
            p.drawText(QRectF(x - 6, px(36), w + 12, px(15)), Qt.AlignCenter, str(1 << (7 - i % 8)))
            p.setFont(theme.font(17, bool(on), True))
            p.drawText(QRectF(x, foot + px(2), w, px(24)), Qt.AlignCenter, str(on))
            p.setOpacity(1)
            if i == self.hover or (self.keys and self.hasFocus() and i == self.cursor):
                p.setPen(QPen(ink, 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(x + 1, px(35), w - 2, foot - px(9)))

        mask = 0xFFFFFFFF << (32 - self.prefix) & 0xFFFFFFFF
        for r, row in enumerate(self.rows):
            bits, y = (mask if row == "mask" else self.addr & mask), px(170 + 26 * r)
            p.setFont(theme.font(14))
            p.setPen(muted)
            p.drawText(QRectF(px(16), y, left - px(20), px(24)), Qt.AlignVCenter, tr("row_" + row))
            for i in range(32):
                x, w = self.cell(i)
                on = bits >> (31 - i) & 1
                p.setFont(theme.font(17, bool(on), True))
                p.setPen(col("green") if on else muted)
                p.drawText(QRectF(x, y, w, px(24)), Qt.AlignCenter, str(on))

        x = self.border_x()
        p.setPen(QPen(ink, px(3)))
        p.drawLine(QPointF(x, px(22)), QPointF(x, self.height() - px(58)))
        tag = QRectF(x - px(23), px(3), px(46), px(23))
        tag.moveLeft(max(px(2), min(tag.left(), self.width() - tag.width() - px(2))))
        p.setPen(Qt.NoPen)
        p.setBrush(col("host") if self.drag or self.hover == "border" else ink)
        p.drawRoundedRect(tag, 3, 3)
        p.setPen(col("bench"))
        p.setFont(theme.font(16, True, True))
        p.drawText(tag, Qt.AlignCenter, f"/{self.prefix}")

    # ---------------------------------------------------------------- interaction
    def put(self, addr, prefix):
        addr &= 0xFFFFFFFF
        prefix = max(0, min(32, prefix))
        if (addr, prefix) != (self.addr, self.prefix):
            self.addr, self.prefix = addr, prefix
            self.restyle()
            self.changed.emit()

    def near_border(self, pos):
        x = self.border_x()
        if pos.y() < theme.px(30):
            return abs(pos.x() - max(theme.px(25), min(x, self.width() - theme.px(25)))) < theme.px(26)
        return abs(pos.x() - x) < theme.px(6) and pos.y() < self.height() - theme.px(56)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.near_border(e.position()):
            self.drag = True
        elif (i := self.bit_at(e.position())) is not None:
            self.cursor = i
            self.put(self.addr ^ 1 << (31 - i), self.prefix)
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self.drag:
            self.put(self.addr, min(range(33), key=lambda n: abs(self.border_x(n) - pos.x())))
            return
        self.hover = "border" if self.near_border(pos) else self.bit_at(pos)
        self.setCursor(Qt.SplitHCursor if self.hover == "border" else
                       Qt.PointingHandCursor if self.hover is not None else Qt.ArrowCursor)
        if isinstance(self.hover, int):
            i = self.hover
            side = tr("bit_net") if i < self.prefix else tr("bit_host")
            QToolTip.showText(e.globalPosition().toPoint(), f"{tr('bit_tip', i=i + 1, w=1 << (7 - i % 8))} ({side})", self)
        self.update()

    def mouseReleaseEvent(self, _):
        self.drag = False
        self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.update()

    def wheelEvent(self, e):
        o = self.octet_at(e.position())
        turn = (e.angleDelta().y() > 0) - (e.angleDelta().y() < 0)
        if o is None or not turn:
            e.ignore()
            return
        shift = 24 - 8 * o
        value = (self.addr >> shift & 255) + turn
        if 0 <= value <= 255:
            self.put(self.addr & ~(255 << shift) | value << shift, self.prefix)

    def keyPressEvent(self, e):
        k, self.keys = e.key(), True
        if k in (Qt.Key_Left, Qt.Key_Right) and not e.modifiers() & Qt.AltModifier:
            self.cursor = max(0, min(31, self.cursor + (1 if k == Qt.Key_Right else -1)))
        elif k == Qt.Key_Space:
            self.put(self.addr ^ 1 << (31 - self.cursor), self.prefix)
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

    def text(self):
        return f"{dotted(self.addr)}/{self.prefix}"


class Ruler(QWidget):
    """The block from first to last address, with a pin where the address sits."""

    def __init__(self):
        super().__init__()
        self.info = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def show_info(self, info):
        self.info = info
        self.setFixedHeight(theme.px(104))
        self.update()

    def paintEvent(self, _):
        if not self.info:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        px, col, v = theme.px, theme.color, self.info
        x0, x1, y, h = px(2), self.width() - px(2), px(38), px(26)
        cap = px(12) if v["prefix"] < 31 else 0
        striped(p, QRectF(x0, y, x1 - x0, h), col("host"))
        for x in (x0, x1 - cap):
            if cap:
                p.fillRect(QRectF(x, y, cap, h), col("brown"))
        inner0, inner1 = x0 + cap, x1 - cap
        pos, last = v["position"], v["size"] - 1
        if cap and pos == 0:
            x = x0 + cap / 2
        elif cap and pos == last:
            x = x1 - cap / 2
        else:
            x = inner0 + (inner1 - inner0) * ((pos - (1 if cap else 0) + .5) / v["usable"])
        p.setPen(QPen(col("ink"), px(3)))
        p.drawLine(QPointF(x, px(24)), QPointF(x, y + h + px(4)))
        p.setFont(theme.font(16, True, True))
        width = p.fontMetrics().horizontalAdvance(v["address"]) + 4
        p.drawText(QRectF(max(0, min(x - width / 2, self.width() - width)), 0, width, px(22)), Qt.AlignCenter, v["address"])
        p.setFont(theme.font(14, mono=True))
        p.setPen(col("brown") if cap else col("ink"))
        row = QRectF(0, y + h + px(8), self.width(), px(22))
        p.drawText(row, Qt.AlignLeft, v["network"])
        if v["size"] > 1:
            p.drawText(row, Qt.AlignRight, v["broadcast"])


class Blocks(QWidget):
    """A network drawn to scale and cut into pieces."""
    cut = Signal(int)
    join = Signal(int)
    picked = Signal(int)

    def __init__(self):
        super().__init__()
        self.parent_prefix, self.start, self.pieces, self.current = 24, 0, [], None
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(theme.px(120))

    def show_pieces(self, start, prefix, pieces, current=None):
        self.start, self.parent_prefix, self.pieces, self.current = start, prefix, pieces, current
        self.setFixedHeight(theme.px(120))
        self.update()

    def span(self, piece):
        total = 1 << (32 - self.parent_prefix)
        w = self.width() - 2
        return 1 + (piece["start"] - self.start) / total * w, (1 << (32 - piece["prefix"])) / total * w

    def at(self, pos):
        for i, piece in enumerate(self.pieces):
            x, w = self.span(piece)
            if x <= pos.x() < x + w:
                return i
        return None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        px, col = theme.px, theme.color
        for i, piece in enumerate(self.pieces):
            x, w = self.span(piece)
            box = QRectF(x, px(16), w, px(88))
            if piece.get("name") is None:
                p.fillRect(box, col("sheet"))
            else:
                p.fillRect(box, col("green"))
            text = col("on") if piece.get("name") is not None else col("ink")
            if i == self.current:
                p.fillRect(QRectF(x, px(106), w, px(5)), col("net"))
            p.setPen(text)
            p.setFont(theme.font(16, True, True))
            tail = "." + str(piece["start"] & 255) if self.parent_prefix >= 24 else dotted(piece["start"])
            label = f"{tail}/{piece['prefix']}"
            if p.fontMetrics().horizontalAdvance(label) < w - 8:
                p.drawText(box.adjusted(px(7), px(8), 0, 0), Qt.AlignLeft | Qt.AlignTop, label)
                p.setFont(theme.font(14))
                name = p.fontMetrics().elidedText(piece.get("name") or "", Qt.ElideRight, int(w - px(12)))
                p.drawText(box.adjusted(px(7), px(32), 0, 0), Qt.AlignLeft | Qt.AlignTop, name)
            elif p.fontMetrics().height() < w:
                p.save()
                p.translate(x + w / 2, box.bottom() - px(6))
                p.rotate(-90)
                p.drawText(QRectF(0, -px(11), px(80), px(22)), Qt.AlignLeft | Qt.AlignVCenter, label)
                p.restore()
        # earlier cuts reach further out, so the order of halving stays visible
        for piece in self.pieces[1:]:
            low = piece["start"] - self.start
            depth = 32 - self.parent_prefix - ((low & -low).bit_length() - 1)
            reach = max(0, 5 - depth) * px(4)
            x, _ = self.span(piece)
            p.setPen(QPen(col("ink"), 1.5))
            p.drawLine(QPointF(x, px(16) - reach), QPointF(x, px(104)))
        p.setPen(QPen(col("ink"), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(1, px(16), self.width() - 2, px(88)))

    def mousePressEvent(self, e):
        i = self.at(e.position())
        if i is not None:
            (self.join if e.button() == Qt.RightButton else self.cut).emit(i)

    def mouseMoveEvent(self, e):
        i = self.at(e.position())
        if i is not None:
            piece = self.pieces[i]
            QToolTip.showText(e.globalPosition().toPoint(), f"{dotted(piece['start'])}/{piece['prefix']}  {piece.get('name') or ''}", self)
