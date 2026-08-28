"""Que las migraciones y los modelos digan lo mismo.

Dos veces ya se coló una diferencia entre lo que crea la migración y lo que declaran
las clases, y las dos se descubrieron corriendo 'alembic check' contra una base real.
Estas pruebas lo detectan antes, sin base de datos: leen los archivos y comparan.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MIGRACIONES = RAIZ / "src/vidrieria/db/migrations/versions"
MODELOS = RAIZ / "src/vidrieria/db/modelos.py"


def _nombre_de_llamada(nodo: ast.Call) -> str:
    if isinstance(nodo.func, ast.Attribute):
        return nodo.func.attr
    if isinstance(nodo.func, ast.Name):
        return nodo.func.id
    return ""


def _checks(texto: str) -> set[str]:
    """Nombres de los CHECK declarados en un archivo."""
    nombres: set[str] = set()
    for nodo in ast.walk(ast.parse(texto)):
        if not isinstance(nodo, ast.Call):
            continue
        llamada = _nombre_de_llamada(nodo)
        if llamada == "CheckConstraint":
            for clave in nodo.keywords:
                if clave.arg == "name" and isinstance(clave.value, ast.Constant):
                    nombres.add(clave.value.value)
        elif (
            llamada == "_check_enum"
            and len(nodo.args) == 3
            and isinstance(nodo.args[2], ast.Constant)
        ):
            nombres.add(nodo.args[2].value)
    return nombres


def _texto_migraciones() -> str:
    return "\n".join(archivo.read_text() for archivo in sorted(MIGRACIONES.glob("*.py")))


def test_los_check_de_las_migraciones_estan_en_los_modelos():
    faltantes = _checks(_texto_migraciones()) - _checks(MODELOS.read_text())
    assert not faltantes, f"La base tendría CHECK que los modelos no conocen: {faltantes}"


def test_los_check_de_los_modelos_estan_en_las_migraciones():
    faltantes = _checks(MODELOS.read_text()) - _checks(_texto_migraciones())
    assert not faltantes, f"Los modelos declaran CHECK que ninguna migración crea: {faltantes}"


def test_ningun_check_lleva_el_prefijo_a_mano():
    """La convención del metadata ya antepone 'ck_<tabla>_'."""
    for nombre in _checks(_texto_migraciones()) | _checks(MODELOS.read_text()):
        assert not nombre.startswith("ck_"), nombre


def test_ninguna_migracion_reusa_objetos_column():
    """Un Column pertenece a una sola tabla.

    Guardar columnas comunes en una constante de módulo y repartirlas entre tablas
    falla con "already assigned to Table" al aplicar la migración.
    """
    for archivo in MIGRACIONES.glob("*.py"):
        arbol = ast.parse(archivo.read_text())
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.Assign):
                continue
            if not isinstance(nodo.value, (ast.Tuple, ast.List)):
                continue
            hay_columnas = any(
                isinstance(elemento, ast.Call) and _nombre_de_llamada(elemento) == "Column"
                for elemento in nodo.value.elts
            )
            assert not hay_columnas, (
                f"{archivo.name}: columnas guardadas en una constante; usa una función "
                "que las cree nuevas en cada tabla."
            )


def test_las_migraciones_forman_una_cadena_sin_huecos():
    revisiones = {}
    for archivo in MIGRACIONES.glob("*.py"):
        arbol = ast.parse(archivo.read_text())
        datos = {}
        for nodo in ast.walk(arbol):
            if (
                isinstance(nodo, ast.AnnAssign)
                and isinstance(nodo.target, ast.Name)
                and nodo.target.id in ("revision", "down_revision")
                and isinstance(nodo.value, ast.Constant)
            ):
                datos[nodo.target.id] = nodo.value.value
        revisiones[datos["revision"]] = datos["down_revision"]

    raices = [rev for rev, padre in revisiones.items() if padre is None]
    assert len(raices) == 1, f"Debe haber una sola migración inicial: {raices}"

    for revision, padre in revisiones.items():
        assert padre is None or padre in revisiones, f"{revision} apunta a {padre}, que no existe"

    hijos = [padre for padre in revisiones.values() if padre is not None]
    assert len(hijos) == len(set(hijos)), "Dos migraciones con el mismo padre: historia ramificada"
