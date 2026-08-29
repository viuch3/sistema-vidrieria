"""Cuentas de cobro: cuánto se pagó, cuánto falta, si alcanza para producir.

Aritmética pura sobre importes ya conocidos. No sabe de pagos guardados en la base;
recibe los montos y responde. Es el segundo dolor del taller —"se me olvidó cobrar el
saldo"— y por eso conviene que sea la parte más fácil de probar del sistema.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from vidrieria.core.formato import pesos

CERO = Decimal("0")
PESO = Decimal("1")


def _a_pesos(valor: Decimal) -> Decimal:
    """Redondea al peso. El peso colombiano no tiene centavos en circulación."""
    return valor.quantize(PESO, rounding=ROUND_HALF_UP)


class PagoInvalido(ValueError):
    """El abono no se puede registrar. El mensaje va dirigido al usuario."""


@dataclass(frozen=True)
class Resumen:
    """Estado de cobro de un trabajo."""

    total: Decimal
    pagado: Decimal
    saldo: Decimal
    #: Fracción pagada del total: 0.5 son la mitad. Un total en cero da 0.
    proporcion_pagada: Decimal

    @property
    def esta_pagado(self) -> bool:
        return self.saldo <= CERO


def resumir(total: Decimal, pagos: Iterable[Decimal]) -> Resumen:
    """Cuánto se ha abonado a un trabajo y cuánto queda."""
    total = _a_pesos(Decimal(total))
    pagado = _a_pesos(sum((Decimal(pago) for pago in pagos), CERO))
    proporcion = CERO if total <= CERO else pagado / total
    return Resumen(
        total=total,
        pagado=pagado,
        saldo=_a_pesos(total - pagado),
        proporcion_pagada=proporcion,
    )


def anticipo_minimo(total: Decimal, anticipo_pct: Decimal) -> Decimal:
    """Lo mínimo que hay que abonar para poder producir.

    Se redondea **hacia arriba**, no al peso más cercano. Con el redondeo normal, la
    mitad de 444.037 da 222.018, y abonar esa cifra exacta seguiría siendo menos del
    50 %: el sistema pediría un número que después rechazaría por un peso. Un error
    así, en el mostrador, no se entiende ni se perdona.
    """
    return (Decimal(total) * Decimal(anticipo_pct)).quantize(PESO, rounding=ROUND_CEILING)


def cubre_anticipo(resumen: Resumen, anticipo_pct: Decimal) -> bool:
    """¿Lo abonado alcanza el anticipo que exige el negocio?

    Es la condición para mandar un trabajo a producción: sin esto, el taller compra
    material con plata propia.

    Compara contra `anticipo_minimo` y no contra la proporción, para que la cifra que
    se le pide al cliente y la que el sistema acepta sean exactamente la misma.
    """
    if resumen.total <= CERO:
        return False
    return resumen.pagado >= anticipo_minimo(resumen.total, anticipo_pct)


def validar_abono(monto: Decimal, resumen: Resumen, permitir_exceso: bool = False) -> Decimal:
    """Revisa un abono antes de registrarlo y devuelve el monto normalizado.

    Por defecto no deja cobrar de más: casi siempre es un dedazo, y un saldo negativo
    ensucia la cartera. `permitir_exceso` existe para los casos reales de propina o
    ajuste, y la decisión queda en quien registra, no escondida en el código.
    """
    monto = _a_pesos(Decimal(monto))
    if monto <= CERO:
        raise PagoInvalido("El abono tiene que ser mayor que cero.")
    if not permitir_exceso and monto > resumen.saldo:
        raise PagoInvalido(
            f"El abono de {pesos(monto)} es mayor que el saldo pendiente, "
            f"que es {pesos(resumen.saldo)}."
        )
    return monto
