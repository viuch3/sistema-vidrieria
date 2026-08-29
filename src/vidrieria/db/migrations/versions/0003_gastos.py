"""Gastos: la plata que sale del taller.

Revision ID: 0003_gastos
Revises: 0002_comercial
Fecha: 2026-08-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_gastos"
down_revision: str | None = "0002_comercial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CATEGORIAS = (
    "MATERIALES",
    "HERRAMIENTA",
    "NOMINA",
    "ARRIENDO",
    "SERVICIOS",
    "TRANSPORTE",
    "IMPUESTOS",
    "OTRO",
)
MEDIOS_PAGO = ("EFECTIVO", "TRANSFERENCIA", "TARJETA", "OTRO")


def _en(columna: str, valores: tuple[str, ...]) -> str:
    lista = ", ".join(f"'{valor}'" for valor in valores)
    return f"{columna} IN ({lista})"


def _marcas() -> tuple[sa.Column, ...]:
    """Columnas de fecha, nuevas en cada llamada (un Column es de una sola tabla)."""
    return (
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.create_table(
        "gasto",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("categoria", sa.String(length=20), nullable=False),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("proveedor", sa.String(length=120), nullable=True),
        sa.Column("monto", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("medio", sa.String(length=20), nullable=False),
        sa.Column("nota", sa.String(length=200), nullable=True),
        sa.Column("material_id", sa.Integer(), nullable=True),
        *_marcas(),
        sa.PrimaryKeyConstraint("id", name="pk_gasto"),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["material.id"],
            name="fk_gasto_material_id_material",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_en("categoria", CATEGORIAS), name="categoria_gasto"),
        sa.CheckConstraint(_en("medio", MEDIOS_PAGO), name="medio_pago"),
        sa.CheckConstraint("monto > 0", name="monto_positivo"),
    )
    op.create_index("ix_gasto_fecha", "gasto", ["fecha"])
    op.create_index("ix_gasto_material_id", "gasto", ["material_id"])


def downgrade() -> None:
    op.drop_table("gasto")
