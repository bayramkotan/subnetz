"""Colours come from the wire pairs in a network cable: orange, blue, green and brown.
Network bits are the solid conductor, host bits the striped one."""
from importlib import resources

from PySide6.QtGui import QColor, QFont, QFontDatabase

# bench: window, plate: board and side bar, sheet: inputs and popovers
THEMES = {
    "cat6": dict(bench="#E9EDF0", plate="#D9E0E5", sheet="#FFFFFF", ink="#14232F", muted="#50626F", rule="#BAC5CD",
                 net="#D9560B", host="#1C62B7", green="#136B40", brown="#7B4B2A", bad="#B3261E", on="#FFFFFF", white="#FFFFFF"),
    "rack": dict(bench="#1D2A36", plate="#172230", sheet="#263645", ink="#E7EEF3", muted="#9FB1BF", rule="#3A4D5E",
                 net="#FF9149", host="#6CB0F5", green="#5CCB8F", brown="#D3A27C", bad="#FF8A80", on="#14202B", white="#E7EEF3"),
    "fiber": dict(bench="#DDF1F0", plate="#C3E5E4", sheet="#F8FFFE", ink="#07302F", muted="#3D6766", rule="#97CBC9",
                  net="#0B6E73", host="#963A80", green="#14643F", brown="#6B5200", bad="#AE2A1F", on="#FFFFFF", white="#FFFFFF"),
    "blueprint": dict(bench="#173F75", plate="#123463", sheet="#1F4C88", ink="#F1F6FC", muted="#B7CBE4", rule="#4A74AA",
                      net="#FFD166", host="#A9D6FF", green="#8FE3B4", brown="#F3BC95", bad="#FFB0A6", on="#10294C", white="#F1F6FC"),
    "copper": dict(bench="#33231D", plate="#291B16", sheet="#432F27", ink="#F8EBE2", muted="#CDB1A2", rule="#634A3E",
                   net="#F0935A", host="#7FD0C4", green="#A5D08A", brown="#E0B45C", bad="#FF9C8F", on="#291B16", white="#F8EBE2"),
    "contrast": dict(bench="#FFFFFF", plate="#FFFFFF", sheet="#FFFFFF", ink="#000000", muted="#222222", rule="#000000",
                     net="#000000", host="#0033CC", green="#00571F", brown="#5C2E00", bad="#B00000", on="#FFFFFF", white="#FFFFFF"),
}
UI, MONO = "Atkinson Hyperlegible Next", "Atkinson Hyperlegible Mono"

current = dict(THEMES["cat6"])
scale = 1.0


def load_fonts():
    for f in resources.files("subnetz").joinpath("fonts").iterdir():
        if f.name.endswith(".ttf"):
            QFontDatabase.addApplicationFontFromData(f.read_bytes())


def use(name, size):
    global scale
    current.clear()
    current.update(THEMES.get(name, THEMES["cat6"]))
    scale = size


def color(name):
    return QColor(current[name])


def px(n):
    return max(1, round(n * scale))


def font(size, bold=False, mono=False):
    f = QFont(MONO if mono else UI)
    f.setPixelSize(px(size))
    f.setBold(bold)
    return f


def sheet():
    c = current
    return f"""
* {{ font-family: "{UI}"; font-size: {px(15)}px; color: {c['ink']}; }}
QMainWindow, QDialog, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {c['bench']}; }}
QScrollArea {{ border: 0; }}
QToolTip {{ background: {c['ink']}; color: {c['bench']}; border: 0; padding: 5px 7px; }}
QMenuBar {{ background: {c['plate']}; border-bottom: 1px solid {c['rule']}; padding: 2px 6px; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: {c['ink']}; color: {c['bench']}; }}
QMenu {{ background: {c['sheet']}; border: 1px solid {c['ink']}; padding: 4px 0; }}
QMenu::item {{ padding: 6px 28px 6px 26px; }}
QMenu::separator {{ height: 1px; background: {c['rule']}; margin: 4px 0; }}
QStatusBar {{ background: {c['plate']}; border-top: 1px solid {c['rule']}; color: {c['muted']}; }}
QFrame#nav {{ background: {c['plate']}; border-right: 1px solid {c['rule']}; }}
QPushButton#nav {{ text-align: left; border: 0; border-left: {px(6)}px solid transparent; padding: {px(11)}px {px(16)}px;
    font-size: {px(17)}px; background: transparent; }}
QPushButton#nav:hover {{ background: {c['bench']}; }}
QPushButton#nav:checked {{ background: {c['bench']}; border-left-color: {c['net']}; font-weight: 700; }}
QPushButton#nav:focus {{ text-decoration: underline; }}
QLabel#h1 {{ font-size: {px(27)}px; font-weight: 700; }}
QLabel#h2 {{ font-size: {px(17)}px; font-weight: 700; }}
QLabel#lead {{ font-size: {px(19)}px; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#bad {{ color: {c['bad']}; }}
QLabel#mono {{ font-family: "{MONO}"; }}
QLabel#good {{ color: {c['green']}; font-weight: 700; font-size: {px(19)}px; }}
QLabel#miss {{ color: {c['bad']}; font-weight: 700; font-size: {px(19)}px; }}
QLineEdit, QPlainTextEdit, QComboBox {{ background: {c['sheet']}; border: 1px solid {c['muted']}; border-radius: 3px;
    padding: {px(7)}px {px(9)}px; selection-background-color: {c['host']}; selection-color: {c['on']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 2px solid {c['host']}; padding: {px(7) - 1}px {px(9) - 1}px; }}
QLineEdit#address, QLineEdit#answer {{ font-family: "{MONO}"; font-size: {px(21)}px; font-weight: 700; }}
QPlainTextEdit {{ font-family: "{MONO}"; }}
QComboBox QAbstractItemView {{ background: {c['sheet']}; border: 1px solid {c['ink']};
    selection-background-color: {c['ink']}; selection-color: {c['bench']}; }}
QPushButton {{ background: transparent; border: 1px solid {c['muted']}; border-radius: 3px;
    padding: {px(8)}px {px(16)}px; }}
QPushButton:hover {{ background: {c['plate']}; border-color: {c['ink']}; }}
QPushButton:focus {{ border: 2px solid {c['host']}; padding: {px(8) - 1}px {px(16) - 1}px; }}
QPushButton:disabled {{ color: {c['muted']}; border-color: {c['rule']}; }}
QPushButton#main {{ background: {c['ink']}; color: {c['bench']}; border-color: {c['ink']}; font-weight: 700; }}
QPushButton#main:hover {{ background: {c['host']}; color: {c['on']}; border-color: {c['host']}; }}
QPushButton#choice {{ text-align: left; background: {c['sheet']}; }}
QPushButton#choice:hover {{ border-color: {c['ink']}; background: {c['plate']}; }}
QPushButton#seg {{ padding: {px(6)}px {px(14)}px; border-radius: 0; }}
QPushButton#seg:checked {{ background: {c['ink']}; color: {c['bench']}; border-color: {c['ink']}; }}
QListWidget {{ background: transparent; border: 0; outline: 0; }}
QListWidget::item {{ padding: {px(8)}px {px(10)}px; border-bottom: 1px solid {c['rule']}; }}
QListWidget::item:hover {{ background: {c['plate']}; }}
QListWidget::item:selected {{ background: {c['ink']}; color: {c['bench']}; }}
QTableWidget {{ background: {c['bench']}; border: 0; border-top: 1px solid {c['ink']}; gridline-color: transparent;
    font-family: "{MONO}"; font-size: {px(14)}px; selection-background-color: {c['ink']}; selection-color: {c['bench']}; outline: 0; }}
QTableWidget::item {{ border-bottom: 1px solid {c['rule']}; padding: 0 {px(4)}px; }}
QHeaderView::section {{ background: {c['bench']}; color: {c['muted']}; border: 0; padding: {px(6)}px {px(6)}px; text-align: left; }}
QFrame#goal {{ border-left: {px(6)}px solid {c['net']}; background: {c['plate']}; }}
QFrame#goal[done="true"] {{ border-left-color: {c['green']}; }}
QFrame#popover {{ background: {c['sheet']}; border: 1px solid {c['ink']}; border-radius: 3px; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['rule']}; min-height: 40px; border-radius: 3px; margin: 2px 3px; }}
QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle:horizontal {{ background: {c['rule']}; min-width: 40px; border-radius: 3px; margin: 3px 2px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; width: 0; height: 0; }}
"""
