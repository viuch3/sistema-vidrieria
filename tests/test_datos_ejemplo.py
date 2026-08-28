"""Las recetas de ejemplo tienen que ser válidas.

Son lo primero que el vidriero va a ver en la demostración. Una fórmula rota ahí se
descubriría delante de él, así que se revisan sin tocar la base: se lee el archivo,
se sacan las fórmulas y se pasan por el mismo evaluador que usa el sistema.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

from vidrieria.core.formulas import evaluar, validar

ARCHIVO = Path(__file__).resolve().parents[1] / "scripts/datos_ejemplo.py"
MEDIDAS = {"ancho": Decimal("1.20"), "alto": Decimal("1.50")}


def _productos() -> list[dict]:
    """Lee la constante PRODUCTOS del archivo sin importarlo (no hay base aquí)."""
    arbol = ast.parse(ARCHIVO.read_text())
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and getattr(nodo.targets[0], "id", "") == "PRODUCTOS":
            productos = []
            for elemento in nodo.value.elts:
                pares = zip(elemento.keys, elemento.values, strict=True)
                datos = {clave.value: valor for clave, valor in pares}
                productos.append(
                    {
                        "nombre": datos["nombre"].value,
                        "variables": [v.args[0].value for v in datos["variables"].elts],
                        "receta": [
                            (linea.elts[0].value, linea.elts[1].value)
                            for linea in datos["receta"].elts
                        ],
                    }
                )
            return productos
    raise AssertionError("No encontré PRODUCTOS en scripts/datos_ejemplo.py")


def test_todas_las_formulas_de_ejemplo_son_validas():
    for producto in _productos():
        for material, formula in producto["receta"]:
            validar(formula, producto["variables"])  # lanza si algo está mal
            assert material


def test_todas_las_formulas_de_ejemplo_dan_un_numero_positivo():
    for producto in _productos():
        valores = dict(MEDIDAS) | {nombre: Decimal("2") for nombre in producto["variables"]}
        for material, formula in producto["receta"]:
            resultado = evaluar(formula, valores)
            assert resultado > 0, f"{producto['nombre']} / {material}: {formula} = {resultado}"


def test_los_materiales_de_las_recetas_existen_en_la_lista():
    arbol = ast.parse(ARCHIVO.read_text())
    materiales = set()
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and getattr(nodo.targets[0], "id", "") == "MATERIALES":
            materiales = {elemento.elts[0].value for elemento in nodo.value.elts}

    for producto in _productos():
        for material, _ in producto["receta"]:
            assert material in materiales, f"«{material}» no está en MATERIALES"
