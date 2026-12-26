"""Colours come from the wire pairs in a network cable: orange, blue, green and brown.
Network bits are the solid conductor, host bits the striped one.

Every theme has two surfaces. The frame (side bar and board) is the patch panel, always dark so that the
contacts stand out. The page lies on it like a sheet of paper."""
import pathlib
import tempfile
from importlib import resources

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPen

from subnetz import strings


def _theme(frame, page):
    names = ("frame", "jack", "slot", "f_ink", "f_muted", "f_net", "f_host", "f_green", "f_bad")
    names2 = ("bench", "plate", "sheet", "ink", "muted", "rule", "net", "host", "green", "brown", "bad", "on")
    return dict(zip(names + names2, (frame + " " + page).split()))


THEMES = {
    "kilim": _theme("#6E1F14 #8C2E1F #4A120B #FFF5E6 #F2C9B4 #FFC247 #9FDCCB #C4E08A #FFD2C6",
                    "#FFF8EA #FBE9C8 #FFFDF7 #3E140D #754636 #E8CFA6 #A33A0E #0B5F63 #3F5E12 #7B4B1E #B0161F #FFFFFF"),
    "amber": _theme("#583304 #6E4207 #3A2000 #FFF6E0 #EBD2A4 #FFB52E #A9DDE0 #CBE389 #FFCBBB",
                    "#FFF9E8 #FFEBB8 #FFFFFF #3A2203 #6C4F23 #EBD292 #8F4A00 #17596E #3F6212 #6B4423 #A92A12 #FFFFFF"),
    "pomegranate": _theme("#5E0F2B #7E1A3D #3D0519 #FFF1F3 #F0B9C6 #FF9E80 #F6D58A #B9E3A0 #FFC7C0",
                          "#FFF6F4 #FCE3E1 #FFFFFF #3F0A1D #7C4453 #EFC8CA #B0123F #7A4E00 #2F6333 #6E3B2A #C01818 #FFFFFF"),
    "sunset": _theme("#3F1B4A #5B2A63 #2A0F35 #FFF3EE #DDB9D8 #FF9F61 #F9B4D0 #BFE3A0 #FFC2B5",
                     "#FFF5EF #FFE2D3 #FFFFFF #34123F #6C4670 #F0CDBD #B03A00 #8A2A77 #33632E #7A4526 #B5152B #FFFFFF"),
    "walnut": _theme("#2E1D12 #463021 #1B0F07 #FBEFDD #D4B899 #F5A742 #9ED3B8 #C3DC86 #FFB3A0",
                     "#3B281A #4B3524 #574030 #FBEFDD #DCC3A6 #735844 #FFBC66 #A9DCC3 #C9E08F #E6B98A #FFBDAE #2E1D12"),
    "ember": _theme("#1F0E0C #3A1A15 #120605 #FFEFE6 #D9AE9F #FF8450 #FFD27A #C0DB84 #FFB0A8",
                    "#2A1411 #3A1D18 #472620 #FFEFE6 #DFB8AA #67382F #FFA27A #FFD68A #C6DF8E #E8AE8E #FFB8BE #1F0E0C"),
    "cat6": _theme("#0F2C4A #1A3F63 #0A2139 #F4F8FC #A9C1D6 #FF8F43 #85C8FF #74DFA5 #FFB8AC",
                   "#FFFFFF #EFF4F8 #FFFFFF #0F2C4A #4C647A #D2DDE6 #B54806 #1A5FB0 #126639 #7B4B2A #B3261E #FFFFFF"),
    "rack": _theme("#111A23 #1E2B39 #0B1118 #EEF4F8 #9FB3C3 #FF9A57 #79B9F7 #69D79B #FF9B91",
                   "#1A2632 #223140 #2A3B4C #EEF4F8 #A6B9C8 #3A4E61 #FF9A57 #86C0F8 #69D79B #DDB08B #FF9B91 #111A23"),
    "fiber": _theme("#05484C #0C6165 #033639 #F2FFFD #A5DAD7 #FFD452 #93F2E6 #B5F28A #FFC0B0",
                    "#FBFFFE #E4F5F3 #FFFFFF #07302F #3D6361 #BCDEDB #0A666B #8F3579 #14643F #6B5200 #AE2A1F #FFFFFF"),
    "blueprint": _theme("#0E2E5E #1B4481 #092144 #F3F8FE #B4CBE8 #FFD166 #A9D6FF #8FE3B4 #FFB9B0",
                        "#173F7A #1F4D8F #23549A #F3F8FE #BFD2EA #4575B0 #FFD166 #B5DBFF #97E8BB #F6C6A2 #FFBDB4 #0E2E5E"),
    "copper": _theme("#271510 #42281E #180B07 #FBF0E8 #D3B8A9 #F79A60 #86D8CC #B3DC98 #FFA99D",
                     "#36241C #452F25 #4F372C #FBF0E8 #D3B8A9 #6A4F42 #F79A60 #8FDCD0 #B3DC98 #E8BF6C #FFA99D #271510"),
    "contrast": _theme("#000000 #1C1C1C #000000 #FFFFFF #E0E0E0 #FFC400 #7CD0FF #7DFF9E #FFB0B0",
                       "#FFFFFF #F2F2F2 #FFFFFF #000000 #222222 #000000 #8A3B00 #0033CC #00571F #5C2E00 #B00000 #FFFFFF"),
}
DEFAULT = "kilim"
UI, MONO = "Atkinson Hyperlegible Next", "Atkinson Hyperlegible Mono"
# Atkinson has no Cyrillic, no Arabic script and no ə. For Chinese, Japanese and Korean the system's own font is used.
FAMILIES = {
    **dict.fromkeys(("az", "ru", "uk"), ["Noto Sans"]), **dict.fromkeys(("ar", "fa", "ur"), ["Vazirmatn"]),
    "zh": [UI, "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "WenQuanYi Micro Hei"],
    "ja": [UI, "Yu Gothic UI", "Hiragino Sans", "Noto Sans CJK JP", "Noto Sans JP", "Source Han Sans JP"],
    "ko": [UI, "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans CJK KR", "Noto Sans KR", "NanumGothic"]}

current = dict(THEMES[DEFAULT])
scale = 1.0
motion = True


def load_fonts():
    for f in resources.files("subnetz").joinpath("fonts").iterdir():
        if f.name.endswith(".ttf"):
            QFontDatabase.addApplicationFontFromData(f.read_bytes())


def use(name, size, moving=True):
    global scale, motion
    current.clear()
    current.update(THEMES.get(name, THEMES[DEFAULT]))
    scale, motion = size, moving


def color(name):
    return QColor(current[name])


def families(mono=False):
    names = FAMILIES.get(strings.LANG, [UI])
    return [MONO, *names] if mono else names


def px(n):
    return max(1, round(n * scale))


def font(size, bold=False, mono=False):
    f = QFont()
    f.setFamilies(families(mono))
    f.setPixelSize(px(size))
    f.setBold(bold)
    return f


def arrow():
    """Style sheets take the arrow of a drop-down list only as a file."""
    path = pathlib.Path(tempfile.gettempdir()) / f"subnetz-arrow-{current['ink'][1:]}.png"
    if not path.exists():
        image = QImage(24, 24, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(color("ink"), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPointF(5, 9), QPointF(12, 16), QPointF(19, 9)])
        p.end()
        image.save(str(path))
    return path.as_posix()


def sheet():
    c = current
    ui, mono = (", ".join(f'"{x}"' for x in families(m)) for m in (False, True))
    start, end = ("right", "left") if strings.rtl() else ("left", "right")
    return f"""
* {{ font-family: {ui}; font-size: {px(15)}px; color: {c['ink']}; }}
QMainWindow, QWidget#frame {{ background: {c['frame']}; }}
QDialog, QMessageBox {{ background: {c['bench']}; }}
QWidget#sheet {{ background: {c['bench']}; border-top-{start}-radius: {px(20)}px; }}
QScrollArea, QScrollArea > QWidget > QWidget, QWidget#page {{ background: transparent; border: 0; }}
QToolTip {{ background: {c['ink']}; color: {c['bench']}; border: 0; padding: 5px 7px; }}
QMenuBar {{ background: {c['frame']}; color: {c['f_muted']}; padding: 3px 8px; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; color: {c['f_muted']}; }}
QMenuBar::item:selected {{ background: {c['jack']}; color: {c['f_ink']}; border-radius: 4px; }}
QMenu {{ background: {c['sheet']}; border: 1px solid {c['rule']}; padding: 5px 0; }}
QMenu::item {{ padding: 7px 30px 7px 28px; }}
QMenu::item:selected {{ background: {c['ink']}; color: {c['bench']}; }}
QMenu::separator {{ height: 1px; background: {c['rule']}; margin: 5px 0; }}
QStatusBar {{ background: {c['frame']}; color: {c['f_ink']}; }}
QStatusBar QLabel {{ color: {c['f_ink']}; }}
QStatusBar::item {{ border: 0; }}
QLabel#brand {{ color: {c['f_ink']}; font-size: {px(23)}px; font-weight: 700; }}
QLabel#frame {{ color: {c['f_muted']}; font-size: {px(14)}px; }}
QLabel#framebad {{ color: {c['f_bad']}; }}
QPushButton#nav {{ text-align: {start}; border: 0; border-radius: {px(8)}px; padding: {px(10)}px {px(12)}px;
    font-size: {px(16)}px; background: transparent; color: {c['f_muted']}; }}
QPushButton#nav:hover {{ color: {c['f_ink']}; }}
QPushButton#nav:checked {{ background: {c['jack']}; color: {c['f_ink']}; font-weight: 700; }}
QPushButton#nav:focus {{ border: 2px solid {c['f_host']}; padding: {px(10) - 2}px {px(12) - 2}px; }}
QPushButton#family {{ border: 1px solid {c['jack']}; border-radius: 0; color: {c['f_muted']}; background: transparent;
    padding: {px(7)}px 0; font-size: {px(15)}px; }}
QPushButton#family:hover {{ color: {c['f_ink']}; background: {c['jack']}; }}
QPushButton#family:checked {{ background: {c['f_ink']}; border-color: {c['f_ink']}; color: {c['frame']}; font-weight: 700; }}
QPushButton#family:focus {{ border: 2px solid {c['f_host']}; }}
QLabel#h1 {{ font-size: {px(28)}px; font-weight: 700; }}
QLabel#h2 {{ font-size: {px(17)}px; font-weight: 700; }}
QLabel#lead {{ font-size: {px(19)}px; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#bad {{ color: {c['bad']}; }}
QLabel#mono {{ font-family: {mono}; }}
QLabel#good {{ color: {c['green']}; font-weight: 700; font-size: {px(21)}px; }}
QLabel#miss {{ color: {c['bad']}; font-weight: 700; font-size: {px(21)}px; }}
QLabel#count {{ font-family: {mono}; font-size: {px(17)}px; font-weight: 700; color: {c['net']}; }}
QLineEdit, QPlainTextEdit, QComboBox {{ background: {c['sheet']}; border: 1px solid {c['muted']}; border-radius: {px(5)}px;
    padding: {px(7)}px {px(9)}px; selection-background-color: {c['host']}; selection-color: {c['on']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 2px solid {c['host']}; padding: {px(7) - 1}px {px(9) - 1}px; }}
QLineEdit#answer {{ font-family: {mono}; font-size: {px(21)}px; font-weight: 700; }}
QLineEdit#mono {{ font-family: {mono}; }}
QLineEdit#address {{ font-family: {mono}; font-size: {px(22)}px; font-weight: 700; color: {c['f_ink']};
    background: {c['slot']}; border: 1px solid {c['f_muted']}; padding: {px(7)}px {px(12)}px;
    selection-background-color: {c['f_host']}; selection-color: {c['frame']}; }}
QLineEdit#address:focus {{ border: 2px solid {c['f_host']}; padding: {px(7) - 1}px {px(12) - 1}px; }}
QPlainTextEdit {{ font-family: {mono}; }}
QComboBox::drop-down {{ border: 0; width: {px(28)}px; }}
QComboBox::down-arrow {{ image: url("{arrow()}"); width: {px(13)}px; height: {px(13)}px; }}
QComboBox QAbstractItemView {{ background: {c['sheet']}; border: 1px solid {c['ink']};
    selection-background-color: {c['ink']}; selection-color: {c['bench']}; }}
QPushButton {{ background: transparent; border: 1px solid {c['muted']}; border-radius: {px(5)}px;
    padding: {px(8)}px {px(17)}px; }}
QPushButton:hover {{ background: {c['plate']}; border-color: {c['ink']}; }}
QPushButton:focus {{ border: 2px solid {c['host']}; padding: {px(8) - 1}px {px(17) - 1}px; }}
QPushButton:disabled {{ color: {c['muted']}; border-color: {c['rule']}; }}
QPushButton#main {{ background: {c['ink']}; color: {c['bench']}; border-color: {c['ink']}; font-weight: 700; }}
QPushButton#main:hover {{ background: {c['host']}; color: {c['on']}; border-color: {c['host']}; }}
QPushButton#choice {{ text-align: {start}; background: {c['plate']}; border-color: {c['rule']}; font-size: {px(17)}px;
    padding: {px(12)}px {px(17)}px; }}
QPushButton#choice:hover {{ border-color: {c['ink']}; }}
QPushButton#seg {{ padding: {px(6)}px {px(14)}px; border-radius: 0; }}
QPushButton#seg:checked {{ background: {c['ink']}; color: {c['bench']}; border-color: {c['ink']}; }}
QCheckBox {{ spacing: 9px; }}
QListWidget {{ background: transparent; border: 0; outline: 0; }}
QListWidget::item {{ padding: {px(7)}px {px(12)}px; border-radius: {px(6)}px; margin: 1px 0; }}
QListWidget::item:hover {{ background: {c['plate']}; }}
QListWidget::item:selected {{ background: {c['ink']}; color: {c['bench']}; }}
QFrame#aside {{ border-{end}: 1px solid {c['rule']}; }}
QFrame#tint {{ background: {c['plate']}; border-radius: {px(8)}px; }}
QTableWidget {{ background: transparent; border: 0; gridline-color: transparent; font-family: {mono}; font-size: {px(14)}px;
    selection-background-color: {c['ink']}; selection-color: {c['bench']}; outline: 0; }}
QTableWidget::item {{ border-bottom: 1px solid {c['rule']}; padding: 0 {px(4)}px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {c['muted']}; border: 0; border-bottom: 1px solid {c['muted']};
    padding: {px(6)}px {px(6)}px; text-align: {start}; }}
QFrame#goal {{ border-{start}: {px(6)}px solid {c['net']}; border-radius: 0; background: {c['plate']}; }}
QFrame#goal[done="true"] {{ border-{start}-color: {c['green']}; }}
QFrame#popover {{ background: {c['sheet']}; border: 1px solid {c['ink']}; border-radius: {px(8)}px; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['rule']}; min-height: 40px; border-radius: 3px; margin: 2px 3px; }}
QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle:horizontal {{ background: {c['rule']}; min-width: 40px; border-radius: 3px; margin: 3px 2px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; width: 0; height: 0; }}
"""
