"""Cómo se escriben los números y las fechas para que los lea una persona.

Vive en core y no en la interfaz porque el PDF y la pantalla tienen que mostrar
exactamente lo mismo: si el papel dice $ 444.037 y la ventana dice 444036.60, el
cliente pregunta cuál es el bueno.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def pesos(valor: Decimal | int | float | str) -> str:
    """Formato colombiano, sin centavos: $ 1.234.567.

    Los centavos existen en la base para no perder precisión al calcular, pero
    nadie cobra 60 centavos.
    """
    return "$ " + f"{Decimal(str(valor)):,.0f}".replace(",", ".")


def cantidad(valor: Decimal | int | float | str) -> str:
    """Cantidades sin ceros de relleno y con coma decimal: 11,88 · 8 · 3,5."""
    texto = f"{Decimal(str(valor)):.4f}".rstrip("0").rstrip(".")
    return (texto or "0").replace(".", ",")


def porcentaje(valor: Decimal | int | float | str) -> str:
    return f"{Decimal(str(valor)) * 100:.0f} %"


def fecha_larga(dia: date) -> str:
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def fecha_corta(dia: date) -> str:
    return dia.strftime("%d/%m/%Y")


class NumeroInvalido(ValueError):
    """El texto no es un número. El mensaje va dirigido al usuario."""


def a_numero(texto: str) -> Decimal:
    """Interpreta un número escrito a la colombiana.

    Aquí se escribe `12.000` para doce mil y `0,05` para cinco centésimas, así que
    hay que desambiguar el punto:

    - Si hay coma, la coma es el decimal y los puntos son miles: `12.500,50`.
    - Si hay dos o más puntos, todos son de miles: `1.234.567`.
    - Si hay un solo punto seguido de exactamente tres cifras, es de miles: `12.000`.
      Nadie escribe un precio con tres decimales, pero todo el mundo escribe miles así.
    - En cualquier otro caso el punto es decimal: `1.20`, `0.5`.
    """
    original = (texto or "").strip()
    limpio = original.replace(" ", "")
    if not limpio:
        raise NumeroInvalido("Está vacío.")

    if "," in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    elif limpio.count(".") >= 2:
        limpio = limpio.replace(".", "")
    elif limpio.count(".") == 1:
        entero, decimales = limpio.split(".")
        if len(decimales) == 3 and decimales.isdigit():
            limpio = entero + decimales

    try:
        return Decimal(limpio)
    except Exception as error:
        raise NumeroInvalido(f"«{original}» no es un número.") from error
