"""Aura Player — a modern bilingual music & video player for Windows."""

from __future__ import annotations

import sys
import traceback

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from aura.config import APP_NAME, ORG_NAME, read_setting


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setQuitOnLastWindowClosed(False)

    try:
        from aura.archives import clear_extracted_cache
        from aura.engine import PlayerEngine
        from aura.i18n import Translator
        from aura.main_window import MainWindow

        # Also covers force-quits/crashes where the exit cleanup could not run.
        clear_extracted_cache()

        translator = Translator(read_setting("language", "en"))
        engine = PlayerEngine()
        window = MainWindow(translator, engine)
        window.show()
        return app.exec()
    except Exception as exc:
        traceback.print_exc()
        QMessageBox.critical(
            None,
            APP_NAME,
            f"Aura Player could not start.\n\n{exc}\n\n"
            "Make sure VLC 3.x is installed from videolan.org and that "
            "all requirements are installed (pip install -r requirements.txt).",
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
