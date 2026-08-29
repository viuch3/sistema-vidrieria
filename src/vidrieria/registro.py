"""Registro de actividad y errores.

En una aplicación de escritorio, un error que sale por la consola no existe: nadie
abre la Terminal en un taller. Sin un archivo de registro, "se cerró solo" es toda la
información que se puede recoger por teléfono.

El archivo vive donde macOS espera que vivan los registros de una aplicación
(~/Library/Logs), rota al llegar a 1 MB y conserva cinco. Nunca se escriben datos de
conexión con contraseña.
"""

from __future__ import annotations

import logging
import platform
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

FORMATO = "%(asctime)s  %(levelname)-7s  %(name)-28s  %(message)s"
TAMANO_MAXIMO = 1_000_000
CUANTOS_CONSERVAR = 5


def carpeta_de_registros() -> Path:
    """Donde macOS espera los registros de una aplicación."""
    if sys.platform == "darwin":
        carpeta = Path.home() / "Library" / "Logs" / "Sistema Vidrieria"
    else:
        carpeta = Path.home() / ".vidrieria" / "registros"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def archivo_de_registro() -> Path:
    return carpeta_de_registros() / "vidrieria.log"


def sin_contrasena(url: str) -> str:
    """Oculta la contraseña de una URL de conexión antes de escribirla."""
    if "@" not in url or "://" not in url:
        return url
    esquema, resto = url.split("://", 1)
    credenciales, servidor = resto.rsplit("@", 1)
    if ":" in credenciales:
        usuario, _ = credenciales.split(":", 1)
        credenciales = f"{usuario}:***"
    return f"{esquema}://{credenciales}@{servidor}"


def configurar(nivel: int = logging.INFO) -> Path:
    """Deja el registro escribiendo en archivo y en consola. Devuelve la ruta."""
    destino = archivo_de_registro()

    raiz = logging.getLogger()
    raiz.setLevel(nivel)
    for anterior in list(raiz.handlers):
        raiz.removeHandler(anterior)

    a_archivo = RotatingFileHandler(
        destino, maxBytes=TAMANO_MAXIMO, backupCount=CUANTOS_CONSERVAR, encoding="utf-8"
    )
    a_archivo.setFormatter(logging.Formatter(FORMATO))
    raiz.addHandler(a_archivo)

    a_consola = logging.StreamHandler()
    a_consola.setFormatter(logging.Formatter("%(levelname)-7s %(message)s"))
    raiz.addHandler(a_consola)

    # SQLAlchemy es muy hablador en INFO y ahogaría lo demás.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    return destino


def anotar_arranque(version: str, url_base: str) -> None:
    """Deja constancia de con qué se arrancó. Es la primera pregunta del soporte."""
    registro = logging.getLogger("vidrieria")
    registro.info("=" * 70)
    registro.info("Sistema Vidriería %s", version)
    registro.info(
        "macOS %s · %s · Python %s",
        platform.mac_ver()[0] or platform.system(),
        platform.machine(),
        platform.python_version(),
    )
    registro.info("Base de datos: %s", sin_contrasena(url_base))
