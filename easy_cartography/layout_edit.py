# -*- coding: utf-8 -*-
"""Lógica pura (sin Qt/QGIS) para editar posiciones por arrastre.

Los rectángulos son (x, y, ancho, alto) en milímetros; las posiciones guardadas
por el usuario se expresan como fracciones de la hoja (0-1) para que sobrevivan
a un cambio de tamaño de hoja.
"""

MIN_SIZE = 6.0   # mm: tamaño mínimo de un elemento
NO_OVERLAP_IGNORE = ("map",)   # el mapa puede quedar bajo otros elementos


def to_fractions(rect, page_w, page_h):
    x, y, w, h = rect
    return (x / page_w, y / page_h, w / page_w, h / page_h)


def from_fractions(fr, page_w, page_h):
    fx, fy, fw, fh = fr
    return (fx * page_w, fy * page_h, fw * page_w, fh * page_h)


def clamp_rect(rect, page_w, page_h, min_size=MIN_SIZE):
    """Fuerza tamaño mínimo y deja el rectángulo dentro de la hoja."""
    x, y, w, h = rect
    w = min(max(w, min_size), page_w)
    h = min(max(h, min_size), page_h)
    x = min(max(x, 0.0), page_w - w)
    y = min(max(y, 0.0), page_h - h)
    return (x, y, w, h)


def _targets(others, page_w, page_h, margin, axis):
    if axis == "x":
        pts = [0.0, margin, page_w / 2.0, page_w - margin, page_w]
        for (x, _y, w, _h) in others:
            pts += [x, x + w, x + w / 2.0]
    else:
        pts = [0.0, margin, page_h / 2.0, page_h - margin, page_h]
        for (_x, y, _w, h) in others:
            pts += [y, y + h, y + h / 2.0]
    return pts


def _best(values, targets, threshold):
    """Menor desplazamiento (target - value) con |d| <= threshold, o None. Devuelve (d, target)."""
    best = None
    for v in values:
        for t in targets:
            d = t - v
            if abs(d) <= threshold and (best is None or abs(d) < abs(best[0])):
                best = (d, t)
    return best


def snap_move(rect, others, page_w, page_h, threshold, margin):
    """Imán al mover. Devuelve (rect, guías_x, guías_y)."""
    x, y, w, h = rect
    gx, gy = [], []
    bx = _best([x, x + w, x + w / 2.0], _targets(others, page_w, page_h, margin, "x"), threshold)
    if bx:
        x += bx[0]
        gx.append(bx[1])
    by = _best([y, y + h, y + h / 2.0], _targets(others, page_w, page_h, margin, "y"), threshold)
    if by:
        y += by[0]
        gy.append(by[1])
    return (x, y, w, h), gx, gy


def snap_resize(rect, handle, others, page_w, page_h, threshold, margin):
    """Imán al redimensionar desde una esquina ('tl', 'tr', 'bl', 'br')."""
    x, y, w, h = rect
    gx, gy = [], []
    if "r" in handle:
        b = _best([x + w], _targets(others, page_w, page_h, margin, "x"), threshold)
        if b:
            w += b[0]
            gx.append(b[1])
    else:
        b = _best([x], _targets(others, page_w, page_h, margin, "x"), threshold)
        if b:
            x += b[0]
            w -= b[0]
            gx.append(b[1])
    if "b" in handle:
        b = _best([y + h], _targets(others, page_w, page_h, margin, "y"), threshold)
        if b:
            h += b[0]
            gy.append(b[1])
    else:
        b = _best([y], _targets(others, page_w, page_h, margin, "y"), threshold)
        if b:
            y += b[0]
            h -= b[0]
            gy.append(b[1])
    return (x, y, w, h), gx, gy


def resize_rect(rect, handle, dx, dy):
    """Aplica el desplazamiento (dx, dy) a la esquina ``handle``."""
    x, y, w, h = rect
    if "r" in handle:
        w += dx
    else:
        x += dx
        w -= dx
    if "b" in handle:
        h += dy
    else:
        y += dy
        h -= dy
    return (x, y, w, h)


def overlaps(a, b, gap=0.0):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw + gap <= bx or bx + bw + gap <= ax or ay + ah + gap <= by or by + bh + gap <= ay)


def separate(name, rects, page_w, page_h, gap=2.0, ignore=NO_OVERLAP_IGNORE):
    """Mueve ``rects[name]`` lo mínimo posible para que no pise a los demás (salvo el mapa).

    Devuelve el nuevo rectángulo (o el mismo si no hay solución sin salir de la hoja).
    """
    if name in ignore:
        return rects[name]
    rect = rects[name]
    others = [r for k, r in rects.items() if k != name and k not in ignore]
    for _ in range(len(others) + 1):
        blockers = [o for o in others if overlaps(rect, o, 0.0)]
        if not blockers:
            return rect
        x, y, w, h = rect
        best = None
        for o in blockers:
            ox, oy, ow, oh = o
            for cand in ((x, oy + oh + gap), (x, oy - h - gap), (ox + ow + gap, y), (ox - w - gap, y)):
                cx, cy = cand
                if cx < 0 or cy < 0 or cx + w > page_w or cy + h > page_h:
                    continue
                c = (cx, cy, w, h)
                if any(overlaps(c, other, 0.0) for other in others):
                    continue
                dist = abs(cx - x) + abs(cy - y)
                if best is None or dist < best[0]:
                    best = (dist, c)
        if best is None:
            return rect
        rect = best[1]
    return rect
