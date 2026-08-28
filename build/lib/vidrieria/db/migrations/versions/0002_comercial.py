"""Comercial: clientes, cotizaciones, desglose congelado y pagos.

Revision ID: 0002_comercial
Revises: 0001_maestros
Fecha: 2026-08-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_comercial"
down_revision: str | None = "0001_maestros"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Los nombres de los CHECK van pelados: la convención del metadata ya antepone
# "ck_<tabla>_". Y todo CHECK que se cree aquí tiene que estar declarado también en
# el modelo, o 'alembic check' lo reportará como sobrante.
ESTADOS = (
    "BORRADOR",
    "ENVIADA",
    "APROBADA",
    "EN_PRODUCCION",
    "EN_INSTALACION",
    "ENTREGADA",
    "ANULADA",
)
MEDIOS_PAGO = ("EFECTIVO", "TRANSFERENCIA", "TARJETA", "OTRO")

def _marcas() -> tuple[sa.Column, ...]:
    """Columnas de fecha, nuevas en cada llamada.

    No se puede guardar una tupla de Column a nivel de módulo y reusarla: un objeto
    Column pertenece a una sola tabla, y al asignarlo a la segunda SQLAlchemy falla
    con "already assigned to Table".
    """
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


def _en(columna: str, valores: tuple[str, ...]) -> str:
    lista = ", ".join(f"'{valor}'" for valor in valores)
    return f"{columna} IN ({lista})"


def upgrade() -> None:
    op.create_table(
        "cliente",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("documento", sa.String(length=30), nullable=True),
        sa.Column("telefono", sa.String(length=40), nullable=True),
        sa.Column("correo", sa.String(length=120), nullable=True),
        sa.Column("direccion", sa.String(length=200), nullable=True),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.Column("activo", sa.Boolean(), nullable=False),
        *_marcas(),
        sa.PrimaryKeyConstraint("id", name="pk_cliente"),
    )
    op.create_index("ix_cliente_nombre", "cliente", ["nombre"])

    op.create_table(
        "cotizacion",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("cliente_id", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("vigencia_dias", sa.Integer(), nullable=False),
        sa.Column("direccion_obra", sa.String(length=200), nullable=True),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.Column("iva_pct", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("anticipo_pct", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("total_costo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_utilidad", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_sin_iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        *_marcas(),
        sa.PrimaryKeyConstraint("id", name="pk_cotizacion"),
        sa.UniqueConstraint("numero", name="uq_cotizacion_numero"),
        sa.ForeignKeyConstraint(
            ["cliente_id"],
            ["cliente.id"],
            name="fk_cotizacion_cliente_id_cliente",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_en("estado", ESTADOS), name="estado_cotizacion"),
        sa.CheckConstraint("vigencia_dias > 0", name="vigencia_positiva"),
    )
    op.create_index("ix_cotizacion_cliente_id", "cotizacion", ["cliente_id"])

    op.create_table(
        "cotizacion_item",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cotizacion_id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("ancho", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("alto", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("cantidad", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("variables", sa.JSON(), nullable=False),
        sa.Column("costo_materiales", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("margen_pct", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("utilidad", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("precio_sin_iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("iva_pct", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        *_marcas(),
        sa.PrimaryKeyConstraint("id", name="pk_cotizacion_item"),
        sa.ForeignKeyConstraint(
            ["cotizacion_id"],
            ["cotizacion.id"],
            name="fk_cotizacion_item_cotizacion_id_cotizacion",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["producto_id"],
            ["producto.id"],
            name="fk_cotizacion_item_producto_id_producto",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("ancho > 0 AND alto > 0", name="medidas_positivas"),
        sa.CheckConstraint("cantidad > 0", name="cantidad_positiva"),
    )
    op.create_index("ix_cotizacion_item_cotizacion_id", "cotizacion_item", ["cotizacion_id"])

    op.create_table(
        "item_material",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("material_id", sa.Integer(), nullable=False),
        sa.Column("material_nombre", sa.String(length=120), nullable=False),
        sa.Column("unidad", sa.String(length=20), nullable=False),
        sa.Column("cantidad_neta", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("desperdicio_pct", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("cantidad_total", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("nota", sa.String(length=200), nullable=True),
        sa.Column("orden", sa.Integer(), nullable=False),
        *_marcas(),
        sa.PrimaryKeyConstraint("id", name="pk_item_material"),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["cotizacion_item.id"],
            name="fk_item_material_item_id_cotizacion_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["material.id"],
            name="fk_item_material_material_id_material",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_item_material_item_id", "item_material", ["item_id"])

    op.create_table(
        "pago",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cotizacion_id", sa.Integer(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("monto", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("medio", sa.String(length=20), nullable=False),
        sa.Column("es_anticipo", sa.Boolean(), nullable=False),
        sa.Column("nota", sa.String(length=200), nullable=True),
        *_marcas(),
        sa.PrimaryKeyConstraint("id", name="pk_pago"),
        # RESTRICT: no se borra un trabajo que ya tiene plata registrada.
        sa.ForeignKeyConstraint(
            ["cotizacion_id"],
            ["cotizacion.id"],
            name="fk_pago_cotizacion_id_cotizacion",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_en("medio", MEDIOS_PAGO), name="medio_pago"),
        sa.CheckConstraint("monto > 0", name="monto_positivo"),
    )
    op.create_index("ix_pago_cotizacion_id", "pago", ["cotizacion_id"])


def downgrade() -> None:
    op.drop_table("pago")
    op.drop_table("item_material")
    op.drop_table("cotizacion_item")
    op.drop_table("cotizacion")
    op.drop_table("cliente")
