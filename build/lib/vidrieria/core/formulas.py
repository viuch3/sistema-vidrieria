"""Evaluador de las fórmulas que escribe el vidriero.

Una receta dice cuánto material consume un producto con una expresión como
`2 * (ancho + alto)`. Ese texto llega desde una pantalla del programa, así que
evaluarlo con `eval()` sería dejar que cualquiera ejecute lo que quiera en el
computador del taller. Aquí se interpreta a mano, permitiendo solo aritmética.

Qué se puede escribir:

    números                 1, 2.5, 0.19
    variables               ancho, alto + las que declare el producto (naves, etc.)
    operadores              + - * / % ( )  y potencia con exponente entero pequeño
    funciones               redondear(x, decimales=0), techo(x), piso(x),
                            minimo(a, b, ...), maximo(a, b, ...)

Qué no, a propósito: llamadas a otras funciones, atributos, comparaciones,
condicionales, importaciones, asignaciones. Si una regla del taller necesita un
"si...", no se agranda este evaluador: se modela como un tipo de receta distinto.
Ver docs/decisiones.md, punto 6.

Todo se calcula con `Decimal`, nunca con float. Ver punto 4.
"""

from __future__ import annotations

import ast
import keyword
import math
from collections.abc import Iterable, Mapping
from decimal import ROUND_HALF_UP, Decimal, DivisionByZero, InvalidOperation

LARGO_MAXIMO = 200
EXPONENTE_MAXIMO = 4

#: Variables que existen en cualquier producto, sin necesidad de declararlas.
#:
#: `cantidad` NO está aquí a propósito. Las fórmulas describen **una unidad** del
#: producto y el motor de precios multiplica por la cantidad cotizada. Si `cantidad`
#: fuera una variable, escribir "2 * (ancho + alto) * cantidad" haría que el consumo
#: se contara dos veces, y ese error es invisible hasta que llega la factura.
VARIABLES_BASE: tuple[str, ...] = ("ancho", "alto")


class FormulaInvalida(ValueError):
    """La fórmula no se puede usar. El mensaje va dirigido al vidriero, no al programador."""


def _redondear(valor: Decimal, decimales: Decimal = Decimal(0)) -> Decimal:
    """Redondea como redondea una persona: 0.5 sube."""
    return valor.quantize(Decimal(1).scaleb(-int(decimales)), rounding=ROUND_HALF_UP)


def _techo(valor: Decimal) -> Decimal:
    """Sube al entero siguiente. Útil para cosas que se compran enteras."""
    return Decimal(math.ceil(valor))


def _piso(valor: Decimal) -> Decimal:
    """Baja al entero anterior."""
    return Decimal(math.floor(valor))


# nombre -> (función, mínimo de argumentos, máximo de argumentos o None si es libre)
FUNCIONES: dict[str, tuple] = {
    "redondear": (_redondear, 1, 2),
    "techo": (_techo, 1, 1),
    "piso": (_piso, 1, 1),
    "minimo": (min, 2, None),
    "maximo": (max, 2, None),
}


def _sumar(a: Decimal, b: Decimal) -> Decimal:
    return a + b


def _restar(a: Decimal, b: Decimal) -> Decimal:
    return a - b


def _multiplicar(a: Decimal, b: Decimal) -> Decimal:
    return a * b


def _dividir(a: Decimal, b: Decimal) -> Decimal:
    if b == 0:
        raise FormulaInvalida("La fórmula divide por cero.")
    return a / b


def _resto(a: Decimal, b: Decimal) -> Decimal:
    if b == 0:
        raise FormulaInvalida("La fórmula divide por cero.")
    return a % b


def _potencia(a: Decimal, b: Decimal) -> Decimal:
    if b != b.to_integral_value() or not (0 <= b <= EXPONENTE_MAXIMO):
        raise FormulaInvalida(
            f"La potencia solo admite exponentes entre 0 y {EXPONENTE_MAXIMO}."
        )
    return a ** int(b)


OPERADORES = {
    ast.Add: _sumar,
    ast.Sub: _restar,
    ast.Mult: _multiplicar,
    ast.Div: _dividir,
    ast.Mod: _resto,
    ast.Pow: _potencia,
}


def _analizar(formula: str) -> ast.Expression:
    """Convierte el texto en árbol, con errores entendibles."""
    if not formula or not formula.strip():
        raise FormulaInvalida("La fórmula está vacía.")
    if len(formula) > LARGO_MAXIMO:
        raise FormulaInvalida(f"La fórmula no puede pasar de {LARGO_MAXIMO} caracteres.")
    try:
        return ast.parse(formula, mode="eval")
    except SyntaxError as error:
        raise FormulaInvalida(f"La fórmula está mal escrita: {error.msg}.") from error


def _evaluar_nodo(nodo: ast.AST, valores: Mapping[str, Decimal]) -> Decimal:
    if isinstance(nodo, ast.Expression):
        return _evaluar_nodo(nodo.body, valores)

    if isinstance(nodo, ast.Constant):
        if isinstance(nodo.value, bool) or not isinstance(nodo.value, (int, float)):
            raise FormulaInvalida(f"«{nodo.value!r}» no es un número.")
        return Decimal(str(nodo.value))

    if isinstance(nodo, ast.Name):
        if nodo.id not in valores:
            disponibles = ", ".join(sorted(valores)) or "ninguna"
            raise FormulaInvalida(
                f"«{nodo.id}» no es una medida de este producto. Disponibles: {disponibles}."
            )
        return Decimal(valores[nodo.id])

    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.UAdd, ast.USub)):
        valor = _evaluar_nodo(nodo.operand, valores)
        return -valor if isinstance(nodo.op, ast.USub) else valor

    if isinstance(nodo, ast.BinOp):
        operacion = OPERADORES.get(type(nodo.op))
        if operacion is None:
            raise FormulaInvalida(f"El operador «{type(nodo.op).__name__}» no está permitido.")
        try:
            return operacion(
                _evaluar_nodo(nodo.left, valores), _evaluar_nodo(nodo.right, valores)
            )
        except (DivisionByZero, InvalidOperation) as error:
            raise FormulaInvalida("La fórmula no da un número válido.") from error

    if isinstance(nodo, ast.Call):
        return _evaluar_llamada(nodo, valores)

    raise FormulaInvalida(
        "La fórmula usa algo que no está permitido: solo números, medidas, "
        "operaciones aritméticas y las funciones " + ", ".join(sorted(FUNCIONES)) + "."
    )


def _evaluar_llamada(nodo: ast.Call, valores: Mapping[str, Decimal]) -> Decimal:
    if not isinstance(nodo.func, ast.Name):
        raise FormulaInvalida("Solo se pueden usar las funciones por su nombre.")
    if nodo.keywords:
        raise FormulaInvalida("Las funciones no reciben argumentos con nombre.")

    definicion = FUNCIONES.get(nodo.func.id)
    if definicion is None:
        raise FormulaInvalida(
            f"«{nodo.func.id}» no es una función disponible. "
            f"Están: {', '.join(sorted(FUNCIONES))}."
        )

    funcion, minimo, maximo = definicion
    argumentos = [_evaluar_nodo(argumento, valores) for argumento in nodo.args]
    if len(argumentos) < minimo or (maximo is not None and len(argumentos) > maximo):
        esperado = f"{minimo}" if maximo == minimo else f"entre {minimo} y {maximo or 'varios'}"
        raise FormulaInvalida(
            f"«{nodo.func.id}» espera {esperado} argumentos y recibió {len(argumentos)}."
        )
    return funcion(*argumentos)


def variables_usadas(formula: str) -> set[str]:
    """Nombres que aparecen en la fórmula. Sirve para avisar en la pantalla de recetas."""
    arbol = _analizar(formula)
    return {
        nodo.id
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.Name) and nodo.id not in FUNCIONES
    }


def validar(formula: str, variables: Iterable[str] = ()) -> None:
    """Revisa la fórmula al guardarla, sin necesidad de medidas reales.

    Lanza `FormulaInvalida` con un mensaje para mostrar en pantalla. Una receta rota
    no debe poder guardarse: así nunca llega al mostrador.
    """
    permitidas = set(VARIABLES_BASE) | set(variables)
    desconocidas = variables_usadas(formula) - permitidas
    if desconocidas:
        disponibles = ", ".join(sorted(permitidas))
        raise FormulaInvalida(
            f"«{sorted(desconocidas)[0]}» no es una medida de este producto. "
            f"Disponibles: {disponibles}."
        )
    # Se evalúa con unos donde no importa el valor, para detectar operadores y
    # funciones prohibidas sin depender de una cotización real.
    _evaluar_nodo(_analizar(formula), {nombre: Decimal(1) for nombre in permitidas})


def evaluar(formula: str, valores: Mapping[str, Decimal | int | str]) -> Decimal:
    """Calcula la fórmula con medidas concretas.

    `valores` debe traer al menos ancho y alto, más las variables que el producto
    declare. El resultado es el consumo de **una** unidad.
    """
    convertidos = {nombre: Decimal(str(valor)) for nombre, valor in valores.items()}
    return _evaluar_nodo(_analizar(formula), convertidos)


#: Nombres que no puede tomar una variable de producto.
RESERVADAS: frozenset[str] = frozenset(VARIABLES_BASE) | frozenset(FUNCIONES) | {"cantidad"}


def validar_nombre_variable(nombre: str) -> str:
    """Revisa el nombre de una variable de producto antes de guardarla.

    Tiene que poder escribirse dentro de una fórmula, así que debe ser un
    identificador válido y no chocar con algo que ya significa otra cosa.
    """
    nombre = nombre.strip()
    if not nombre:
        raise FormulaInvalida("La variable necesita un nombre.")
    if not nombre.isidentifier() or keyword.iskeyword(nombre):
        raise FormulaInvalida(
            f"«{nombre}» no sirve como nombre: usa letras, números y guion bajo, "
            "sin empezar por número ni dejar espacios."
        )
    if nombre in RESERVADAS:
        raise FormulaInvalida(
            f"«{nombre}» ya está tomado por el sistema. Reservados: "
            f"{', '.join(sorted(RESERVADAS))}."
        )
    return nombre
