"""Lo que entró y lo que salió en un rango de fechas.

Es el reporte que el dueño mira el sábado. Nada de contabilidad: dos columnas y una
resta.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from vidrieria.core.tipos import CategoriaGasto, MedioPago
from vidrieria.services import cotizaciones, gastos

CERO = Decimal("0")


@dataclass(frozen=True)
class Resumen:
    """Entradas, salidas y la diferencia."""

    desde: date
    hasta: date
    ingresos: Decimal
    ingresos_por_medio: dict[MedioPago, Decimal]
    egresos: Decimal
    egresos_por_categoria: dict[CategoriaGasto, Decimal]
    egresos_por_material: dict[str, Decimal]

    @property
    def diferencia(self) -> Decimal:
        return self.ingresos - self.egresos


def ingresos_por_medio(pagos) -> dict[MedioPago, Decimal]:
    """Dónde quedó la plata que entró: cuánta en efectivo, cuánta en el banco.

    El dueño necesita saberlo para cuadrar la caja al cerrar: lo que entró en
    efectivo tiene que estar físicamente en el cajón.
    """
    acumulado: dict[MedioPago, Decimal] = {}
    for pago in pagos:
        clave = MedioPago(pago.medio)
        acumulado[clave] = acumulado.get(clave, CERO) + pago.monto
    return dict(sorted(acumulado.items(), key=lambda par: par[1], reverse=True))


def resumen(sesion: Session, desde: date, hasta: date) -> Resumen:
    pagos, total_ingresos = cotizaciones.ingresos(sesion, desde, hasta)
    salidas = gastos.listar(sesion, desde, hasta)

    return Resumen(
        desde=desde,
        hasta=hasta,
        ingresos=total_ingresos,
        ingresos_por_medio=ingresos_por_medio(pagos),
        egresos=gastos.total(salidas),
        egresos_por_categoria=gastos.por_categoria(salidas),
        egresos_por_material=gastos.por_material(salidas),
    )
