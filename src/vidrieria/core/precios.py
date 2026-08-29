"""Motor de precios: de una receta y unas medidas, a un precio con su desglose.

Funciones puras. No sabe de base de datos ni de ventanas: recibe los datos ya
cargados y devuelve el resultado. Por eso se puede comparar contra el cuaderno del
vidriero sin arrancar el programa.

El recorrido de un renglón de cotización:

    fórmula ─► consumo de una unidad ─► × cantidad ─► + desperdicio ─► × precio
                                                                          │
                        costo de materiales ◄─────────────────────────────┘
                                 │
                                 ├─ + margen ─► precio sin IVA
                                 └────────────────► + IVA ─► total

Dos cosas que no están aquí a propósito:

- **El m² mínimo facturable** se escribe en la propia fórmula del vidrio:
  `maximo(ancho * alto, 0.5)`. No hace falta una función del motor.
- **La mano de obra y la instalación** se modelan como un material más, con unidad
  UNIDAD o M2 y su precio. Así entran al cálculo sin ningún caso especial.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from vidrieria.core.formulas import FormulaInvalida, evaluar

CERO = Decimal("0")
UNO = Decimal("1")
PESO = Decimal("1")


def _a_pesos(valor: Decimal) -> Decimal:
    """Redondea al peso, como redondea una persona.

    El peso colombiano no tiene centavos en circulación: cobrar $ 444.036,60 no
    significa nada en el mostrador. Se redondea al peso en cada renglón del desglose,
    no solo al final, para que la suma impresa cuadre exactamente con el total.

    Ver docs/decisiones.md, punto 4.
    """
    return valor.quantize(PESO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class MaterialCalculo:
    """Los datos de un material que necesita el cálculo, sin la fila de la base."""

    nombre: str
    unidad: str
    precio_unitario: Decimal
    #: Si es None se usa el desperdicio general del negocio.
    desperdicio_pct: Decimal | None = None


@dataclass(frozen=True)
class LineaReceta:
    """Un material y la fórmula que dice cuánto consume una unidad del producto."""

    material: MaterialCalculo
    formula: str
    nota: str | None = None


@dataclass(frozen=True)
class Parametros:
    """Reglas del negocio que el vidriero configura en la pantalla de parámetros.

    `margen_pct` se aplica **sobre el costo**: 0.35 significa que un costo de 100
    se vende en 135. Es como habla el taller ("le gano el 35 %"), y no lo mismo que
    un margen sobre el precio de venta.
    """

    margen_pct: Decimal
    iva_pct: Decimal
    desperdicio_pct: Decimal


@dataclass(frozen=True)
class Consumo:
    """Una línea del desglose. Esto es lo que se congela dentro de la cotización.

    Ver docs/decisiones.md, punto 5: subir el precio del aluminio mañana no puede
    cambiar lo que ya se cotizó, así que estos valores se guardan, no se recalculan.
    """

    material: str
    unidad: str
    cantidad_neta: Decimal
    desperdicio_pct: Decimal
    cantidad_total: Decimal
    precio_unitario: Decimal
    costo: Decimal
    nota: str | None = None


@dataclass(frozen=True)
class ResultadoItem:
    """El precio de un renglón de cotización, con todo lo que lo explica."""

    consumos: tuple[Consumo, ...]
    cantidad: Decimal
    costo_materiales: Decimal
    margen_pct: Decimal
    utilidad: Decimal
    precio_sin_iva: Decimal
    iva_pct: Decimal
    iva: Decimal
    total: Decimal


def calcular_consumo(
    linea: LineaReceta,
    medidas: Mapping[str, Decimal | int | str],
    cantidad: Decimal,
    desperdicio_general: Decimal,
) -> Consumo:
    """Cuánto se gasta de un material y cuánto cuesta.

    La fórmula describe una unidad; aquí se multiplica por la cantidad cotizada y
    después se agrega el desperdicio.
    """
    try:
        por_unidad = evaluar(linea.formula, medidas)
    except FormulaInvalida as error:
        raise FormulaInvalida(f"En «{linea.material.nombre}»: {error}") from error

    desperdicio = (
        linea.material.desperdicio_pct
        if linea.material.desperdicio_pct is not None
        else desperdicio_general
    )

    cantidad_neta = por_unidad * cantidad
    cantidad_total = cantidad_neta * (UNO + desperdicio)
    costo = _a_pesos(cantidad_total * linea.material.precio_unitario)

    return Consumo(
        material=linea.material.nombre,
        unidad=linea.material.unidad,
        cantidad_neta=cantidad_neta,
        desperdicio_pct=desperdicio,
        cantidad_total=cantidad_total,
        precio_unitario=linea.material.precio_unitario,
        costo=costo,
        nota=linea.nota,
    )


def calcular_item(
    receta: Sequence[LineaReceta],
    medidas: Mapping[str, Decimal | int | str],
    parametros: Parametros,
    cantidad: Decimal | int | str = 1,
    margen_pct: Decimal | None = None,
) -> ResultadoItem:
    """Precio de un renglón de cotización.

    `margen_pct` permite que un producto tenga su propio margen; si es None se usa
    el general.
    """
    if not receta:
        raise ValueError("El producto no tiene receta: no hay nada que calcular.")

    unidades = Decimal(str(cantidad))
    if unidades <= 0:
        raise ValueError("La cantidad tiene que ser mayor que cero.")

    consumos = tuple(
        calcular_consumo(linea, medidas, unidades, parametros.desperdicio_pct)
        for linea in receta
    )

    costo_materiales = sum((consumo.costo for consumo in consumos), CERO)
    margen = margen_pct if margen_pct is not None else parametros.margen_pct

    utilidad = _a_pesos(costo_materiales * margen)
    precio_sin_iva = costo_materiales + utilidad
    iva = _a_pesos(precio_sin_iva * parametros.iva_pct)

    return ResultadoItem(
        consumos=consumos,
        cantidad=unidades,
        costo_materiales=costo_materiales,
        margen_pct=margen,
        utilidad=utilidad,
        precio_sin_iva=precio_sin_iva,
        iva_pct=parametros.iva_pct,
        iva=iva,
        total=precio_sin_iva + iva,
    )
