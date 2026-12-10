"""Qt rendering of the luminous brain used by Inicio, calls, and Appearance."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient


def tinted(color, alpha):
    value = QColor(color)
    value.setAlpha(max(0, min(255, round(alpha))))
    return value


def halo(painter, x, y, rx, ry, color, alpha):
    painter.save()
    painter.translate(x, y)
    painter.scale(rx, ry)
    gradient = QRadialGradient(QPointF(0, 0), 1)
    for stop, opacity in ((0, alpha), (.22, alpha * .72), (.58, alpha * .24), (1, 0)):
        gradient.setColorAt(stop, tinted(color, opacity))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawEllipse(QRectF(-1, -1, 2, 2))
    painter.restore()


def stroke(painter, path, color, width):
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)


class BrainSurface:
    """The approved cortex and platform are separate skins on a live expression rig."""

    def __init__(self, nodes, edges):
        from pathlib import Path
        assets = Path(__file__).with_name("assets") / "studio"
        self.cortex = QPixmap(str(assets / "cortex.png"))
        self.platform = QPixmap(str(assets / "base-luminosa.png"))
        self.surface = None
        self.cache_key = None
        self.paths = []
        for x, y, a, b, c, d in (
            (58, 103, 86, 64, 151, 151), (104, 135, 152, 64, 207, 53),
            (143, 67, 193, 32, 245, 32), (191, 172, 148, 147, 103, 135),
            (245, 27, 302, 43, 353, 78), (357, 127, 345, 167, 303, 182),
            (152, 150, 186, 169, 194, 216),
        ):
            path = QPainterPath(QPointF(x, y))
            path.quadTo(a, b, c, d)
            self.paths.append(path)

    def skin(self, pixels, accent, secondary, glow):
        key = (pixels, accent.name(), secondary.name(), round(glow, 2))
        if key != self.cache_key:
            self.surface = self.cortex.scaledToWidth(pixels, Qt.TransformationMode.SmoothTransformation)
            if accent.name() not in ("#19edf0", "#23ddf4") or secondary.name() not in ("#f035c8", "#ed58cc"):
                tint = QPainter(self.surface)
                tint.setCompositionMode(QPainter.CompositionMode_SourceAtop)
                grade = QLinearGradient(0, 0, self.surface.width(), 0)
                grade.setColorAt(0, tinted(secondary, 85))
                grade.setColorAt(1, tinted(accent, 95))
                tint.fillRect(self.surface.rect(), grade)
                tint.end()
            self.cache_key = key
        return self.surface

    def paint(self, p, width, height, state, motion, level, accent, secondary, primary, glow, caption):
        available = height - (26 if caption else 0)
        scale = min(width / 400, available / 257)
        if scale <= 0:
            return
        phase, pose = motion.phase, motion.values
        pixels = min(1400, max(208, math.ceil(scale * p.device().devicePixelRatioF() * 400 / 32) * 32))
        skin = self.skin(pixels, accent, secondary, glow)
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate((width - scale * 400) / 2, (available - scale * 257) / 2)
        p.scale(scale, scale)
        target = QRectF(0, 0, 400, 257)
        p.setOpacity(.58 + .42 * glow)
        p.drawPixmap(target, self.platform, QRectF(self.platform.rect()))
        p.translate(200, 122 + 1.5 * math.sin(phase * 1.6) + 34 * pose["bounce"])
        p.rotate(math.degrees(pose["tilt"]) + .75 * math.sin(phase * .55))
        p.scale(pose["spread"], pose["spread"] * (1 + .009 * math.sin(phase * 1.7)))
        p.translate(-200, -122)
        p.drawPixmap(target, skin, QRectF(skin.rect()))
        p.setOpacity(1)
        for i, path in enumerate(self.paths):
            point = path.pointAtPercent((phase * (.10 + .11 * pose["energy"]) + i * .29) % 1)
            halo(p, point.x(), point.y(), 7, 6, secondary if i % 2 else accent, 185 * glow)
        blink = max(0., 1 - abs(phase % 4.7 - 4.45) / .13)
        lift = max(1, 27 * pose["eye"] * (1 - .96 * blink))
        features = QPainterPath()
        for x, y, half in ((230, 130, 21), (319, 118, 16)):
            features.moveTo(x - half, y)
            features.cubicTo(x - half, y - lift * 1.23, x + half - 4, y - lift * 1.40, x + half, y - 2)
        opening = max(pose["mouth"] * 4, level * 17 if state == "Hablando" else 0)
        features.moveTo(272, 131)
        features.quadTo(284, 131 + 13 * pose["smile"] + opening, 294, 129)
        if opening > 4:
            features.quadTo(283, 134, 272, 131)
        for line, strength in ((20, 36), (12, 77), (8, 160)):
            stroke(p, features, tinted(primary, strength * glow), line)
        stroke(p, features, QColor("#e9ffff"), 5)
        p.restore()
        if caption:
            p.setPen(primary)
            p.drawText(QRectF(0, height - 26, width, 24), Qt.AlignmentFlag.AlignCenter, state)
