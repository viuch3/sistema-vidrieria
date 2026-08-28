"""Conexión a PostgreSQL.

Solo el motor y las sesiones. Ninguna consulta de negocio vive aquí.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from vidrieria.config import cargar_config


@lru_cache(maxsize=1)
def motor() -> Engine:
    """Motor de SQLAlchemy, creado una sola vez y reutilizado."""
    return create_engine(cargar_config().url_base_datos, future=True)


@lru_cache(maxsize=1)
def _fabrica_sesiones():
    return sessionmaker(bind=motor(), expire_on_commit=False)


def nueva_sesion() -> Session:
    """Abre una sesión nueva. Quien la abre es responsable de cerrarla."""
    return _fabrica_sesiones()()


def version_postgres() -> str:
    """Versión del servidor PostgreSQL. Lanza excepción si no hay conexión."""
    with motor().connect() as conexion:
        return conexion.execute(text("SELECT version()")).scalar_one()


@contextmanager
def sesion_de_trabajo() -> Iterator[Session]:
    """Abre una sesión, confirma al terminar bien y deshace si algo falla.

    Los servicios no confirman por su cuenta: así una operación que toca varias
    tablas queda completa o no queda. Quien la usa es la interfaz.
    """
    sesion = nueva_sesion()
    try:
        yield sesion
        sesion.commit()
    except Exception:
        sesion.rollback()
        raise
    finally:
        sesion.close()
