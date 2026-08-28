"""Ventana principal.

En el Hito 1 solo demuestra tres cosas: que la aplicación abre, que Qt dibuja, y que
la base de datos responde. Los módulos reales se van colgando de aquí.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow, QVBoxLayout, QWidget

from vidrieria.config import cargar_config
from vidrieria.db.session import version_postgres


class VentanaPrincipal(QMainWindow):
    """Ventana raíz de la aplicación."""

    def __init__(self) -> None:
        super().__init__()
        config = cargar_config()

        self.setWindowTitle(config.nombre_app)
        self.resize(880, 520)

        titulo = QLabel(config.nombre_app)
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo.setStyleSheet("font-size: 30px; font-weight: 600;")

        subtitulo = QLabel("Cotizaciones · Taller · Cartera")
        subtitulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitulo.setStyleSheet("font-size: 15px; color: palette(mid);")

        contenedor = QWidget()
        disposicion = QVBoxLayout(contenedor)
        disposicion.addStretch(1)
        disposicion.addWidget(titulo)
        disposicion.addSpacing(8)
        disposicion.addWidget(subtitulo)
        disposicion.addStretch(1)
        self.setCentralWidget(contenedor)

        self.statusBar().showMessage(self._estado_base_datos())

    def _estado_base_datos(self) -> str:
        """Texto para la barra de estado, sin tumbar la ventana si la base no está."""
        try:
            version = version_postgres()
        except Exception as error:  # noqa: BLE001 - se muestra, no se propaga
            return f"⚠  Sin conexión a la base de datos ({type(error).__name__})"
        return f"✓  Conectado a {version.split(' on ')[0]}"
