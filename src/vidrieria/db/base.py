"""Cimientos del mapeo objeto-relacional.

Aquí solo vive la clase `Base` y lo que comparten todas las tablas. Los modelos
concretos están en `modelos.py`.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Nombres predecibles para índices y restricciones. Sin esto, Alembic genera
# migraciones con nombres automáticos distintos en cada máquina y las diferencias
# aparecen como cambios fantasma.
CONVENCION_NOMBRES = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Clase de la que heredan todas las tablas."""

    metadata = MetaData(naming_convention=CONVENCION_NOMBRES)


class MarcasDeTiempo:
    """Cuándo se creó y cuándo se tocó por última vez cada registro."""

    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
