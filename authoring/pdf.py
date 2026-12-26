"""Writes simple drawing sheets as a PDF with the standard library: lines, circles, filled shapes and Helvetica text."""

import math
import zlib


class Sheet:
    """One page. The origin is the bottom left corner; units are points. `grey` runs from 0 (black) to 1 (white)."""

    def __init__(self, width: float = 1190, height: float = 842):
        self.width, self.height, self.ops = width, height, []

    def _draw(self, path: str, width: float, dash: str, grey: float, fill: bool, close: bool = False) -> None:
        self.ops.append(f"q {width} w [{dash}] 0 d {grey} G {grey} g {path} {'f' if fill else 's' if close else 'S'} Q")

    def line(self, *points, width: float = 0.7, dash: str = "", grey: float = 0, close: bool = False, fill: bool = False) -> None:
        self._draw(" ".join(f"{x:.2f} {y:.2f} {'l' if i else 'm'}" for i, (x, y) in enumerate(points)), width, dash, grey, fill, close)

    def box(self, x: float, y: float, w: float, h: float, width: float = 0.7, dash: str = "", grey: float = 0, fill: bool = False) -> None:
        self._draw(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re", width, dash, grey, fill)

    def circle(self, x: float, y: float, r: float, width: float = 0.7, dash: str = "", grey: float = 0, fill: bool = False) -> None:
        k = 0.5523 * r
        arcs = [(x + r, y + k, x + k, y + r, x, y + r), (x - k, y + r, x - r, y + k, x - r, y),
                (x - r, y - k, x - k, y - r, x, y - r), (x + k, y - r, x + r, y - k, x + r, y)]
        self._draw(f"{x + r:.2f} {y:.2f} m " + " ".join(" ".join(f"{v:.2f}" for v in a) + " c" for a in arcs), width, dash, grey, fill, True)

    def cloud(self, x: float, y: float, w: float, h: float, step: float = 14) -> None:
        """A revision cloud: a ring of small bumps."""
        corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
        for a, b in zip(corners, corners[1:]):
            count = max(1, round(math.dist(a, b) / step))
            stops = [(a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count) for i in range(count + 1)]
            for p, q in zip(stops, stops[1:]):
                out = ((q[1] - p[1]) * 0.6, -(q[0] - p[0]) * 0.6)
                self._draw(f"{p[0]:.2f} {p[1]:.2f} m {p[0] + out[0]:.2f} {p[1] + out[1]:.2f} {q[0] + out[0]:.2f} {q[1] + out[1]:.2f} {q[0]:.2f} {q[1]:.2f} c", 1.1, "", 0, False)

    def text(self, x: float, y: float, words: str, size: float = 9, bold: bool = False, grey: float = 0, middle: bool = False) -> None:
        """Writes one line. `middle` centres it on x, by the average width of Helvetica letters."""
        if middle:
            x -= len(words) * size * (0.29 if bold else 0.265)
        safe = words.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        self.ops.append(f"BT {grey} g /F{2 if bold else 1} {size} Tf {x:.2f} {y:.2f} Td ({safe}) Tj ET")

    def table(self, x: float, y: float, widths: list, rows: list, height: float = 16, size: float = 8.5) -> None:
        """Draws rows downwards from the top left corner (x, y)."""
        for r, row in enumerate(rows):
            left = x
            for w, cell in zip(widths, row):
                self.box(left, y - (r + 1) * height, w, height, 0.5)
                self.text(left + 4, y - (r + 1) * height + height / 2 - size / 3, str(cell), size, bold=r == 0)
                left += w


def write(sheets: list) -> bytes:
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", ""]
    fonts = "<< /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> /F2 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> >>"
    pages = []
    for sheet in sheets:
        stream = zlib.compress("\n".join(sheet.ops).encode("latin-1"), 9)
        pages.append(len(objects) + 1)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {sheet.width} {sheet.height}] /Resources << /Font {fonts} >> /Contents {len(objects) + 2} 0 R >>")
        objects.append((f"<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n", stream, "\nendstream"))
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in pages)}] /Count {len(pages)} >>"
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode()
        out += b"".join(p if isinstance(p, bytes) else p.encode("latin-1") for p in (body if isinstance(body, tuple) else (body,))) + b"\nendobj\n"
    start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    return bytes(out + f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
