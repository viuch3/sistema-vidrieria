"""El consecutivo de cotizaciones reinicia cada año.

Revision ID: 0004_numero_por_anio
Revises: 0003_gastos
Fecha: 2026-08-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_numero_por_anio"
down_revision: str | None = "0003_gastos"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Se agrega admitiendo nulos, se rellena con el año de cada cotización y solo
    # entonces se exige. Al revés, la migración fallaría en cualquier base con datos.
    op.add_column("cotizacion", sa.Column("anio", sa.Integer(), nullable=True))
    op.execute("UPDATE cotizacion SET anio = EXTRACT(YEAR FROM fecha)")
    op.alter_column("cotizacion", "anio", nullable=False)

    op.drop_constraint("uq_cotizacion_numero", "cotizacion", type_="unique")
    op.create_unique_constraint("numero_unico_por_anio", "cotizacion", ["anio", "numero"])


def downgrade() -> None:
    op.drop_constraint("numero_unico_por_anio", "cotizacion", type_="unique")
    op.create_unique_constraint("uq_cotizacion_numero", "cotizacion", ["numero"])
    op.drop_column("cotizacion", "anio")
