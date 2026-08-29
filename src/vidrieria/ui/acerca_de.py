"""Ventana «Acerca de».

No es decoración: cuando el cliente llame a decir que algo no funciona, esta pantalla
tiene las cinco cosas que hay que preguntarle, y un botón para abrir la carpeta del
registro.
"""

from __future__ import annotations

import platform

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QWidget

from vidrieria import __version__
from vidrieria.config import cargar_config
from vidrieria.db.session import version_postgres
from vidrieria.registro import archivo_de_registro, carpeta_de_registros, sin_contrasena


def _version_de_la_base() -> str:
    try:
        return version_postgres().split(" on ")[0]
    except Exception:  # noqa: BLE001 - aquí solo se informa
        return "sin conexión"


def mostrar(padre: QWidget | None = None) -> None:
    from PySide6.QtCore import qVersion

    config = cargar_config()
    datos = [
        f"Versión {__version__}",
        "",
        f"Python {platform.python_version()} · Qt {qVersion()}",
        f"macOS {platform.mac_ver()[0] or platform.system()} · {platform.machine()}",
        f"{_version_de_la_base()}",
        f"Conexión: {sin_contrasena(config.url_base_datos)}",
        "",
        f"Registro: {archivo_de_registro()}",
    ]

    dialogo = QMessageBox(padre)
    dialogo.setIconPixmap(QMessageBox.standardIcon(QMessageBox.Icon.Information))
    dialogo.setWindowTitle(f"Acerca de {config.nombre_app}")
    dialogo.setText(f"<b>{config.nombre_app}</b>")
    dialogo.setInformativeText("<br>".join(datos))

    abrir = dialogo.addButton("Abrir carpeta del registro", QMessageBox.ButtonRole.ActionRole)
    dialogo.addButton(QMessageBox.StandardButton.Close)
    dialogo.exec()

    if dialogo.clickedButton() is abrir:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(carpeta_de_registros())))
