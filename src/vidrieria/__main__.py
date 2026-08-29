"""Punto de entrada.

Se ejecuta con `python -m vidrieria` o con el comando `vidrieria` que instala el
entorno virtual.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from vidrieria import __version__, registro
from vidrieria.config import cargar_config
from vidrieria.db.session import version_postgres
from vidrieria.ui import errores, estilo


def main() -> int:
    """Arranca la aplicación y devuelve el código de salida."""
    config = cargar_config()

    registro.configurar()
    registro.anotar_arranque(__version__, config.url_base_datos)
    anotador = logging.getLogger("vidrieria")

    app = QApplication(sys.argv)
    app.setApplicationName(config.nombre_app)
    app.setApplicationVersion(__version__)
    estilo.aplicar(app)
    errores.instalar()

    try:
        version_postgres()
    except Exception as error:  # noqa: BLE001 - se le explica al usuario
        anotador.error("Sin conexión a la base de datos: %s", error)
        # Sin base de datos no hay nada que mostrar, pero tampoco hay por qué
        # enseñarle una traza a alguien que solo quiere cotizar una ventana.
        QMessageBox.critical(
            None,
            config.nombre_app,
            "No pude conectarme a la base de datos.\n\n"
            "Abre Postgres.app y verifica que el servidor esté encendido.\n\n"
            f"Detalle técnico: {type(error).__name__}: {error}",
        )
        return 1

    from vidrieria.ui.ventana_principal import VentanaPrincipal, preparar_datos

    try:
        preparar_datos()
    except Exception as error:  # noqa: BLE001 - se le explica al usuario
        # Caso típico del primer arranque: la base existe pero no tiene tablas.
        anotador.error("Faltan las tablas: %s", error)
        QMessageBox.critical(
            None,
            config.nombre_app,
            "La base de datos existe pero le faltan las tablas.\n\n"
            "Desde la carpeta del proyecto, ejecuta:\n"
            "    ./.venv/bin/alembic upgrade head\n\n"
            f"Detalle técnico: {type(error).__name__}: {error}",
        )
        return 1

    ventana = VentanaPrincipal()
    ventana.show()
    anotador.info("Ventana abierta")

    codigo = app.exec()
    anotador.info("Cerrado con código %s", codigo)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
