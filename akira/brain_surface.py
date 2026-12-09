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


def brain_outline():
    path = QPainterPath(QPointF(-85, 26))
    for segment in (
        (-105, 23, -111, 9, -103, -7), (-110, -22, -97, -39, -82, -43),
        (-77, -59, -58, -68, -42, -65), (-27, -77, -10, -74, 0, -67),
        (15, -76, 35, -70, 43, -62), (63, -67, 78, -55, 84, -41),
        (100, -36, 109, -22, 106, -7), (115, 8, 104, 25, 89, 30),
        (85, 43, 69, 50, 51, 46), (39, 56, 21, 52, 10, 47),
        (-3, 52, -14, 46, -22, 44), (-33, 45, -25, 67, -34, 70),
        (-42, 73, -45, 58, -44, 49), (-63, 49, -73, 38, -85, 26),
    ):
        path.cubicTo(*segment)
    path.closeSubpath()
    return path


class BrainSurface:
    def __init__(self, nodes, edges):
        self.outline = brain_outline()
        self.points = []
        for x, y, depth, phase in nodes:
            stem_offset = max(0., (y - .3) / .58) * 36
            self.points.append(QPointF(x * 103 - stem_offset, y * 77 - 4 + depth * 4))
        self.fibers = []
        for i, j in edges:
            a, b = self.points[i], self.points[j]
            mid = (a + b) * .5
            bend = QPointF((a.y() - b.y()) * .19, (b.x() - a.x()) * .19)
            path = QPainterPath(a)
            path.quadTo(mid + bend, b)
            self.fibers.append(path)
        self.tracks = [path for path in self.fibers if path.length() > 21 and path.boundingRect().top() < -20][::8][:12]
        self.surface = None
        self.cache_key = None

    def skin(self, pixels, accent, secondary, glow):
        key = (pixels, accent.name(), secondary.name(), round(glow, 2))
        if key == self.cache_key:
            return self.surface
        surface = QPixmap(pixels, math.ceil(pixels * 180 / 260))
        surface.fill(Qt.GlobalColor.transparent)
        p = QPainter(surface)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(pixels / 260, pixels / 260)
            p.translate(130, 91)
            halo(p, -11, -10, 121, 75, secondary, 90 * glow)
            halo(p, 8, -21, 110, 68, accent, 100 * glow)
            depth = QLinearGradient(-78, -65, 72, 63)
            for stop, color in ((0, '#03152c'), (.16, '#23445c'), (.33, '#172452'), (.52, '#081327'), (.8, '#14233e'), (1, '#040b1c')):
                depth.setColorAt(stop, QColor(color))
            p.fillPath(self.outline, depth)
            p.save()
            p.setClipPath(self.outline)
            for x, y, rx, ry, color, opacity in (
                (-39, -60, 63, 19, accent, 190), (43, -49, 61, 26, secondary, 174),
                (-81, -5, 37, 45, secondary, 140), (96, 2, 26, 43, accent, 178),
                (43, 40, 61, 16, secondary, 155), (-34, 48, 21, 37, accent, 190),
            ):
                halo(p, x, y, rx, ry, color, opacity * glow)
            spectrum = (accent, QColor('#8c7aff'), secondary, QColor('#ffbe65'), QColor('#4ea8ff'))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            # Intersecting strands across the dome catch the light above the face.
            for i in range(21):
                across = i / 20
                path = QPainterPath(QPointF(-98 + 28 * across, 17 - 53 * across))
                path.cubicTo(-67 + 27 * across, -98 + 25 * across,
                             23 + 56 * across, -91 + 88 * across,
                             100 - 39 * across, -22 + 69 * across)
                color = spectrum[i % len(spectrum)]
                stroke(p, path, tinted(color, 46 * glow), 2.4)
                stroke(p, path, tinted(color, 90 + 65 * glow), .47)
            for i, path in enumerate(self.fibers):
                color = spectrum[(i * 7 // 3) % len(spectrum)]
                stroke(p, path, tinted(color, 34 * glow), 2.8)
                stroke(p, path, tinted(color, 115 + 70 * glow), .44 + .16 * (i % 3))
            for i, point in enumerate(self.points):
                color = spectrum[(i * 3) % len(spectrum)]
                radius = (1.15, 1.6, 2.4, 3.2)[(i * 13 // 7) % 4]
                halo(p, point.x(), point.y(), radius * 4, radius * 4, color, 210 * glow)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(tinted(color, 225))
                p.drawEllipse(point, radius * .66, radius * .66)
                p.setBrush(QColor('#f6fcff'))
                p.drawEllipse(point, radius * .28, radius * .28)
            for i,(x,y) in enumerate(((-91,-20),(-63,-48),(-32,-60),(-8,-62),(18,-58),
                                      (45,-52),(70,-41),(91,-20),(-75,12),(76,28),(-35,47))):
                color = spectrum[(i * 3) % len(spectrum)]
                halo(p, x, y, 13, 12, color, 250 * glow)
                halo(p, x, y, 7, 1.2, '#edfbff', 220 * glow)
                halo(p, x, y, 1.2, 7, '#edfbff', 220 * glow)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#ecfbff'))
                p.drawEllipse(QPointF(x,y), .95, .95)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            # The face is a dark curved surface. Its transparent rim leaves the cortex visible.
            p.translate(22, 5)
            p.scale(74, 43)
            face = QRadialGradient(QPointF(0, 0), 1)
            for stop, opacity in ((0, 255), (.48, 251), (.72, 225), (.89, 122), (1, 0)):
                face.setColorAt(stop, tinted('#031127', opacity))
            p.setBrush(face)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(-1, -1, 2, 2))
            p.restore()
            stroke(p, self.outline, tinted(accent, 40 + 60 * glow), .65)
        finally:
            p.end()
        self.cache_key, self.surface = key, surface
        return surface

    def paint(self, p, width, height, state, motion, level, accent, secondary, primary, glow, caption):
        scale = min(width / 262, (height - (26 if caption else 0)) / 184)
        if scale <= 0:
            return
        phase, pose = motion.phase, motion.values
        pixels = min(1040, max(208, math.ceil(scale * p.device().devicePixelRatioF() * 260 / 32) * 32))
        skin = self.skin(pixels, accent, secondary, glow)
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(width * .5, (height - (26 if caption else 0)) * .5 - scale * 3)
        p.scale(scale, scale)
        # The stationary platform and its reflection sit below the floating head.
        halo(p, -3, 78, 127, 15, secondary, 175 * glow)
        halo(p, -12, 73, 90, 8, accent, 160 * glow)
        for radius, y, line, color in ((121, 78, 1.3, secondary), (109, 75, .8, accent), (89, 73, 1.7, accent), (62, 71, .8, secondary)):
            ring = QPainterPath()
            ring.addEllipse(QRectF(-radius, y - radius * .083, radius * 2, radius * .166))
            stroke(p, ring, tinted(color, 55 * glow), line * 4)
            stroke(p, ring, tinted(color, 120 + 105 * glow), line)
        p.translate(0, 1.5 * math.sin(phase * 1.6) + 27 * pose['bounce'])
        p.rotate(math.degrees(pose['tilt']) + 1.4 * math.sin(phase * .55))
        p.scale(pose['spread'], pose['spread'] * (1 + .012 * math.sin(phase * 1.7)))
        p.drawPixmap(QRectF(-130, -91, 260, skin.height() * 260 / skin.width()), skin, QRectF(skin.rect()))
        for i, track in enumerate(self.tracks):
            pos = track.pointAtPercent((phase * (.12 + .12 * pose['energy']) + i * .37) % 1)
            halo(p, pos.x(), pos.y(), 4, 4, accent if i % 2 else secondary, 205 * glow)
        for i in range(3):
            p.save()
            p.rotate((-24, 13, -5)[i])
            radius = (37, 51, 65)[i]
            angle = phase * (.43 + .11 * i) + i * 2.1
            particle = QPointF(116 * math.cos(angle), radius * math.sin(angle) - 8)
            orbit = QPainterPath()
            orbit.arcMoveTo(QRectF(-116, -8 - radius, 232, 2 * radius), 18 + i * 109)
            orbit.arcTo(QRectF(-116, -8 - radius, 232, 2 * radius), 18 + i * 109, 98)
            color = secondary if i != 1 else accent
            stroke(p, orbit, tinted(color, 135 * glow), .63)
            halo(p, particle.x(), particle.y(), 5.5, 5.5, color, 205 * glow)
            p.restore()
        # Eyes, smile, blinking and speech movement are drawn independently of the skin.
        blink = max(0., 1 - abs(phase % 4.7 - 4.45) / .13)
        eye_height = max(1.1, 21 * pose['eye'] * (1 - .96 * blink))
        features = QPainterPath()
        for x in (-7, 59):
            y = 7 - (x + 7) * .065
            features.moveTo(x - 9, y)
            features.cubicTo(x - 9, y - eye_height * 1.47, x + 9, y - eye_height * 1.47, x + 9, y - .7)
        mouth_y = 19
        features.moveTo(17, mouth_y)
        opening = max(pose['mouth'] * 3, level * 12 if state == 'Hablando' else 0)
        features.quadTo(24, mouth_y + 9 * pose['smile'] + opening, 32, mouth_y - 1)
        if opening > 3:
            features.quadTo(24, mouth_y + 2 * pose['smile'] + 1, 17, mouth_y)
        for line, alpha in ((13, 32 * glow), (8, 74 * glow), (5.3, 155 * glow)):
            stroke(p, features, tinted(primary, alpha), line)
        stroke(p, features, QColor('#e6ffff'), 3.4)
        p.restore()
        if caption:
            p.setPen(primary)
            p.drawText(QRectF(0, height - 26, width, 24), Qt.AlignmentFlag.AlignCenter, state)
