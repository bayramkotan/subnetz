"""Two colours carry the meaning in every theme: one for the network, one for the hosts. Network bits are drawn solid
and host bits striped, like the two wires of a pair in a network cable, so the difference never rests on colour alone.

Every theme has two surfaces. The frame (side bar and board) is quiet and shades from `frame` at the top to `frame2`
at the bottom; the page lies on it like a sheet of paper. The values are made by tools/palette.py."""
import pathlib
import tempfile
from importlib import resources

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap

from subnetz import strings


def _theme(frame, page):
    names = ("frame", "frame2", "jack", "slot", "f_ink", "f_muted", "f_net", "f_host", "f_green", "f_bad")
    names2 = ("bench", "plate", "sheet", "ink", "muted", "rule", "net", "host", "green", "brown", "bad", "on")
    return dict(zip(names + names2, (frame + " " + page).split()))


THEMES = {
    "sunset": _theme("#342049 #671F36 #493261 #1E0E2D #F9F4EC #C2B9CE #FFA65E #F0ABD9 #ACE48C #FFABA3",
                     "#FEFAF9 #FDEDEA #FFFFFF #3B1C17 #735D59 #ECD7D3 #BE4204 #903D8B #2D6A39 #82564F #B32322 #FFFFFF"),
    "kilim": _theme("#EDD8C5 #F7CDBD #F8EEE6 #DCC6B2 #38240F #674F36 #B51817 #31478E #275F2C #A31C1C",
                    "#FEFAF7 #F8EFE8 #FFFFFF #312317 #706052 #E6DAD1 #C52C26 #344C99 #2D6A39 #7D5B40 #B32322 #FFFFFF"),
    "amber": _theme("#FEDFA2 #FED6AE #FFF6E5 #EECC89 #33270C #665638 #A24102 #0B6677 #2C6330 #A92321",
                    "#FEFBF5 #F7F1E4 #FFFFFF #2D2515 #6B6250 #E4DCCB #B84B03 #056374 #2D6A39 #73613A #B32322 #FFFFFF"),
    "pomegranate": _theme("#4B1322 #3C1028 #642434 #2D0410 #F9F4EC #D0B6BA #FF828F #F4D078 #ACE48C #FFABA3",
                          "#FEFAFA #FBEDEE #FFFFFF #391D1F #735D5E #EAD7D8 #960336 #8A6601 #2D6A39 #825558 #B32322 #FFFFFF"),
    "walnut": _theme("#2E1D15 #26160E #422F25 #170B06 #F9F4EC #CFB8AD #F3AE5F #9ED1BE #ACE48C #FFABA3",
                     "#352820 #42332A #4B3A31 #F3EEE6 #C2B4AC #624E42 #F3AE5F #A1D4C1 #A0DE93 #D9B5A1 #FDA19A #261A12"),
    "ember": _theme("#171110 #2C120E #292221 #050302 #F9F4EC #D0B7B2 #FF6F41 #F8CF68 #ACE48C #FFABA3",
                    "#1B1614 #27201E #2E2725 #F3EEE6 #C4B3AF #433937 #FF7C4D #F6CF6D #A0DE93 #DCB3A8 #FDA19A #0E0907"),
    "cat6": _theme("#142D47 #142340 #24405F #06182C #F9F4EC #B0BFD1 #FD9C54 #8AC9F6 #ACE48C #FFABA3",
                   "#F9FBFE #EDF2F7 #FFFFFF #1B2835 #576574 #D7DDE4 #B74C05 #1E65AA #2D6A39 #496684 #B32322 #FFFFFF"),
    "rack": _theme("#131B20 #0C1419 #242D33 #04080C #F9F4EC #ADC1CF #F9A45A #82C7F0 #ACE48C #FFABA3",
                   "#1C2328 #252E34 #2D353C #F3EEE6 #ACB9C3 #3E4951 #F9A45A #8ACAF0 #A0DE93 #A1C3DB #FDA19A #0E1519"),
    "fiber": _theme("#C0E9E8 #BDE5D9 #E6F8F7 #ABD8D7 #043030 #325F5F #BA2205 #045E66 #2C6330 #A72120",
                    "#F8FCFC #EBF3F2 #FFFFFF #132B2A #506967 #D4DFDE #CA341B #06646C #2D6A39 #366E6B #B32322 #FFFFFF"),
    "blueprint": _theme("#122F67 #0F265F #224383 #061B45 #F9F4EC #B3BED2 #F4D576 #A8D9F6 #ACE48C #FFABA3",
                        "#1F3D76 #25488C #2B5099 #FFFFFF #C1C8D5 #3765BC #F6D97E #B2DFFA #A0DE93 #B6C9E9 #FEB7B0 #102C64"),
    "copper": _theme("#14302B #092828 #24443E #051A16 #F9F4EC #AAC4BE #F59B6B #9CE2CE #ACE48C #FFABA3",
                     "#F8FCFA #EBF4EF #FFFFFF #182B23 #54695F #D4E0DA #AF5222 #13564F #2D6A39 #406E5B #B32322 #FFFFFF"),
    "contrast": _theme("#000000 #000000 #1C1C1C #000000 #FFFFFF #E0E0E0 #FFC400 #7CD0FF #7DFF9E #FFB0B0",
                       "#FFFFFF #F2F2F2 #FFFFFF #000000 #222222 #000000 #8A3B00 #0033CC #00571F #5C2E00 #B00000 #FFFFFF"),
}
DEFAULT = "sunset"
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


def swatch(name):
    """The theme in small: its frame with the two wires on it, next to its page."""
    c, icon = THEMES[name], QIcon()
    image = QPixmap(80, 48)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    card = QPainterPath()
    card.addRoundedRect(QRectF(1, 1, 78, 46), 9, 9)
    p.setClipPath(card)
    p.fillRect(0, 0, 54, 48, QColor(c["frame"]))
    p.fillRect(54, 0, 26, 48, QColor(c["bench"]))
    for x, key in ((13, "f_net"), (31, "f_host")):
        p.fillRect(QRectF(x, 11, 10, 26), QColor(c[key]))
    p.setClipping(False)
    p.setPen(QPen(color("muted"), 1.5))
    p.drawPath(card)
    p.end()
    for mode in (QIcon.Normal, QIcon.Active, QIcon.Selected):
        icon.addPixmap(image, mode)
    return icon


def load_fonts():
    for f in resources.files("subnetz").joinpath("fonts").iterdir():
        if f.name.endswith(".ttf"):
            QFontDatabase.addApplicationFontFromData(f.read_bytes())


def use(name, size, moving=True):
    global scale, motion
    current.clear()
    current.update(THEMES.get(name, THEMES[DEFAULT]))
    derive()
    scale, motion = size, moving


def mix(a, b, part):
    """`part` of colour a in colour b."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * part + int(b[i:i + 2], 16) * (1 - part)):02X}" for i in (1, 3, 5))


def derive():
    c = current
    c["rest_net"], c["rest_host"] = mix(c["f_net"], c["slot"], .42), mix(c["f_host"], c["slot"], .42)      # contacts of 0 bits
    c["pick"] = mix(c["net"], c["bench"], .15)                                                             # the chosen row
    c["tint"], c["tint2"] = mix(c["host"], c["bench"], .16), mix(c["host"], c["bench"], .5)                # the ruler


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


use(DEFAULT, 1.0)


def sheet():
    c = current
    ui, mono = (", ".join(f'"{x}"' for x in families(m)) for m in (False, True))
    start, end = ("right", "left") if strings.rtl() else ("left", "right")
    return f"""
* {{ font-family: {ui}; font-size: {px(15)}px; color: {c['ink']}; }}
QMainWindow {{ background: {c['frame']}; }}
QWidget#frame {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {c['frame']}, stop:.25 {c['frame']}, stop:1 {c['frame2']}); }}
QWidget#frame QWidget#frame {{ background: transparent; }}
QDialog, QMessageBox {{ background: {c['bench']}; }}
QWidget#sheet {{ background: {c['bench']}; border-top-{start}-radius: {px(20)}px; }}
QScrollArea, QScrollArea > QWidget > QWidget, QWidget#page {{ background: transparent; border: 0; }}
QToolTip {{ background: {c['ink']}; color: {c['bench']}; border: 0; padding: 5px 7px; }}
QMenuBar {{ background: {c['frame']}; color: {c['f_muted']}; padding: 3px 8px; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; color: {c['f_muted']}; }}
QMenuBar::item:selected {{ background: {c['jack']}; color: {c['f_ink']}; border-radius: 4px; }}
QMenu {{ background: {c['sheet']}; border: 1px solid {c['rule']}; padding: 5px 0; }}
QMenu::item {{ padding: 7px 30px 7px 28px; }}
QMenu::item:selected {{ background: {c['pick']}; }}
QMenu::separator {{ height: 1px; background: {c['rule']}; margin: 5px 0; }}
QStatusBar {{ background: {c['frame2']}; color: {c['f_ink']}; }}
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
    background: {c['slot']}; border: 1px solid {c['jack']}; padding: {px(7)}px {px(12)}px;
    selection-background-color: {c['f_host']}; selection-color: {c['frame']}; }}
QLineEdit#address:focus {{ border: 2px solid {c['f_host']}; padding: {px(7) - 1}px {px(12) - 1}px; }}
QPlainTextEdit {{ font-family: {mono}; }}
QComboBox::drop-down {{ border: 0; width: {px(28)}px; }}
QComboBox::down-arrow {{ image: url("{arrow()}"); width: {px(13)}px; height: {px(13)}px; }}
QComboBox QAbstractItemView {{ background: {c['sheet']}; border: 1px solid {c['ink']};
    selection-background-color: {c['pick']}; selection-color: {c['ink']}; }}
QComboBox QAbstractItemView::item:selected {{ background: {c['pick']}; color: {c['ink']}; }}
QPushButton {{ background: transparent; border: 1px solid {c['muted']}; border-radius: {px(6)}px;
    padding: {px(8)}px {px(17)}px; }}
QPushButton:hover {{ background: {c['plate']}; border-color: {c['ink']}; }}
QPushButton:focus {{ border: 2px solid {c['host']}; padding: {px(8) - 1}px {px(17) - 1}px; }}
QPushButton:disabled {{ color: {c['muted']}; border-color: {c['rule']}; }}
QPushButton#main {{ background: {c['net']}; color: {c['on']}; border-color: {c['net']}; font-weight: 700; }}
QPushButton#main:hover {{ background: {c['ink']}; color: {c['bench']}; border-color: {c['ink']}; }}
QPushButton#choice {{ text-align: {start}; background: {c['plate']}; border-color: {c['rule']}; font-size: {px(17)}px;
    padding: {px(12)}px {px(17)}px; }}
QPushButton#choice:hover {{ border-color: {c['ink']}; }}
QPushButton#seg {{ padding: {px(6)}px {px(14)}px; border-radius: 0; }}
QPushButton#seg:checked {{ background: {c['pick']}; border-color: {c['net']}; font-weight: 700; }}
QCheckBox {{ spacing: 9px; }}
QListWidget {{ background: transparent; border: 0; outline: 0; }}
QListWidget::item {{ padding: {px(7)}px {px(12)}px; border-radius: {px(6)}px; margin: 1px 0; }}
QListWidget::item:hover {{ background: {c['plate']}; }}
QListWidget::item:selected {{ background: {c['pick']}; color: {c['ink']}; }}
QFrame#aside {{ border-{end}: 1px solid {c['rule']}; }}
QFrame#tint {{ background: {c['plate']}; border-radius: {px(8)}px; }}
QTableWidget {{ background: transparent; border: 0; gridline-color: transparent; font-family: {mono}; font-size: {px(14)}px;
    selection-background-color: {c['pick']}; selection-color: {c['ink']}; outline: 0; }}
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
