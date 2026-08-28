"""Parámetros del negocio: los números que el vidriero ajusta sin tocar código.

Se guardan como texto en una sola tabla y se interpretan al leerlos. La lista de
abajo no es "la configuración del sistema": es lo que el taller decide, y cada valor
inicial está para ser corregido en la demo, no para quedarse.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from vidrieria.core.precios import Parametros
from vidrieria.db.modelos import Parametro

#: clave -> (valor inicial, para qué sirve)
POR_DEFECTO: dict[str, tuple[str, str]] = {
    "margen_pct": ("0.35", "Porcentaje que se suma al costo para llegar al precio de venta"),
    "iva_pct": ("0.19", "IVA de las cotizaciones. Poner 0 para no cobrarlo"),
    "desperdicio_pct": ("0.10", "Desperdicio general, cuando el material no define el suyo"),
    "anticipo_pct": ("0.50", "Anticipo mínimo para mandar un trabajo a producción"),
    "vigencia_dias": ("15", "Días que vale una cotización"),
    "negocio_nombre": ("Mi Vidriería", "Nombre que encabeza los documentos"),
    "negocio_nit": ("", "NIT o cédula"),
    "negocio_telefono": ("", "Teléfono de contacto"),
    "negocio_direccion": ("", "Dirección del taller"),
    "condiciones": (
        "Precios sujetos a cambio sin previo aviso. "
        "Se requiere anticipo para iniciar la fabricación.",
        "Texto que va al pie de la cotización",
    ),
}

PORCENTAJES = ("margen_pct", "iva_pct", "desperdicio_pct", "anticipo_pct")
ENTEROS = ("vigencia_dias",)


class ParametroInvalido(ValueError):
    """El valor no sirve. El mensaje va dirigido al usuario."""


def asegurar(sesion: Session) -> None:
    """Crea los parámetros que falten. Se llama al arrancar la aplicación."""
    existentes = set(sesion.scalars(select(Parametro.clave)))
    for clave, (valor, descripcion) in POR_DEFECTO.items():
        if clave not in existentes:
            sesion.add(Parametro(clave=clave, valor=valor, descripcion=descripcion))
    sesion.flush()


def leer_todos(sesion: Session) -> dict[str, str]:
    guardados = {p.clave: p.valor for p in sesion.scalars(select(Parametro))}
    completos = {clave: valor for clave, (valor, _) in POR_DEFECTO.items()}
    return completos | guardados


def leer(sesion: Session, clave: str) -> str:
    return leer_todos(sesion).get(clave, POR_DEFECTO.get(clave, ("", ""))[0])


def _a_decimal(clave: str, valor: str) -> Decimal:
    try:
        return Decimal(str(valor).strip().replace(",", "."))
    except (InvalidOperation, ValueError) as error:
        raise ParametroInvalido(f"«{clave}» tiene que ser un número: {valor!r}.") from error


def leer_decimal(sesion: Session, clave: str) -> Decimal:
    return _a_decimal(clave, leer(sesion, clave))


def leer_entero(sesion: Session, clave: str) -> int:
    return int(leer_decimal(sesion, clave))


def guardar(sesion: Session, clave: str, valor: str) -> None:
    """Guarda un parámetro validándolo primero."""
    valor = str(valor).strip()

    if clave in PORCENTAJES:
        numero = _a_decimal(clave, valor)
        if not (Decimal("0") <= numero <= Decimal("5")):
            raise ParametroInvalido(
                f"«{clave}» se escribe como fracción: 0.19 es 19 %. "
                "Tiene que estar entre 0 y 5."
            )
        valor = str(numero)
    elif clave in ENTEROS:
        numero = _a_decimal(clave, valor)
        if numero != numero.to_integral_value() or numero <= 0:
            raise ParametroInvalido(f"«{clave}» tiene que ser un número entero mayor que cero.")
        valor = str(int(numero))

    fila = sesion.scalar(select(Parametro).where(Parametro.clave == clave))
    if fila is None:
        fila = Parametro(clave=clave, valor=valor, descripcion=POR_DEFECTO.get(clave, ("", ""))[1])
        sesion.add(fila)
    else:
        fila.valor = valor
    sesion.flush()


def parametros_de_calculo(sesion: Session) -> Parametros:
    """Los tres porcentajes que necesita el motor de precios."""
    return Parametros(
        margen_pct=leer_decimal(sesion, "margen_pct"),
        iva_pct=leer_decimal(sesion, "iva_pct"),
        desperdicio_pct=leer_decimal(sesion, "desperdicio_pct"),
    )
