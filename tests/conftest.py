"""Base de datos para las pruebas que sí necesitan una.

Se usa una base aparte, `vidrieria_test`, para no tocar los datos de trabajo. Si no
está disponible, esas pruebas se saltan en vez de fallar: así el resto de la suite
sigue corriendo en una máquina sin PostgreSQL.

Cada prueba corre dentro de una transacción que se deshace al terminar, así que no
hace falta limpiar tablas entre pruebas. Los servicios solo hacen flush(); quien
confirma es la aplicación.

El esquema se crea con `create_all`, no con Alembic: la coincidencia entre modelos y
migraciones la vigilan `tests/test_migraciones.py` y `alembic check`.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from vidrieria.config import construir_url
from vidrieria.db import modelos  # noqa: F401  registra las tablas
from vidrieria.db.base import Base

URL_PRUEBAS = os.environ.get("VIDRIERIA_DB_URL_PRUEBAS") or construir_url("vidrieria_test")


@pytest.fixture(scope="session")
def motor():
    motor = create_engine(URL_PRUEBAS)
    try:
        with motor.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except Exception as error:  # noqa: BLE001 - da igual el motivo: no hay base
        pytest.skip(
            f"Sin base de pruebas en {URL_PRUEBAS} ({type(error).__name__}). "
            "Crea 'vidrieria_test' con: createdb vidrieria_test"
        )
    Base.metadata.drop_all(motor)
    Base.metadata.create_all(motor)
    yield motor
    motor.dispose()


@pytest.fixture
def sesion(motor):
    conexion = motor.connect()
    transaccion = conexion.begin()
    sesion = Session(bind=conexion, expire_on_commit=False)
    try:
        yield sesion
    finally:
        sesion.close()
        # Un IntegrityError dentro de la prueba ya deshizo la transacción; volver a
        # intentarlo avisa "transaction already deassociated from connection".
        if transaccion.is_active:
            transaccion.rollback()
        conexion.close()
