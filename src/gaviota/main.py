"""Application entry point for Gaviota."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from gaviota import __app_name__, __version__
from gaviota.resources import get_asset_path
from gaviota.ui.main_window import MainWindow
from gaviota.ui.styles import APP_STYLESHEET


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(args)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setStyleSheet(APP_STYLESHEET)

    icon_path = get_asset_path("icon.png")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    initial_image = args[1] if len(args) > 1 else None
    window = MainWindow(initial_image=initial_image)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
