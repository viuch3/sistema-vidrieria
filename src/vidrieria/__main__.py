"""Punto de entrada.

Se ejecuta con `python -m vidrieria` o con el comando `vidrieria` que instala el
entorno virtual.
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from vidrieria.config import cargar_config
from vidrieria.ui.ventana_principal import VentanaPrincipal


def main() -> int:
    """Arranca la aplicación y devuelve el código de salida."""
    app = QApplication(sys.argv)
    app.setApplicationName(cargar_config().nombre_app)

    ventana = VentanaPrincipal()
    ventana.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
