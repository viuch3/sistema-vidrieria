"""Configuración de Alembic.

La URL de la base no se escribe en alembic.ini: se toma de `vidrieria.config`, que a
su vez lee el `.env`. Así hay un solo lugar donde cambiar la conexión.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from vidrieria.config import cargar_config
from vidrieria.db import modelos  # noqa: F401  registra las tablas en el metadata
from vidrieria.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", cargar_config().url_base_datos)

target_metadata = Base.metadata


def migrar_sin_conexion() -> None:
    """Genera el SQL sin tocar la base (`alembic upgrade head --sql`)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def migrar_con_conexion() -> None:
    """Aplica las migraciones contra la base real."""
    conectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with conectable.connect() as conexion:
        context.configure(
            connection=conexion,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    migrar_sin_conexion()
else:
    migrar_con_conexion()
