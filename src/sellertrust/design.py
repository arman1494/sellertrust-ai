"""Qt design tokens and original line icons."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

ICONS = [
    "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "M10 3 Q10 12 2 12 Q10 12 10 21 Q10 12 18 12 Q10 12 10 3 M19 2v6 M16 5h6",
    "M4 7h16v14H4z M8 9V6a4 4 0 0 1 8 0v3",
    "M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M7 5l9 5",
    "M3 4h6q3 0 3 3q0-3 3-3h6v15h-6q-3 0-3 2q0-2-3-2H3z M12 7v14",
    "M3 4h18v6H3z M3 14h18v6H3z M7 7h1 M7 17h1",
    "M12 2l9 4v6q0 6-9 10Q3 18 3 12V6z M8 12l3 3 5-6",
    "M2 12h5l3-9 4 18 3-9h5",
    "M4 6q8-6 16 0v12q-8 6-16 0z M4 6q8 6 16 0 M4 12q8 6 16 0",
    "M3 6h5 M12 6h9 M3 18h10 M17 18h4 M8 4h4v4H8z M13 16h4v4h-4z M3 12h18",
]


def icon(i, color="#afc7dc", size=20):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[i]}" stroke="{color}" stroke-width="1.7" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def theme(dark=False):
    bg, panel, ink, muted, edge, soft, accent = (
        ("#101c2a", "#192a3c", "#edf6ff", "#abbed2", "#31465c", "#23384d", "#61daca")
        if dark
        else ("#f3f6fa", "#ffffff", "#142d44", "#576d83", "#dfe7ef", "#edf3f8", "#00786e")
    )
    return f"""
    QWidget {{font-family:'Segoe UI','Inter','Arial';font-size:14px;color:{ink};}}
    QMainWindow,QStackedWidget,QScrollArea {{background:{bg};border:none;}}
    QWidget#rail {{background:#10263b;}}
    QLabel#brand {{font-size:20px;font-weight:700;color:white;}}
    QLabel#section {{color:#8aa8bf;font-size:11px;font-weight:700;letter-spacing:1.6px;}}
    QLabel#title {{font-size:29px;font-weight:700;}}
    QLabel#sub {{color:{muted};font-size:14px;}}
    QLabel#headline {{font-size:17px;font-weight:650;}}
    QLabel#number {{font-size:29px;font-weight:700;}}
    QLabel#tag {{font-size:12px;font-weight:650;background:{soft};color:{accent};padding:6px 11px;border-radius:8px;}}
    QFrame#card {{border:1px solid {edge};background:{panel};border-radius:14px;}}
    QPushButton {{padding:9px 14px;border:1px solid {edge};border-radius:8px;background:{panel};font-weight:550;}}
    QPushButton:hover {{background:{soft};border-color:#5bbbad;}}
    QPushButton:disabled {{color:{muted};background:{soft};}}
    QPushButton#nav {{text-align:left;color:#c3d4e4;background:transparent;border:none;padding:11px 12px;}}
    QPushButton#nav:hover {{background:#1b3c55;}}
    QPushButton#nav:checked {{background:#205361;color:#92f2db;}}
    QPushButton#primary {{background:#007c72;color:white;border:1px solid #007c72;}}
    QPushButton#primary:hover {{background:#00645e;}}
    QPushButton#primary:disabled {{background:#537d81;}}
    QLineEdit,QComboBox,QSpinBox,QTextBrowser,QPlainTextEdit,QListWidget,QTableWidget {{border:1px solid {edge};border-radius:9px;background:{panel};color:{ink};padding:7px;selection-background-color:#157d79;selection-color:white;}}
    QTableWidget {{padding:0px;gridline-color:{edge};alternate-background-color:{soft};}}
    QTableWidget::item {{padding-left:8px;border-bottom:1px solid {edge};}}
    QHeaderView::section {{background:{soft};color:{muted};border:none;text-align:left;padding:10px;font-weight:600;}}
    QComboBox::drop-down {{border: none; width: 21px;}}
    QAbstractItemView {{background:{panel};color:{ink};}}
    QScrollBar:vertical {{background:transparent;width:10px;}}
    QScrollBar::handle:vertical {{background:#8aa2b9;border-radius:4px;min-height:25px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QStatusBar {{background:{panel};color:{muted};}}
    """


class Trend(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setMinimumHeight(165)

    def paintEvent(self, event):
        if not self.values:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(QFont("Segoe UI", 9))
        w = self.width() - 86
        h = self.height() - 46
        top = max(1, max(self.values))
        for i in range(4):
            y = int(16 + i * h / 3)
            p.setPen(QColor("#8197af"))
            p.drawText(0, y + 4, f"${top * (3 - i) / 3:,.0f}")
            p.setPen(QColor("#448797aa"))
            p.drawLine(65, y, self.width() - 10, y)
        pts = [QPointF(65 + i * w / 7, 16 + h * (1 - v / top)) for i, v in enumerate(self.values)]
        line = QPainterPath(pts[0])
        for a, b in zip(pts[:-1], pts[1:], strict=True):
            mid = (a.x() + b.x()) / 2
            line.cubicTo(mid, a.y(), mid, b.y(), b.x(), b.y())
        fill = QPainterPath(line)
        fill.lineTo(65 + w, h + 16)
        fill.lineTo(65, h + 16)
        grad = QLinearGradient(0, 0, 0, h + 16)
        grad.setColorAt(0, QColor("#6033bfa8"))
        grad.setColorAt(1, QColor("#0433bfa8"))
        p.fillPath(fill, grad)
        p.setPen(QPen(QColor("#12ac98"), 3))
        p.drawPath(line)
        for i, point in enumerate(pts):
            p.setPen(QColor("#8197af"))
            p.drawText(
                int(point.x() - 15),
                self.height() - 5,
                ["May 6", "13", "20", "27", "Jun 3", "10", "17", "24"][i],
            )
            p.setPen(QPen(QColor("#12ac98"), 2))
            p.setBrush(QColor("white"))
            p.drawEllipse(point, 3.8, 3.8)
        p.end()
