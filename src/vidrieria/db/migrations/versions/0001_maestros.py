"""Maestros: parámetros, materiales, productos, variables y recetas.

Revision ID: 0001_maestros
Revises:
Fecha: 2026-08-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_maestros"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Los enums se guardan como texto con un CHECK, no como tipo nativo de PostgreSQL:
# agregar un valor después es recrear una restricción y no un ALTER TYPE.
#
# Ojo con los nombres: la convención del metadata ya antepone "ck_<tabla>_", así que
# aquí se pasa el nombre pelado. Escribir "ck_material_tipo_material" produce
# "ck_material_ck_material_tipo_material" y 'alembic check' lo reporta como diferencia.
TIPOS_MATERIAL = ("PERFIL", "VIDRIO", "ACCESORIO", "INSUMO")
UNIDADES = ("ML", "M2", "UNIDAD")


def _en(columna: str, valores: tuple[str, ...]) -> str:
    lista = ", ".join(f"'{v}'" for v in valores)
    return f"{columna} IN ({lista})"


def upgrade() -> None:
    op.create_table(
        "parametro",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("clave", sa.String(length=60), nullable=False),
        sa.Column("valor", sa.String(length=200), nullable=False),
        sa.Column("descripcion", sa.String(length=250), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_parametro"),
        sa.UniqueConstraint("clave", name="uq_parametro_clave"),
    )

    op.create_table(
        "material",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("unidad", sa.String(length=20), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("desperdicio_pct", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_material"),
        sa.UniqueConstraint("nombre", name="uq_material_nombre"),
        sa.CheckConstraint(_en("tipo", TIPOS_MATERIAL), name="tipo_material"),
        sa.CheckConstraint(_en("unidad", UNIDADES), name="unidad_medida"),
        sa.CheckConstraint("precio_unitario >= 0", name="precio_no_negativo"),
    )

    op.create_table(
        "producto",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("margen_pct", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_producto"),
        sa.UniqueConstraint("nombre", name="uq_producto_nombre"),
    )

    op.create_table(
        "producto_variable",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=30), nullable=False),
        sa.Column("etiqueta", sa.String(length=80), nullable=False),
        sa.Column("valor_por_defecto", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("minimo", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("maximo", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_producto_variable"),
        sa.ForeignKeyConstraint(
            ["producto_id"],
            ["producto.id"],
            name="fk_producto_variable_producto_id_producto",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("producto_id", "nombre", name="variable_unica_por_producto"),
    )

    op.create_table(
        "receta_linea",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("material_id", sa.Integer(), nullable=False),
        sa.Column("formula", sa.String(length=200), nullable=False),
        sa.Column("nota", sa.String(length=200), nullable=True),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_receta_linea"),
        sa.ForeignKeyConstraint(
            ["producto_id"],
            ["producto.id"],
            name="fk_receta_linea_producto_id_producto",
            ondelete="CASCADE",
        ),
        # RESTRICT: un material usado en una receta no se puede borrar.
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["material.id"],
            name="fk_receta_linea_material_id_material",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    op.drop_table("receta_linea")
    op.drop_table("producto_variable")
    op.drop_table("producto")
    op.drop_table("material")
    op.drop_table("parametro")
