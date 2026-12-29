"""Main entry point for Titus Recovery Software."""

from __future__ import annotations

import os
import sys

from PyQt6.QtWidgets import QApplication

# Ensure apps/titus_recovery and repo root are importable when launched directly
APP_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(APP_DIR, "..", ".."))
for p in (APP_DIR, REPO_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from recovery_app.ui.main_window import TitusRecoveryMainWindow  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Titus Recovery Software")
    app.setOrganizationName("Titus")
    window = TitusRecoveryMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
