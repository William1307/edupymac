"""Render the app logo (resources/edupymac.svg) to a macOS .icns file.

uv run python scripts/make_icns.py build/icon/edupymac.icns
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

SVG = Path(__file__).parents[1] / "src" / "edupymac" / "resources" / "edupymac.svg"


def main(out: Path) -> None:
    app = QGuiApplication(sys.argv[:1])  # noqa: F841 (QSvgRenderer needs an application)
    renderer = QSvgRenderer(QByteArray(SVG.read_bytes()))
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "edupymac.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                image = QImage(size * scale, size * scale, QImage.Format.Format_ARGB32)
                image.fill(Qt.GlobalColor.transparent)
                painter = QPainter(image)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                renderer.render(painter)
                painter.end()
                suffix = "@2x" if scale == 2 else ""
                image.save(str(iconset / f"icon_{size}x{size}{suffix}.png"))
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out)], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
