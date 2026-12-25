"""The five pages under the board."""
import random

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QSizePolicy, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from subnetz import theme
from subnetz.board import Blocks, Ruler
from subnetz.engine import EngineError, ask, dotted
from subnetz.strings import number, tr
from subnetz.widgets import LinkLabel, Text, button, clear, label, rfc_links, scroller, segments


# Turkish order; it leaves English titles in English order too
ALPHABET = " -./0123456789abcçdefgğhıijklmnoöpqrsştuüvwxyz"


class Page(QWidget):
    board = True      # is the address board shown above this page?

    def __init__(self, window):
        super().__init__()
        self.w = window
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground)

    def ask(self, op, **fields):
        return ask(op, self.w.lang, **fields)

    def opened(self):
        pass

    def net_changed(self, info):
        pass


class Workbench(Page):
    FACTS = [("f_network", "network", "network-address"), ("f_first", "first", "usable"), ("f_last", "last", "usable"),
             ("f_broadcast", "broadcast", "broadcast"), ("f_size", "size", "prefix"), ("f_usable", "usable", "usable"),
             ("f_mask", "mask", "mask"), ("f_wildcard", "wildcard", "wildcard"), ("f_scope", "scope", None),
             ("f_role", "role_name", None), ("f_class", "class", "class"), ("f_hex", "hex", "hex"), ("f_ptr", "ptr", "ptr")]
    ROLES = {"network": "network-address", "broadcast": "broadcast", "p2p": "p2p31", "single": "prefix", "host": "host"}

    def __init__(self, window):
        super().__init__(window)
        body = QWidget()
        cols = QHBoxLayout(body)
        cols.setContentsMargins(30, 22, 30, 22)
        cols.setSpacing(48)
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(theme.px(9))
        self.cells = {}
        for r, (name, key, concept) in enumerate(self.FACTS):
            head = LinkLabel(window.concept, concept, tr(name))
            head.setObjectName("muted")
            value = label(kind="mono" if key not in ("scope", "role_name") else "", select=True)
            grid.addWidget(head, r, 0)
            grid.addWidget(value, r, 1)
            self.cells[key] = (head, value)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(self.FACTS), 1)
        cols.addLayout(grid, 5)
        side = QVBoxLayout()
        side.setSpacing(10)
        side.addWidget(label(tr("where"), "h2"))
        self.ruler = Ruler()
        side.addWidget(self.ruler)
        side.addSpacing(8)
        side.addWidget(label(tr("how"), "h2"))
        self.how = Text(window.concept)
        side.addWidget(self.how)
        side.addStretch()
        cols.addLayout(side, 6)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))

    def net_changed(self, v):
        for key, (head, cell) in self.cells.items():
            if key == "scope":
                extra = f"  ({v['scope_block']})" if v["scope_block"] else ""
                cell.setText(v["scope_name"] + extra)
                head.concept = v["scope"] if v["scope"] in self.w.concepts else "public"
            else:
                cell.setText(number(v[key]) if isinstance(v[key], int) else v[key])
        self.cells["role_name"][0].concept = self.ROLES[v["role"]]
        self.ruler.show_info(v)
        self.how.say("\n".join(self.reasons(v)))

    @staticmethod
    def reasons(v):
        p = v["prefix"]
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
        self.lessons = self.ask("lessons")
        self.at = (0, 0)
        cols = QHBoxLayout(self)
        cols.setContentsMargins(0, 0, 0, 0)
        cols.setSpacing(0)
        self.list = QListWidget()
        self.list.setFixedWidth(theme.px(292))
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentRowChanged.connect(lambda i: i >= 0 and i != self.at[0] and self.go(i, 0))
        cols.addWidget(self.list)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 22, 34, 22)
        box.setSpacing(12)
        top = QHBoxLayout()
        self.count = label(kind="muted")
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
        g.setContentsMargins(16, 12, 16, 12)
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
        nav.addStretch()
        for w in (self.title, self.simple, self.deep, self.goal):
            w.setMaximumWidth(theme.px(720))
            box.addWidget(w)
        box.addSpacing(4)
        box.addLayout(nav)
        box.addStretch()
        cols.addWidget(scroller(body), 1)
        self.fill_list()
        lesson, step = window.store.value("lesson", "0/0").split("/")
        self.at = (min(int(lesson), len(self.lessons) - 1), 0)
        self.at = (self.at[0], min(int(step), len(self.lessons[self.at[0]]["steps"]) - 1))

    def seen(self):
        return set(filter(None, self.w.store.value("seen", "").split(",")))

    def fill_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        seen = self.seen()
        for i, lesson in enumerate(self.lessons):
            n, total = sum(f"{lesson['id']}.{s}" in seen for s in range(len(lesson["steps"]))), len(lesson["steps"])
            mark = "✓" if n == total else f"{n}/{total}" if n else ""
            item = QListWidgetItem(f"{i + 1}. {lesson['title']}" + (f"   {mark}" if mark else ""))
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
        self.w.store.setValue("lesson", f"{lesson}/{step}")
        self.fill_list()
        self.count.setText(tr("step_of", i=step + 1, n=len(steps)))
        self.title.setText(s["title"])
        self.simple.say(s["simple"])
        self.deep.say(s["deep"])
        self.deep.setVisible(self.w.deep)
        self.goal.setVisible("goal" in s)
        self.goal_text.setText(s.get("goal_text", ""))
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
        self.reached = bool(goal) and (self.reached or all(info[k] == v for k, v in goal.items()))
        self.goal_head.setText(tr("done") if self.reached else tr("try"))
        self.goal.setProperty("done", self.reached)
        self.goal.style().polish(self.goal)


class Divide(Page):
    LIMIT = 64

    def __init__(self, window):
        super().__init__(window)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(30, 20, 30, 20)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(label(tr("block"), "h2"))
        self.block = QLineEdit("192.168.10.0/24")
        self.block.setObjectName("mono")
        self.block.setAccessibleName(tr("block"))
        self.block.setFixedWidth(theme.px(210))
        self.block.returnPressed.connect(self.start)
        top.addWidget(self.block)
        top.addWidget(button(tr("start"), self.start))
        self.note = label(tr("divide_hint"), "muted", wrap=True)
        top.addSpacing(10)
        top.addWidget(self.note, 1)
        box.addLayout(top)
        self.blocks = Blocks()
        self.blocks.cut.connect(self.cut)
        self.blocks.join.connect(self.join)
        box.addWidget(self.blocks)
        cols = QHBoxLayout()
        cols.setSpacing(22)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr(k) for k in ("f_network", "f_first", "f_last", "f_broadcast", "hosts", "name")])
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
        side.addWidget(label(tr("needs"), "h2", wrap=True))
        side.addWidget(label(tr("needs_hint"), "muted", wrap=True))
        self.needs = QPlainTextEdit(tr("needs_sample"))
        self.needs.setAccessibleName(tr("needs"))
        self.needs.setTabChangesFocus(True)
        side.addWidget(self.needs, 1)
        side.addWidget(button(tr("fit"), self.fit, "main"))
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
            v = self.ask("inspect", net=self.block.text())
        except EngineError as e:
            self.say(str(e), True)
            return False
        self.parent_ = (v["start"], v["prefix"])
        self.block.setText(v["cidr"])
        self.pieces, self.current = [{"start": v["start"], "prefix": v["prefix"]}], 0
        self.say(tr("divide_hint"))
        self.draw()
        return True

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
            v = self.ask("inspect", net=f"{dotted(piece['start'])}/{piece['prefix']}")
            row = (v["cidr"], v["first"], v["last"], v["broadcast"], number(v["usable"]), piece.get("name") or "")
            for c, text in enumerate(row):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(r, c, item)
        self.table.setCurrentCell(self.current, 0)
        self.table.blockSignals(False)

    def pick(self, i):
        self.current = min(i, len(self.pieces) - 1)
        piece = self.pieces[self.current]
        self.w.show_net(f"{dotted(piece['start'])}/{piece['prefix']}", [], None)
        self.draw()

    def cut(self, i):
        piece = self.pieces[i]
        if piece["prefix"] == 32:
            return self.say(tr("too_small"), True)
        if len(self.pieces) >= self.LIMIT:
            return self.say(tr("too_many"), True)
        p = piece["prefix"] + 1
        self.pieces[i:i + 1] = [{"start": piece["start"], "prefix": p}, {"start": piece["start"] + (1 << (32 - p)), "prefix": p}]
        self.say(tr("divide_hint"))
        self.pick(i)

    def join(self, i):
        piece = self.pieces[i]
        if piece["prefix"] == self.parent_[1]:
            return
        size = 1 << (32 - piece["prefix"])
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
        for n, line in enumerate(self.needs.toPlainText().splitlines(), 1):
            if not line.strip():
                continue
            name, _, hosts = line.strip().replace("=", " ").replace(":", " ").rpartition(" ")
            if not (hosts.isascii() and hosts.isdigit()) or len(hosts) > 10:
                return self.say(tr("need_line", n=n), True)
            needs.append({"name": name.strip() or hosts, "hosts": int(hosts)})
        try:
            v = self.ask("vlsm", net=self.block.text(), needs=needs)
        except EngineError as e:
            return self.say(str(e), True)
        self.parent_ = (v["parent"]["start"], v["parent"]["prefix"])
        self.block.setText(v["parent"]["cidr"])
        self.pieces = [{"start": a["start"], "prefix": a["prefix"], "name": a["name"]} for a in v["allocations"]]
        self.pieces += [{"start": f["start"], "prefix": f["prefix"]} for f in v["free"]]
        self.pieces.sort(key=lambda x: x["start"])
        self.say(tr("divide_hint"))
        self.pick(0)


class Practice(Page):
    board = False
    KINDS = ["mixed", "to_binary", "from_binary", "prefix_to_mask", "mask_to_prefix", "network", "broadcast", "last_host",
             "host_count", "same_network", "prefix_for_hosts", "subnet_count", "scope", "summarize"]

    def __init__(self, window):
        super().__init__(window)
        self.q, self.streak, self.correct, self.total = None, 0, 0, 0
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 26, 34, 26)
        box.setSpacing(14)
        top = QHBoxLayout()
        self.kind = QComboBox()
        for k in self.KINDS:
            self.kind.addItem(tr("mixed") if k == "mixed" else self.ask("quiz", kind=k, seed=1)["title"], k)
        self.kind.setMaxVisibleItems(20)
        self.kind.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.kind.setMinimumWidth(theme.px(230))
        self.kind.currentIndexChanged.connect(lambda _: self.ask_new())
        self.level = int(window.store.value("level", 1))
        top.addWidget(self.kind)
        top.addWidget(segments([tr(f"level_{i}") for i in (1, 2, 3)], self.level - 1, self.set_level))
        top.addStretch()
        self.score = label(kind="muted")
        top.addWidget(self.score)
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
        self.steps = Text(window.concept)
        self.steps.setMaximumWidth(theme.px(760))
        box.addWidget(self.verdict)
        box.addWidget(self.steps)
        box.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroller(body))

    def set_level(self, i):
        self.level = i + 1
        self.w.store.setValue("level", self.level)
        self.ask_new()

    def opened(self):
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
            for c in self.q["choices"]:
                b = button(c["label"], lambda c=c: self.answer(c["id"]), "choice")
                b.setMaximumWidth(theme.px(360))
                self.choice_buttons.append((c["id"], b))
                self.area.addWidget(b)
        else:
            self.input = QLineEdit()
            self.input.setObjectName("answer")
            self.input.setPlaceholderText(tr("your_answer"))
            self.input.setAccessibleName(tr("your_answer"))
            self.input.setFixedWidth(theme.px(360))
            self.input.returnPressed.connect(self.enter)
            row.addWidget(self.input)
        self.main = button(tr("check"), self.enter, "main")
        self.main.setVisible(self.input is not None)
        self.hint_button = button(tr("hint"), self.show_hint)
        row.addWidget(self.main)
        row.addWidget(self.hint_button)
        row.addStretch()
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
            self.answer(self.input.text())

    def answer(self, text):
        if self.answered:
            return
        r = self.ask("check", answer=text, **self.query)
        self.answered = True
        self.total += 1
        self.correct += r["correct"]
        self.streak = self.streak + 1 if r["correct"] else 0
        self.score.setText(tr("score", r=self.correct, n=self.total, s=self.streak))
        self.verdict.setText(tr("right") if r["correct"] else tr("wrong", a=r["answer_label"]))
        self.verdict.setObjectName("good" if r["correct"] else "miss")
        self.verdict.style().polish(self.verdict)
        self.verdict.show()
        self.steps.say("\n".join(r["steps"]))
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
                            ["mask"] if "mask" in kind else [], [24, 32] if "binary" in kind else None)
            self.w.show_board(True)


class Concepts(Page):
    board = False

    def __init__(self, window):
        super().__init__(window)
        cols = QHBoxLayout(self)
        cols.setContentsMargins(0, 0, 0, 0)
        cols.setSpacing(0)
        left = QVBoxLayout()
        left.setContentsMargins(16, 16, 12, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("search"))
        self.search.setAccessibleName(tr("search"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(lambda item, _: item and self.show_(item.data(Qt.UserRole)))
        self.empty = label(kind="muted", wrap=True)
        left.addWidget(self.search)
        left.addWidget(self.empty)
        left.addWidget(self.list, 1)
        holder = QWidget()
        holder.setLayout(left)
        holder.setFixedWidth(theme.px(300))
        cols.addWidget(holder)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(34, 28, 34, 28)
        box.setSpacing(14)
        self.title = label(kind="h1", wrap=True)
        self.simple = Text(self.jump, "lead")
        self.deep = Text(self.jump)
        self.rfc = label()
        self.rfc.setOpenExternalLinks(True)
        for w in (self.title, self.simple, self.deep, self.rfc):
            w.setMaximumWidth(theme.px(720))
            box.addWidget(w)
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
