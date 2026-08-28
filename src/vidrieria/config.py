"""Configuración del sistema.

Se lee del archivo `.env` de la raíz del proyecto, con valores por defecto pensados
para Postgres.app, que crea un usuario con el nombre de la cuenta de macOS y sin
contraseña.
"""

from __future__ import annotations

import getpass
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    """Valores de configuración ya resueltos."""

    url_base_datos: str
    nombre_app: str = "Sistema Vidriería"


def usuario_del_sistema() -> str:
    """Nombre de la cuenta de macOS, que es también el usuario de Postgres.app."""
    return os.environ.get("USER") or getpass.getuser()


def construir_url(nombre_base: str, usuario: str | None = None) -> str:
    """Arma la URL de conexión de SQLAlchemy para una base local."""
    usuario = usuario or usuario_del_sistema()
    return f"postgresql+psycopg://{usuario}@localhost:5432/{nombre_base}"


@lru_cache(maxsize=1)
def cargar_config() -> Config:
    """Devuelve la configuración. Se calcula una sola vez por ejecución.

    En pruebas, usar `cargar_config.cache_clear()` después de cambiar variables de
    entorno.
    """
    load_dotenv(RAIZ_PROYECTO / ".env")
    url = os.environ.get("VIDRIERIA_DB_URL")
    if not url:
        url = construir_url(os.environ.get("VIDRIERIA_DB_NOMBRE", "vidrieria_dev"))
    return Config(url_base_datos=url)
