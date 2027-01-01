"""Small icons drawn with QPainter: no dependency on fonts or emoji."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF


def _pen(colour: QColor, width: float, round_join: bool = False) -> QPen:
    pen = QPen(colour, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    if round_join:
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _line(s: float) -> float:
    """The weight of a line, the same for every icon of a size."""
    return max(1.4, s / 13)


def star(painter: QPainter, rect: QRectF, colour: QColor, filled: bool = True,
         dashed: bool = False) -> None:
    centre = rect.center()
    outer = min(rect.width(), rect.height()) / 2
    inner = outer * 0.45
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else inner
        angle = -math.pi / 2 + i * math.pi / 5
        points.append(QPointF(centre.x() + radius * math.cos(angle), centre.y() + radius * math.sin(angle)))
    painter.save()
    if dashed:  # One dash an edge, a gap at each point: clear even at 20 px.
        painter.setPen(_pen(colour, max(1.6, outer / 8)))
        for k in range(10):
            p, q = points[k], points[(k + 1) % 10]
            painter.drawLine(p + (q - p) * 0.22, p + (q - p) * 0.78)
    else:
        painter.setPen(QPen(colour, 1.6))
        painter.setBrush(colour if filled else Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF(points))
    painter.restore()


# A rating in one square: (centre x, centre y, size) of each star, as parts
# of the square's side. None: one star in dashes; two side by side; three in
# a triangle.
_STARS = (
    ((0.5, 0.5, 0.9),),
    ((0.5, 0.5, 0.9),),
    ((0.26, 0.5, 0.52), (0.74, 0.5, 0.52)),
    ((0.5, 0.27, 0.52), (0.24, 0.73, 0.52), (0.76, 0.73, 0.52)),
)


def _stars(n: int):
    """A rating as an icon: 1 to 3 stars in the same square; none, one star in dashes."""
    def draw(painter: QPainter, rect: QRectF, colour: QColor) -> None:
        side = min(rect.width(), rect.height())
        x0, y0 = rect.center().x() - side / 2, rect.center().y() - side / 2
        for cx, cy, size in _STARS[n]:
            box = QRectF(x0 + (cx - size / 2) * side, y0 + (cy - size / 2) * side,
                         size * side, size * side)
            star(painter, box, colour, filled=n > 0, dashed=n == 0)
    return draw


stars_0, stars_1, stars_2, stars_3 = (_stars(n) for n in range(4))


def trash(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawLine(QPointF(x + s * 0.12, y + s * 0.22), QPointF(x + s * 0.88, y + s * 0.22))
    painter.drawLine(QPointF(x + s * 0.38, y + s * 0.1), QPointF(x + s * 0.62, y + s * 0.1))
    body = QPainterPath()
    body.moveTo(x + s * 0.22, y + s * 0.3)
    body.lineTo(x + s * 0.28, y + s * 0.92)
    body.lineTo(x + s * 0.72, y + s * 0.92)
    body.lineTo(x + s * 0.78, y + s * 0.3)
    painter.drawPath(body)
    painter.drawLine(QPointF(x + s * 0.43, y + s * 0.42), QPointF(x + s * 0.45, y + s * 0.8))
    painter.drawLine(QPointF(x + s * 0.57, y + s * 0.42), QPointF(x + s * 0.55, y + s * 0.8))
    painter.restore()


def gear(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    centre, s = rect.center(), min(rect.width(), rect.height())
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(centre, s * 0.28, s * 0.28)
    painter.drawEllipse(centre, s * 0.09, s * 0.09)
    for i in range(8):
        way = QPointF(math.cos(i * math.pi / 4), math.sin(i * math.pi / 4))
        painter.drawLine(centre + way * (s * 0.3), centre + way * (s * 0.42))
    painter.restore()


def help(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    x, y, s = _square(painter, rect, colour)
    painter.drawEllipse(QRectF(x + s * 0.08, y + s * 0.08, s * 0.84, s * 0.84))
    mark = QPainterPath(QPointF(x + s * 0.37, y + s * 0.4))
    mark.cubicTo(x + s * 0.37, y + s * 0.2, x + s * 0.65, y + s * 0.22, x + s * 0.63, y + s * 0.41)
    mark.cubicTo(x + s * 0.62, y + s * 0.5, x + s * 0.5, y + s * 0.5, x + s * 0.5, y + s * 0.61)
    painter.drawPath(mark)
    painter.drawPoint(QPointF(x + s * 0.5, y + s * 0.75))
    painter.restore()


def expand(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    a, b = 0.15, 0.42
    for (cx, cy, dx, dy) in ((a, a, 1, 1), (1 - a, a, -1, 1), (a, 1 - a, 1, -1), (1 - a, 1 - a, -1, -1)):
        px, py = x + s * cx, y + s * cy
        painter.drawLine(QPointF(px, py), QPointF(px + dx * s * (b - a), py))
        painter.drawLine(QPointF(px, py), QPointF(px, py + dy * s * (b - a)))
    painter.restore()


def dots(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    s = min(rect.width(), rect.height())
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(colour)
    r = s * 0.09
    for i in (-1, 0, 1):
        painter.drawEllipse(QPointF(rect.center().x() + i * s * 0.3, rect.center().y()), r, r)
    painter.restore()


def check(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, max(2.0, s / 7), round_join=True))
    painter.drawPolyline(QPolygonF([QPointF(x + s * 0.22, y + s * 0.52),
                                    QPointF(x + s * 0.42, y + s * 0.72),
                                    QPointF(x + s * 0.78, y + s * 0.3)]))
    painter.restore()


def restore_arrow(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(QRectF(x + s * 0.2, y + s * 0.2, s * 0.6, s * 0.6), 90 * 16, 270 * 16)
    painter.drawLine(QPointF(x + s * 0.5, y + s * 0.2), QPointF(x + s * 0.36, y + s * 0.08))
    painter.drawLine(QPointF(x + s * 0.5, y + s * 0.2), QPointF(x + s * 0.36, y + s * 0.32))
    painter.restore()


def album(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """Two photos, one over the other."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(x + s * 0.28, y + s * 0.12, s * 0.6, s * 0.5), s * 0.06, s * 0.06)
    painter.setBrush(QColor("white"))
    painter.drawRoundedRect(QRectF(x + s * 0.12, y + s * 0.36, s * 0.6, s * 0.5), s * 0.06, s * 0.06)
    painter.restore()


def person(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A head and shoulders."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QRectF(x + s * 0.34, y + s * 0.1, s * 0.32, s * 0.34))
    shoulders = QPainterPath()
    shoulders.moveTo(x + s * 0.14, y + s * 0.9)
    shoulders.cubicTo(x + s * 0.16, y + s * 0.55, x + s * 0.84, y + s * 0.55, x + s * 0.86, y + s * 0.9)
    painter.drawPath(shoulders)
    painter.restore()


def faces(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A face in the corners of a frame: the faces found, to name."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    expand(painter, rect, colour)
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QRectF(x + s * 0.33, y + s * 0.3, s * 0.34, s * 0.4))
    painter.restore()


def camera(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A camera: its body, its lens, its viewfinder."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(x + s * 0.08, y + s * 0.3, s * 0.84, s * 0.56), s * 0.08, s * 0.08)
    painter.drawLine(QPointF(x + s * 0.34, y + s * 0.3), QPointF(x + s * 0.42, y + s * 0.16))
    painter.drawLine(QPointF(x + s * 0.42, y + s * 0.16), QPointF(x + s * 0.62, y + s * 0.16))
    painter.drawLine(QPointF(x + s * 0.62, y + s * 0.16), QPointF(x + s * 0.68, y + s * 0.3))
    painter.drawEllipse(QRectF(x + s * 0.34, y + s * 0.42, s * 0.32, s * 0.32))
    painter.restore()


def calendar(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A page of a calendar: an event."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(x + s * 0.12, y + s * 0.2, s * 0.76, s * 0.7), s * 0.08, s * 0.08)
    painter.drawLine(QPointF(x + s * 0.12, y + s * 0.4), QPointF(x + s * 0.88, y + s * 0.4))
    painter.drawLine(QPointF(x + s * 0.34, y + s * 0.1), QPointF(x + s * 0.34, y + s * 0.28))
    painter.drawLine(QPointF(x + s * 0.66, y + s * 0.1), QPointF(x + s * 0.66, y + s * 0.28))
    painter.setBrush(colour)
    painter.drawEllipse(QRectF(x + s * 0.56, y + s * 0.58, s * 0.14, s * 0.14))
    painter.restore()


def place(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A map pin."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pin = QPainterPath()
    pin.moveTo(x + s * 0.5, y + s * 0.92)
    pin.cubicTo(x + s * 0.2, y + s * 0.58, x + s * 0.16, y + s * 0.42, x + s * 0.18, y + s * 0.36)
    pin.arcTo(QRectF(x + s * 0.18, y + s * 0.06, s * 0.64, s * 0.6), 180, -180)
    pin.cubicTo(x + s * 0.84, y + s * 0.42, x + s * 0.8, y + s * 0.58, x + s * 0.5, y + s * 0.92)
    painter.drawPath(pin)
    painter.drawEllipse(QRectF(x + s * 0.4, y + s * 0.26, s * 0.2, s * 0.2))
    painter.restore()


def folded_map(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A map folded in three panels."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    xs = [x + s * k for k in (0.08, 0.36, 0.64, 0.92)]
    top, bottom, step = y + s * 0.2, y + s * 0.8, s * 0.08
    outline = QPainterPath()
    outline.moveTo(xs[0], top + step)
    for i, px in enumerate(xs[1:], 1):
        outline.lineTo(px, top + (step if i % 2 == 0 else 0))
    for i, px in reversed(list(enumerate(xs))):
        outline.lineTo(px, bottom + (step if i % 2 == 0 else 0))
    outline.closeSubpath()
    painter.drawPath(outline)
    for i in (1, 2):
        painter.drawLine(QPointF(xs[i], top + (step if i % 2 == 0 else 0)),
                         QPointF(xs[i], bottom + (step if i % 2 == 0 else 0)))
    painter.restore()


def clock(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A clock: its face, two hands."""
    s = min(rect.width(), rect.height())
    c = rect.center()
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(c, s * 0.4, s * 0.4)
    painter.drawLine(c, QPointF(c.x(), c.y() - s * 0.26))
    painter.drawLine(c, QPointF(c.x() + s * 0.18, c.y() + s * 0.06))
    painter.restore()


def rule(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A funnel: the photos found by criteria."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    pen = _pen(colour, _line(s), round_join=True)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPolygon(QPolygonF([
        QPointF(x + s * 0.12, y + s * 0.18), QPointF(x + s * 0.88, y + s * 0.18),
        QPointF(x + s * 0.58, y + s * 0.55), QPointF(x + s * 0.58, y + s * 0.86),
        QPointF(x + s * 0.42, y + s * 0.76), QPointF(x + s * 0.42, y + s * 0.55),
    ]))
    painter.restore()


def _box(painter: QPainter, rect: QRectF, colour: QColor) -> tuple[float, float, float]:
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(x + s * 0.14, y + s * 0.14, s * 0.72, s * 0.72), s * 0.14, s * 0.14)
    return x, y, s


def check_all(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A ticked box."""
    painter.save()
    x, y, s = _box(painter, rect, colour)
    painter.setPen(_pen(colour, max(1.8, s / 9), round_join=True))
    painter.drawPolyline(QPolygonF([QPointF(x + s * 0.32, y + s * 0.5), QPointF(x + s * 0.45, y + s * 0.63),
                                    QPointF(x + s * 0.7, y + s * 0.36)]))
    painter.restore()


def invert(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A box, half filled."""
    painter.save()
    x, y, s = _box(painter, rect, colour)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(colour)
    painter.drawPolygon(QPolygonF([QPointF(x + s * 0.84, y + s * 0.16), QPointF(x + s * 0.84, y + s * 0.84),
                                   QPointF(x + s * 0.16, y + s * 0.84)]))
    painter.restore()


def uncheck_all(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """An empty box."""
    painter.save()
    _box(painter, rect, colour)
    painter.restore()


def album_remove(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """The album, with a minus."""
    album(painter, rect, colour)
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("white"))
    painter.drawEllipse(QRectF(x + s * 0.56, y + s * 0.56, s * 0.42, s * 0.42))
    painter.setPen(_pen(colour, _line(s)))
    painter.drawLine(QPointF(x + s * 0.66, y + s * 0.77), QPointF(x + s * 0.88, y + s * 0.77))
    painter.restore()


def repeat(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A loop of two arrows: do it again (not « Tout remettre »'s arrow)."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    top, bottom = y + s * 0.3, y + s * 0.7
    path = QPainterPath(QPointF(x + s * 0.18, y + s * 0.55))
    path.lineTo(x + s * 0.18, top + s * 0.1)
    path.quadTo(x + s * 0.18, top, x + s * 0.3, top)
    path.lineTo(x + s * 0.8, top)
    painter.drawPath(path)
    painter.drawPolyline(QPolygonF([QPointF(x + s * 0.68, top - s * 0.12), QPointF(x + s * 0.8, top),
                                    QPointF(x + s * 0.68, top + s * 0.12)]))
    path = QPainterPath(QPointF(x + s * 0.82, y + s * 0.45))
    path.lineTo(x + s * 0.82, bottom - s * 0.1)
    path.quadTo(x + s * 0.82, bottom, x + s * 0.7, bottom)
    path.lineTo(x + s * 0.2, bottom)
    painter.drawPath(path)
    painter.drawPolyline(QPolygonF([QPointF(x + s * 0.32, bottom - s * 0.12), QPointF(x + s * 0.2, bottom),
                                    QPointF(x + s * 0.32, bottom + s * 0.12)]))
    painter.restore()


def large(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    expand(painter, rect, colour)


def favorite(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    star(painter, rect, colour)


def dot(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """The round mark of a checked photo, alone: « Photos cochées »."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(colour)
    painter.drawEllipse(rect.adjusted(1, 1, -1, -1))


def _polyline(painter: QPainter, rect: QRectF, colour: QColor, *lines) -> None:
    """Lines through points given in parts of the square."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for line in lines:
        painter.drawPolyline(QPolygonF([QPointF(x + s * a, y + s * b) for a, b in line]))
    painter.restore()


def chevron_down(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    _polyline(painter, rect, colour, ((0.2, 0.36), (0.5, 0.66), (0.8, 0.36)))


def chevron_right(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    _polyline(painter, rect, colour, ((0.36, 0.2), (0.66, 0.5), (0.36, 0.8)))


def chevron_left(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    _polyline(painter, rect, colour, ((0.64, 0.2), (0.34, 0.5), (0.64, 0.8)))


def turn_right(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """Three quarters of a turn, its arrow at the end, clockwise."""
    s = min(rect.width(), rect.height())
    x, y = rect.center().x() - s / 2, rect.center().y() - s / 2
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(QRectF(x + s * 0.17, y + s * 0.2, s * 0.66, s * 0.66), 30 * 16, 300 * 16)
    painter.restore()
    _polyline(painter, rect, colour, ((0.82, 0.14), (0.82, 0.38), (0.58, 0.38)))


def turn_left(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    painter.save()
    painter.translate(2 * rect.center().x(), 0)
    painter.scale(-1, 1)
    turn_right(painter, rect, colour)
    painter.restore()


def mirror(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """Two halves, each side of a line."""
    _polyline(painter, rect, colour, ((0.5, 0.1), (0.5, 0.9)),
              ((0.34, 0.24), (0.34, 0.76), (0.08, 0.76), (0.34, 0.24)),
              ((0.66, 0.24), (0.66, 0.76), (0.92, 0.76), (0.66, 0.24)))


def compare(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A round half filled: before, after."""
    s = min(rect.width(), rect.height())
    c = rect.center()
    around = QRectF(c.x() - s * 0.38, c.y() - s * 0.38, s * 0.76, s * 0.76)
    painter.save()
    painter.setPen(_pen(colour, _line(s)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(around)
    painter.setBrush(colour)
    painter.drawPie(around, 90 * 16, 180 * 16)
    painter.restore()


def seal(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """Wax pressed on paper: an uneven edge, the hollow the stamp left, light from above."""
    s, c = min(rect.width(), rect.height()), rect.center()
    edge = QPolygonF()
    for i in range(72):
        a = 2 * math.pi * i / 72
        r = s * (0.445 + 0.022 * math.sin(5 * a + 0.7) + 0.014 * math.sin(8 * a + 2.1) + 0.008 * math.sin(13 * a))
        edge.append(QPointF(c.x() + r * math.cos(a), c.y() + r * math.sin(a)))
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 70))
    painter.drawPolygon(edge.translated(0, s * 0.035))
    wax = QLinearGradient(rect.topLeft(), rect.bottomRight())
    wax.setColorAt(0, colour.lighter(150))
    wax.setColorAt(0.5, colour)
    wax.setColorAt(1, colour.darker(140))
    painter.setBrush(wax)
    painter.drawPolygon(edge)
    hollow = QLinearGradient(rect.topLeft(), rect.bottomRight())
    hollow.setColorAt(0, colour.darker(150))
    hollow.setColorAt(1, colour.lighter(135))
    painter.setBrush(colour)
    painter.setPen(QPen(QBrush(hollow), s * 0.05))
    painter.drawEllipse(c, s * 0.31, s * 0.31)
    painter.restore()


def stamp(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A postmark: two rings, a date's line, a little askew, on a light ground to be read."""
    s, c = min(rect.width(), rect.height()), rect.center()
    painter.save()
    painter.translate(c)
    painter.rotate(-14)
    painter.setBrush(QColor(255, 255, 255, 225))
    painter.setPen(QPen(colour, s * 0.06))
    painter.drawEllipse(QPointF(0, 0), s * 0.44, s * 0.44)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(colour, s * 0.03))
    painter.drawEllipse(QPointF(0, 0), s * 0.35, s * 0.35)
    painter.restore()
    check(painter, QRectF(c.x() - s * 0.24, c.y() - s * 0.24, s * 0.48, s * 0.48), colour)


def clip(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A paper clip of brass, on a round of paper to be seen on any photo."""
    s, c = min(rect.width(), rect.height()), rect.center()
    painter.save()
    painter.setPen(QPen(QColor(0, 0, 0, 60), 1))
    painter.setBrush(QColor(255, 254, 249, 235))
    painter.drawEllipse(c, s * 0.44, s * 0.44)
    painter.translate(c)
    painter.rotate(28)
    wire = QPainterPath(QPointF(-s * 0.15, s * 0.10))  # Three bends, one inside the other.
    wire.lineTo(-s * 0.15, -s * 0.17)
    wire.arcTo(QRectF(-s * 0.15, -s * 0.32, s * 0.30, s * 0.30), 180, -180)
    wire.lineTo(s * 0.15, s * 0.20)
    wire.arcTo(QRectF(-s * 0.05, s * 0.10, s * 0.20, s * 0.20), 0, -180)
    wire.lineTo(-s * 0.05, -s * 0.10)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(_pen(colour, s * 0.075, round_join=True))
    painter.drawPath(wire)
    painter.restore()


def tick(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """A tick of grease pencil, on white."""
    s, c = min(rect.width(), rect.height()), rect.center()
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 235))
    painter.drawEllipse(c, s * 0.42, s * 0.42)
    path = QPainterPath(QPointF(c.x() - s * 0.24, c.y() - s * 0.02))
    path.quadTo(QPointF(c.x() - s * 0.12, c.y() + s * 0.08), QPointF(c.x() - s * 0.07, c.y() + s * 0.22))
    path.quadTo(QPointF(c.x() + s * 0.05, c.y() - s * 0.12), QPointF(c.x() + s * 0.28, c.y() - s * 0.30))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(_pen(colour, s * 0.11, round_join=True))
    painter.drawPath(path)
    painter.restore()


def make_icon(draw, colour: str, size: int = 20):
    """A QIcon from one of the drawing functions above."""
    from PySide6.QtGui import QIcon, QPixmap

    pixmap = QPixmap(size * 2, size * 2)  # Sharp on high-density screens.
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw(painter, QRectF(1, 1, size - 2, size - 2), QColor(colour))
    painter.end()
    return QIcon(pixmap)


def _square(painter: QPainter, rect: QRectF, colour: QColor) -> tuple[float, float, float]:
    """The pen ready, saved: the square to draw in."""
    s = min(rect.width(), rect.height())
    painter.save()
    painter.setPen(_pen(colour, _line(s), round_join=True))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    return rect.center().x() - s / 2, rect.center().y() - s / 2, s


def eye(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """« Regarder »."""
    x, y, s = _square(painter, rect, colour)
    path = QPainterPath(QPointF(x + s * 0.06, y + s * 0.5))
    path.quadTo(x + s * 0.5, y - s * 0.02, x + s * 0.94, y + s * 0.5)
    path.quadTo(x + s * 0.5, y + s * 1.02, x + s * 0.06, y + s * 0.5)
    painter.drawPath(path)
    painter.drawEllipse(QPointF(x + s * 0.5, y + s * 0.5), s * 0.13, s * 0.13)
    painter.restore()


def share(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """« Partager »: out of the box."""
    x, y, s = _square(painter, rect, colour)
    painter.drawPolyline(QPolygonF([QPointF(x + s * 0.18, y + s * 0.52), QPointF(x + s * 0.18, y + s * 0.92),
                                    QPointF(x + s * 0.82, y + s * 0.92), QPointF(x + s * 0.82, y + s * 0.52)]))
    painter.drawLine(QPointF(x + s * 0.5, y + s * 0.66), QPointF(x + s * 0.5, y + s * 0.1))
    painter.drawPolyline(QPolygonF([QPointF(x + s * 0.3, y + s * 0.3), QPointF(x + s * 0.5, y + s * 0.1),
                                    QPointF(x + s * 0.7, y + s * 0.3)]))
    painter.restore()


def pencil(painter: QPainter, rect: QRectF, colour: QColor) -> None:
    """« Retoucher »."""
    x, y, s = _square(painter, rect, colour)
    painter.drawPolygon(QPolygonF([QPointF(x + s * a, y + s * b) for a, b in (
        (0.1, 0.9), (0.16, 0.66), (0.7, 0.12), (0.88, 0.3), (0.34, 0.84))]))
    painter.drawLine(QPointF(x + s * 0.58, y + s * 0.24), QPointF(x + s * 0.76, y + s * 0.42))
    painter.restore()
