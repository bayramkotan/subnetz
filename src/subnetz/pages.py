"""The pages of the window, all but the two in journey.py."""
import csv
import html
import random

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QSizePolicy, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from subnetz import theme
from subnetz.board import Blocks, Meter, Ruler
from subnetz.engine import EngineError, ask, number_of, spell
from subnetz.strings import WITH_LESSONS, bare, ltr, number, rtl, tr
from subnetz.widgets import LinkLabel, Steps, Text, button, clear, english, label, rfc_links, scroller, segments


# Turkish order; it leaves English titles in English order too
ALPHABET = " -./:0123456789abcçdefgğhıijklmnoöpqrsştuüvwxyz"


class Page(QWidget):
    board = True      # is the address board shown above this page?

    def __init__(self, window):
        super().__init__()
        self.w, self.family = window, window.family
        self.setObjectName("page")

    def ask(self, op, **fields):
        return ask(op, self.w.lang, **fields)

    def note_untranslated(self, box):
        """Lessons and concepts come to the newer languages later; until then say why they are in English."""
        if self.w.lang not in WITH_LESSONS:
            box.addWidget(label(tr("untranslated"), "muted", wrap=True))

    def opened(self):
        pass

    def net_changed(self, info):
        pass


class Workbench(Page):
    FACTS = {
        4: [("f_network", "network", "network-address"), ("f_first", "first", "usable"), ("f_last", "last", "usable"),
            ("f_broadcast", "broadcast", "broadcast"), ("f_size", "size", "prefix"), ("f_usable", "usable", "usable"),
            ("f_mask", "mask", "mask"), ("f_wildcard", "wildcard", "wildcard"), ("f_class", "class", "class"),
            ("f_hex", "hex", "hex"), ("f_ptr", "ptr", "ptr")],
        6: [("f_full", "full", "compression"), ("f_network", "network", "network-address"), ("f_last6", "last", "broadcast"),
            ("f_size", "size", "ipv6"), ("f_nets64", "nets64", "net64"), ("f_solicited", "solicited", "solicited"),
            ("f_mac", "mac", "mac"), ("f_inner", "inner_v4", "tunnel"), ("f_ptr", "ptr", "ptr")]}

    def __init__(self, window):
        super().__init__(window)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 24, 34, 24)
        box.setSpacing(6)
        self.lead = label(kind="h1", wrap=True, select=True)
        self.kind = Text(window.concept, "lead")
        self.kind.setMaximumWidth(theme.px(1040))
        box.addWidget(self.lead)
        box.addWidget(self.kind)
        box.addSpacing(theme.px(14))
        self.ruler = Ruler()
        box.addWidget(self.ruler)
        box.addSpacing(theme.px(12))
        cols = QHBoxLayout()
        cols.setSpacing(theme.px(52))
        side = QVBoxLayout()
        side.setSpacing(theme.px(12))
        side.addWidget(label(tr("how"), "h2"))
        self.how = Steps(window.concept)
        side.addWidget(self.how)
        side.addStretch()
        cols.addLayout(side, 5)
        grid = QGridLayout()
        grid.setHorizontalSpacing(theme.px(22))
        grid.setVerticalSpacing(theme.px(8))
        self.cells = {}
        for r, (name, key, concept) in enumerate(self.FACTS[self.family]):
            head = LinkLabel(window.concept, concept, tr(name))
            head.setObjectName("muted")
            head.setMinimumHeight(theme.px(23))
            head.setMinimumWidth(min(head.sizeHint().width(), theme.px(130)))
            head.setWordWrap(True)
            value = label(kind="mono", select=True, wrap=key == "ptr" and self.family == 6)
            grid.addWidget(head, r, 0, Qt.AlignTop)
            grid.addWidget(value, r, 1)
            self.cells[key] = (head, value)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(self.cells), 1)
        cols.addLayout(grid, 6)
        box.addLayout(cols)
        box.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))

    def net_changed(self, v):
        if v["family"] != self.family:
            return
        for key, (head, cell) in self.cells.items():
            x = v[key]
            for part in (head, cell):
                part.setVisible(x is not None)
            if key == "size" and self.family == 6:
                cell.setText(f"2<sup>{v['bits']}</sup>" + (f" = {number(x)}" if v["bits"] <= 64 else ""))
            elif key == "ptr" and self.family == 6:
                cell.setText(x.replace(".", ".\u200b"))
            elif isinstance(x, int) or key == "nets64" and x:
                cell.setText(number(x))
            else:
                cell.setText(x or "")
        self.lead.setText(tr("lead_" + v["role"], a=v["address"], c=v["cidr"]))
        concept = v["scope"] if v["scope"] in self.w.concepts else None
        name = f"[[{concept}|{v['scope_name']}]]" if concept else v["scope_name"]
        simple = self.w.concepts[concept]["simple"] if concept and self.w.lang in WITH_LESSONS else ""
        block = f" ({v['scope_block']})" if v["scope_block"] and v["scope_block"] not in simple else ""
        self.kind.say(f"**{name}**{block}" + (f". {simple}" if simple else ""))
        self.ruler.show_info(v)
        self.how.say(self.reasons(v))

    @staticmethod
    def reasons(v):
        p = v["prefix"]
        if v["family"] == 6:
            if p == 128:
                return [tr("how6_128")]
            lines = [tr("how6_b" if v["rest"] else "how6_a", p=p, d=v["digits"], r=v["rest"]), tr("how6_c", net=v["network"])]
            if p < 64:
                lines.append(tr("how6_d", p=p, k=64 - p, n=number(v["nets64"])))
            if p <= 64:
                lines.append(tr("how6_e"))
            else:
                lines.append(tr("how6_127" if p == 127 else "how6_f"))
            if v["mac"]:
                lines.append(tr("how6_g", mac=v["mac"]))
            return lines
        if p == 0:
            return [tr("how_0")]
        if p == 32:
            return [tr("how_32")]
        shift = 24 - 8 * (v["octet"] - 1)
        value, step = v["value"] >> shift & 255, v["step"]
        a = value // step * step
        lines = [tr("how_1", octet=v["octet"], m=256 - step), tr("how_2", m=256 - step, step=step)]
        if step > 1:
            lines.append(tr("how_3", v=value, a=a, b=a + step - 1))
        lines.append(tr("how_31") if p == 31 else tr("how_4", net=v["network"], bc=v["broadcast"]))
        return lines


class Lessons(Page):
    def __init__(self, window):
        super().__init__(window)
        self.lessons = [x for x in self.ask("lessons") if x["id"].startswith("v6-") == (self.family == 6)]
        cols = QHBoxLayout(self)
        cols.setContentsMargins(0, 0, 0, 0)
        cols.setSpacing(0)
        aside = QFrame()
        aside.setObjectName("aside")
        aside.setFixedWidth(theme.px(306))
        inner = QVBoxLayout(aside)
        inner.setContentsMargins(16, 20, 14, 12)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentRowChanged.connect(lambda i: i >= 0 and i != self.at[0] and self.go(i, 0))
        inner.addWidget(self.list)
        cols.addWidget(aside)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(38, 24, 38, 24)
        box.setSpacing(14)
        top = QHBoxLayout()
        self.meter = Meter(width=13, height=20, clickable=True)
        self.meter.picked.connect(lambda k: self.go(self.at[0], k))
        self.count = label(kind="muted")
        top.addWidget(self.meter)
        top.addSpacing(6)
        top.addWidget(self.count)
        top.addStretch()
        top.addWidget(segments([tr("simple"), tr("in_depth")], int(window.deep), lambda i: window.set_deep(bool(i))))
        box.addLayout(top)
        self.title = label(kind="h1", wrap=True)
        self.simple = Text(window.concept, "lead")
        self.deep = Text(window.concept)
        self.goal = QFrame()
        self.goal.setObjectName("goal")
        g = QHBoxLayout(self.goal)
        g.setContentsMargins(18, 14, 18, 14)
        g.setSpacing(14)
        self.goal_head = label(kind="h2")
        self.goal_text = label(wrap=True)
        g.addWidget(self.goal_head)
        g.addWidget(self.goal_text, 1)
        nav = QHBoxLayout()
        self.back = button(tr("back"), lambda: self.move_(-1))
        self.next = button(tr("next"), lambda: self.move_(1), "main")
        nav.addWidget(self.back)
        nav.addWidget(self.next)
        nav.addSpacing(12)
        nav.addWidget(button(tr("reset_board"), self.set_board))
        self.watch = button(tr("watch"), lambda: window.open_journey(self.step["journey"]))
        nav.addWidget(self.watch)
        nav.addStretch()
        for w in (self.title, self.simple, self.deep, self.goal):
            w.setMaximumWidth(theme.px(740))
            box.addWidget(w)
        english(*([] if window.lang in WITH_LESSONS else [self.list, self.title, self.simple, self.deep, self.goal_text]))
        box.addSpacing(4)
        box.addLayout(nav)
        self.note_untranslated(box)
        box.addStretch()
        cols.addWidget(scroller(body), 1)
        lesson, step = window.store.value(f"lesson{self.family}", "0/0").split("/")
        self.at = (min(int(lesson), len(self.lessons) - 1), 0)
        self.at = (self.at[0], min(int(step), len(self.lessons[self.at[0]]["steps"]) - 1))
        self.fill_list()

    def seen(self):
        return set(filter(None, self.w.store.value("seen", "").split(",")))

    def fill_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        seen = self.seen()
        for i, lesson in enumerate(self.lessons):
            n, total = sum(f"{lesson['id']}.{s}" in seen for s in range(len(lesson["steps"]))), len(lesson["steps"])
            item = QListWidgetItem(f"{i + 1}. {lesson['title']}" + ("   ✓" if n == total else ""))
            item.setToolTip(lesson["summary"])
            self.list.addItem(item)
        self.list.setCurrentRow(self.at[0])
        self.list.blockSignals(False)

    @property
    def step(self):
        return self.lessons[self.at[0]]["steps"][self.at[1]]

    def opened(self):
        self.go(*self.at)

    def go(self, lesson, step):
        self.at = (lesson, step)
        s, steps = self.step, self.lessons[lesson]["steps"]
        seen = self.seen() | {f"{self.lessons[lesson]['id']}.{step}"}
        self.w.store.setValue("seen", ",".join(sorted(seen)))
        self.w.store.setValue(f"lesson{self.family}", f"{lesson}/{step}")
        self.fill_list()
        self.w.show_progress()
        name = self.lessons[lesson]["id"]
        self.meter.show_values([True if f"{name}.{k}" in seen else None for k in range(len(steps))], step, [x["title"] for x in steps])
        self.count.setText(tr("step_of", i=step + 1, n=len(steps)))
        self.title.setText(s["title"])
        self.simple.say(s["simple"])
        self.deep.say(s["deep"])
        self.deep.setVisible(self.w.deep)
        self.goal.setVisible("goal" in s)
        self.goal_text.setText(s.get("goal_text", ""))
        self.watch.setVisible("journey" in s)
        self.reached = False
        self.back.setEnabled((lesson, step) != (0, 0))
        last = step == len(steps) - 1
        self.next.setText(tr("next_lesson") if last and lesson < len(self.lessons) - 1 else tr("next"))
        self.next.setEnabled(not last or lesson < len(self.lessons) - 1)
        self.set_board()

    def set_board(self):
        self.w.show_net(self.step["net"], self.step.get("rows", []), self.step.get("focus"))

    def move_(self, d):
        lesson, step = self.at
        step += d
        if step < 0:
            if lesson == 0:
                return
            lesson, step = lesson - 1, len(self.lessons[lesson - 1]["steps"]) - 1
        elif step >= len(self.lessons[lesson]["steps"]):
            if lesson == len(self.lessons) - 1:
                return
            lesson, step = lesson + 1, 0
        self.go(lesson, step)

    def net_changed(self, info):
        goal = self.step.get("goal")
        self.reached = bool(goal) and (self.reached or all(info.get(k) == v for k, v in goal.items()))
        self.goal_head.setText(tr("done") if self.reached else tr("try"))
        self.goal.setProperty("done", self.reached)
        self.goal.style().polish(self.goal)


class Divide(Page):
    LIMIT = 64

    def __init__(self, window):
        super().__init__(window)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 22, 34, 22)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(label(tr("block"), "h2"))
        self.bits = 32 if self.family == 4 else 128
        self.block = QLineEdit("192.168.10.0/24" if self.family == 4 else "2001:db8:a::/48")
        self.block.setObjectName("mono")
        self.block.setLayoutDirection(Qt.LeftToRight)
        self.block.setAccessibleName(tr("block"))
        self.block.setFixedWidth(theme.px(210 if self.family == 4 else 290))
        self.block.returnPressed.connect(self.start)
        top.addWidget(self.block)
        top.addWidget(button(tr("start"), self.start))
        top.addSpacing(theme.px(14))
        top.addWidget(label(tr("equal"), "muted"))
        self.equal = QComboBox()
        self.equal.setAccessibleName(tr("equal"))
        self.equal.activated.connect(lambda i: i and self.cut_equal(i))
        top.addWidget(self.equal)
        self.note = label(tr("divide_hint"), "muted", wrap=True)
        top.addStretch()
        box.addLayout(top)
        second = QHBoxLayout()
        second.addWidget(self.note, 1)
        second.addWidget(button(tr("export"), self.export))
        box.addLayout(second)
        self.blocks = Blocks(self.family)
        self.blocks.cut.connect(self.cut)
        self.blocks.join.connect(self.join)
        box.addWidget(self.blocks)
        cols = QHBoxLayout()
        cols.setSpacing(22)
        heads = (("f_network", "f_first", "f_last", "f_broadcast", "hosts", "name") if self.family == 4 else
                 ("f_network", "f_last6", "f_nets64"))
        self.table = QTableWidget(0, len(heads))
        self.table.setHorizontalHeaderLabels([tr(k) for k in heads])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(theme.px(32))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setMinimumHeight(theme.px(190))
        self.table.currentCellChanged.connect(lambda r, *_: r >= 0 and self.pick(r))
        cols.addWidget(self.table, 1)
        side = QVBoxLayout()
        if self.family == 4:
            side.addWidget(label(tr("needs"), "h2", wrap=True))
            side.addWidget(label(tr("needs_hint"), "muted", wrap=True))
            self.needs = QPlainTextEdit(bare(tr("needs_sample")))
            self.needs.setAccessibleName(tr("needs"))
            self.needs.setTabChangesFocus(True)
            side.addWidget(self.needs, 1)
            side.addWidget(button(tr("fit"), self.fit, "main"))
        else:
            side.addWidget(label(tr("sizes6"), "h2"))
            sizes = Text(window.concept)
            sizes.say(tr("sizes6_text"))
            side.addWidget(sizes)
            side.addStretch()
        holder = QWidget()
        holder.setLayout(side)
        side.setContentsMargins(0, 0, 0, 0)
        holder.setFixedWidth(theme.px(224))
        cols.addWidget(holder)
        box.addLayout(cols, 1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))
        self.pieces, self.current = [], 0
        self.load()

    def say(self, text, bad=False):
        self.note.setText(text)
        self.note.setObjectName("bad" if bad else "muted")
        self.note.style().polish(self.note)

    def load(self):
        try:
            v = self.ask("inspect", net=bare(self.block.text()))
        except EngineError as e:
            self.say(ltr(str(e)), True)
            return False
        if v["family"] != self.family:
            self.say(self.ask_wrong_family(), True)
            return False
        self.parent_ = (number_of(v["start"]), v["prefix"])
        self.block.setText(v["cidr"])
        self.pieces, self.current = [{"start": number_of(v["start"]), "prefix": v["prefix"]}], 0
        self.equal.clear()
        self.equal.addItem("…")
        for k in range(1, min(6, self.bits - v["prefix"]) + 1):
            self.equal.addItem(f"{1 << k} × /{v['prefix'] + k}")
        self.say(tr("divide_hint"))
        self.draw()
        return True

    def ask_wrong_family(self):
        """The engine already has the words for this."""
        try:
            self.ask("same", a="::" if self.family == 6 else "0.0.0.0", b=self.block.text())
        except EngineError as e:
            return ltr(str(e))
        return ""

    def cut_equal(self, k):
        start, prefix = self.parent_
        size = 1 << (self.bits - prefix - k)
        self.pieces = [{"start": start + i * size, "prefix": prefix + k} for i in range(1 << k)]
        self.equal.setCurrentIndex(0)
        self.say(tr("divide_hint"))
        self.pick(0)

    def start(self):
        if self.load():
            self.pick(0)

    def opened(self):
        self.pick(self.current)

    def draw(self):
        self.pieces.sort(key=lambda x: x["start"])
        self.blocks.show_pieces(*self.parent_, self.pieces, self.current)
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.pieces))
        for r, piece in enumerate(self.pieces):
            v = self.ask("inspect", net=self.cidr(piece))
            row = ((v["cidr"], v["first"], v["last"], v["broadcast"], number(v["usable"]), piece.get("name") or "")
                   if self.family == 4 else (v["cidr"], v["last"], number(v["nets64"]) if v["nets64"] else ""))
            for c, text in enumerate(row):
                item = QTableWidgetItem(ltr(text))
                item.setToolTip(ltr(text))
                self.table.setItem(r, c, item)
        self.table.setCurrentCell(self.current, 0)
        self.table.blockSignals(False)

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("export").rstrip("…"), "subnetz-plan.pdf", tr("saved_as"))
        if path:
            ok = self.write_plan(path)
            self.say(ltr(tr("saved" if ok else "save_failed", x=path)), not ok)

    def write_plan(self, path):
        """The table as it is on the page: CSV for a spreadsheet, anything else as PDF."""
        heads = [self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount())]
        rows = [[bare(self.table.item(r, c).text()) for c in range(len(heads))] for r in range(self.table.rowCount())]
        try:
            if path.lower().endswith(".csv"):
                with open(path, "w", newline="", encoding="utf-8-sig") as f:       # the mark tells Excel that this is UTF-8
                    csv.writer(f).writerows([heads, *rows])
                return True
            with open(path, "ab"):       # QPdfWriter does not say when a place cannot be written
                pass
        except OSError:
            return False
        cell = '<td style="border-bottom:1px solid #bbb;padding:4px 10px 4px 2px" nowrap>'
        lines = "".join("<tr>" + "".join(f"{cell}{html.escape(x)}</td>" for x in row) + "</tr>" for row in rows)
        top = "".join(f'<th align="left" style="padding:4px 10px 4px 2px">{html.escape(x)}</th>' for x in heads)
        doc = QTextDocument()
        font = theme.font(12)
        font.setPointSizeF(9.5)       # paper has no pixels
        doc.setDefaultFont(font)
        doc.setHtml(f'<body style="color:#000"><h2>{html.escape(self.block.text())}</h2><table cellspacing="0"><thead><tr>{top}</tr></thead>'
                    f"{lines}</table></body>")
        writer = QPdfWriter(path)
        writer.setPageSize(QPageSize(QPageSize.A4))
        writer.setTitle(f"subnetz {self.block.text()}")
        doc.print_(writer)
        return True

    def pick(self, i):
        self.current = min(i, len(self.pieces) - 1)
        piece = self.pieces[self.current]
        self.w.show_net(self.cidr(piece), [], None)
        self.draw()

    def cidr(self, piece):
        return f"{spell(piece['start'], self.family)}/{piece['prefix']}"

    def cut(self, i):
        piece = self.pieces[i]
        if piece["prefix"] == self.bits:
            return self.say(tr("too_small"), True)
        if len(self.pieces) >= self.LIMIT:
            return self.say(tr("too_many"), True)
        p = piece["prefix"] + 1
        self.pieces[i:i + 1] = [{"start": piece["start"], "prefix": p}, {"start": piece["start"] + (1 << (self.bits - p)), "prefix": p}]
        self.say(tr("divide_hint"))
        self.pick(i)

    def join(self, i):
        piece = self.pieces[i]
        if piece["prefix"] == self.parent_[1]:
            return
        size = 1 << (self.bits - piece["prefix"])
        other = next((x for x in self.pieces if x["start"] == piece["start"] ^ size and x["prefix"] == piece["prefix"]), None)
        if other is None:
            return self.say(tr("no_buddy"), True)
        self.pieces = [x for x in self.pieces if x is not piece and x is not other]
        start = min(piece["start"], other["start"])
        self.pieces.append({"start": start, "prefix": piece["prefix"] - 1})
        self.pieces.sort(key=lambda x: x["start"])
        self.say(tr("divide_hint"))
        self.pick(next(k for k, x in enumerate(self.pieces) if x["start"] == start))

    def fit(self):
        needs = []
        for n, line in enumerate(bare(self.needs.toPlainText()).splitlines(), 1):
            if not line.strip():
                continue
            name, _, hosts = line.strip().replace("=", " ").replace(":", " ").rpartition(" ")
            if not (hosts.isascii() and hosts.isdigit()) or len(hosts) > 10:
                return self.say(tr("need_line", n=n), True)
            needs.append({"name": name.strip() or hosts, "hosts": int(hosts)})
        try:
            v = self.ask("vlsm", net=bare(self.block.text()), needs=needs)
        except EngineError as e:
            return self.say(ltr(str(e)), True)
        self.parent_ = (v["parent"]["start"], v["parent"]["prefix"])
        self.block.setText(v["parent"]["cidr"])
        self.pieces = [{"start": a["start"], "prefix": a["prefix"], "name": a["name"]} for a in v["allocations"]]
        self.pieces += [{"start": f["start"], "prefix": f["prefix"]} for f in v["free"]]
        self.pieces.sort(key=lambda x: x["start"])
        self.say(tr("divide_hint"))
        self.pick(0)


class Practice(Page):
    board = False
    KINDS = {4: ["mixed4", "to_binary", "from_binary", "prefix_to_mask", "mask_to_prefix", "network", "broadcast", "last_host",
                 "host_count", "same_network", "prefix_for_hosts", "subnet_count", "scope", "summarize"],
             6: ["mixed6", "v6_shorten", "v6_expand", "v6_valid", "v6_type", "v6_network", "v6_subnets", "v6_eui64",
                 "v6_solicited"]}

    def __init__(self, window):
        super().__init__(window)
        self.q, self.results = None, window.results
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(38, 28, 38, 28)
        box.setSpacing(14)
        top = QHBoxLayout()
        self.kind = QComboBox()
        for k in self.KINDS[self.family]:
            self.kind.addItem(tr("mixed") if k.startswith("mixed") else self.ask("quiz", kind=k, seed=1)["title"], k)
        self.kind.setMaxVisibleItems(20)
        self.kind.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.kind.setMinimumWidth(theme.px(160))
        self.kind.currentIndexChanged.connect(lambda _: self.ask_new())
        self.level = int(window.store.value("level", 1))
        top.addWidget(self.kind)
        top.addWidget(segments([tr(f"level_{i}") for i in (1, 2, 3)], self.level - 1, self.set_level))
        top.addStretch()
        self.score = label(kind="muted")
        self.meter = Meter(width=12, height=22)
        top.addWidget(self.score)
        top.addSpacing(8)
        top.addWidget(self.meter)
        box.addLayout(top)
        box.addSpacing(10)
        self.prompt = Text(window.concept, "h1")
        self.prompt.setMaximumWidth(theme.px(860))
        box.addWidget(self.prompt)
        self.area = QVBoxLayout()
        self.area.setSpacing(8)
        box.addLayout(self.area)
        self.hint = Text(window.concept, "muted")
        self.hint.setMaximumWidth(theme.px(720))
        box.addWidget(self.hint)
        self.verdict = label()
        self.steps = Steps(window.concept)
        self.steps.setMaximumWidth(theme.px(800))
        box.addWidget(self.verdict)
        box.addWidget(self.steps)
        box.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))

    def show_score(self):
        streak = next((i for i, ok in enumerate(reversed(self.results)) if not ok), len(self.results))
        self.score.setText(tr("score", r=sum(self.results), n=len(self.results), s=streak) if self.results else "")
        self.meter.setVisible(bool(self.results))
        self.meter.show_values(self.results[-12:])

    def set_level(self, i):
        self.level = i + 1
        self.w.store.setValue("level", self.level)
        self.ask_new()

    def opened(self):
        self.show_score()
        if self.q is None:
            self.ask_new()
        else:
            self.w.show_board(self.answered)

    def ask_new(self, seed=None):
        self.query = dict(kind=self.kind.currentData(), level=self.level, seed=seed or random.randrange(1, 1 << 31))
        self.q = self.ask("quiz", **self.query)
        self.answered = False
        self.w.show_board(False)
        self.prompt.say(self.q["prompt"])
        self.hint.hide()
        self.verdict.hide()
        self.steps.hide()
        clear(self.area)
        row = QHBoxLayout()
        self.input = None
        self.choice_buttons = []
        if self.q["choices"]:
            grid = QGridLayout()
            grid.setSpacing(theme.px(10))
            for i, c in enumerate(self.q["choices"]):
                b = button(c["label"], lambda c=c: self.answer(c["id"]), "choice")
                b.setFixedWidth(theme.px(320))
                self.choice_buttons.append((c["id"], b))
                grid.addWidget(b, i // 2, i % 2)
            grid.setColumnStretch(2, 1)
            self.area.addLayout(grid)
            self.area.addSpacing(theme.px(6))
        else:
            self.input = QLineEdit()
            self.input.setObjectName("answer")
            if rtl():
                self.input.setAlignment(Qt.AlignLeft | Qt.AlignAbsolute)
            self.input.setPlaceholderText(tr("your_answer"))
            self.input.setAccessibleName(tr("your_answer"))
            self.input.setMinimumWidth(theme.px(360))
            self.input.setMaximumWidth(theme.px(360 if self.family == 4 else 620))
            self.input.returnPressed.connect(self.enter)
            row.addWidget(self.input, 100)
        self.main = button(tr("check"), self.enter, "main")
        self.main.setVisible(self.input is not None)
        self.hint_button = button(tr("hint"), self.show_hint)
        row.addWidget(self.main)
        row.addWidget(self.hint_button)
        row.addStretch(1)
        self.area.addLayout(row)
        if self.input:
            self.input.setFocus()

    def show_hint(self):
        self.hint.say(self.q["hint"])
        self.hint.show()

    def enter(self):
        if self.answered:
            self.ask_new()
        elif self.input and self.input.text().strip():
            self.answer(bare(self.input.text()))

    def answer(self, text):
        if self.answered:
            return
        r = self.ask("check", answer=text, **self.query)
        self.answered = True
        self.results.append(r["correct"])
        self.show_score()
        self.verdict.setText(tr("right") if r["correct"] else tr("wrong", a=r["answer_label"]))
        self.verdict.setObjectName("good" if r["correct"] else "miss")
        self.verdict.style().polish(self.verdict)
        self.verdict.show()
        self.steps.say(r["steps"])
        self.steps.show()
        self.hint_button.hide()
        if self.input:
            self.input.setReadOnly(True)
        for _, b in self.choice_buttons:
            b.setEnabled(False)
        self.main.setText(tr("new_q"))
        self.main.show()
        self.main.setFocus()
        if r["board"]:
            kind = self.q["kind"]
            self.w.show_net(r["board"], ["mask", "network"] if kind in ("network", "same_network") else
                            ["mask"] if "mask" in kind else [], [24, 32] if "binary" in kind else [104, 128] if kind == "v6_solicited" else None)
            self.w.show_board(True)


class Concepts(Page):
    board = False

    def __init__(self, window):
        super().__init__(window)
        cols = QHBoxLayout(self)
        cols.setContentsMargins(0, 0, 0, 0)
        cols.setSpacing(0)
        left = QVBoxLayout()
        left.setContentsMargins(16, 20, 14, 12)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("search"))
        self.search.setAccessibleName(tr("search"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        self.list = QListWidget()
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(lambda item, _: item and self.show_(item.data(Qt.UserRole)))
        self.empty = label(kind="muted", wrap=True)
        left.addWidget(self.search)
        left.addWidget(self.empty)
        left.addWidget(self.list, 1)
        holder = QFrame()
        holder.setObjectName("aside")
        holder.setLayout(left)
        holder.setFixedWidth(theme.px(320))
        cols.addWidget(holder)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(38, 28, 38, 28)
        box.setSpacing(14)
        self.title = label(kind="h1", wrap=True)
        self.simple = Text(self.jump, "lead")
        self.deep = Text(self.jump)
        self.rfc = label()
        self.rfc.setOpenExternalLinks(True)
        for w in (self.title, self.simple, self.deep, self.rfc):
            w.setMaximumWidth(theme.px(720))
            box.addWidget(w)
        english(*([] if window.lang in WITH_LESSONS else [self.list, self.title, self.simple, self.deep]))
        self.note_untranslated(box)
        box.addStretch()
        cols.addWidget(scroller(body), 1)
        self.filter("")

    def filter(self, text):
        keep = self.list.currentItem().data(Qt.UserRole) if self.list.currentItem() else None

        def fold(s):
            return s.replace("İ", "i").replace("I", "ı" if self.w.lang == "tr" else "i").lower()
        q = fold(text.strip())
        self.list.clear()
        for key, c in sorted(self.w.concepts.items(), key=lambda kv: [ALPHABET.find(ch) for ch in fold(kv[1]["title"])]):
            if all(word in fold(" ".join((key, c["title"], c["simple"], c["deep"], c.get("rfc", "")))) for word in q.split()):
                item = QListWidgetItem(c["title"])
                item.setData(Qt.UserRole, key)
                self.list.addItem(item)
                if key == keep:
                    self.list.setCurrentItem(item)
        self.empty.setVisible(not self.list.count())
        self.empty.setText(tr("nothing", q=text.strip()))
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)

    def show_(self, key):
        c = self.w.concepts[key]
        self.title.setText(c["title"])
        self.simple.say(c["simple"])
        self.deep.say(c["deep"])
        self.rfc.setText(rfc_links(c.get("rfc", "")))

    def jump(self, key):
        self.search.clear()
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == key:
                self.list.setCurrentRow(i)


def copy(text):
    QGuiApplication.clipboard().setText(text)
