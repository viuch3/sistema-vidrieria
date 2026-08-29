"""Revisión estática del propio código, sin ejecutarlo.

No hay forma de correr la interfaz dentro de las pruebas, así que al menos se
comprueba que no llame a funciones que no existen: un `cotizaciones.tablerо()` mal
escrito no aparecería hasta que alguien abriera esa pestaña en plena demostración.

También marca importaciones sin usar, que es lo que haría fallar a `ruff check`.
Las que están por efecto secundario se anotan con `# noqa: F401` y no se cuentan.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PAQUETE = RAIZ / "src" / "vidrieria"
CARPETAS = (PAQUETE, RAIZ / "tests", RAIZ / "scripts")


def _dotted(archivo: Path) -> str:
    partes = list(archivo.relative_to(RAIZ / "src").with_suffix("").parts)
    if partes[-1] == "__init__":
        partes.pop()
    return ".".join(partes)


def _nombres_publicos(arbol: ast.Module) -> set[str]:
    """Lo que otro módulo puede importar o llamar de este.

    Se entra en los `try` y los `if` del nivel superior: un nombre definido dentro de
    un `try/except ImportError` es tan público como cualquier otro.
    """
    nombres: set[str] = set()

    def recorrer(cuerpo: list[ast.stmt]) -> None:
        for nodo in cuerpo:
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nombres.add(nodo.name)
            elif isinstance(nodo, ast.Assign):
                nombres.update(t.id for t in nodo.targets if isinstance(t, ast.Name))
            elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
                nombres.add(nodo.target.id)
            elif isinstance(nodo, ast.Import):
                nombres.update((a.asname or a.name).split(".")[0] for a in nodo.names)
            elif isinstance(nodo, ast.ImportFrom):
                nombres.update(a.asname or a.name for a in nodo.names)
            elif isinstance(nodo, ast.Try):
                recorrer(nodo.body)
                for manejador in nodo.handlers:
                    recorrer(manejador.body)
                recorrer(nodo.orelse)
            elif isinstance(nodo, ast.If):
                recorrer(nodo.body)
                recorrer(nodo.orelse)

    recorrer(arbol.body)
    return nombres


def _archivos() -> list[Path]:
    return sorted(
        archivo for carpeta in CARPETAS for archivo in carpeta.rglob("*.py")
    )


def _modulos() -> dict[str, set[str]]:
    return {
        _dotted(archivo): _nombres_publicos(ast.parse(archivo.read_text()))
        for archivo in PAQUETE.rglob("*.py")
    }


def test_no_se_llama_a_funciones_que_no_existen():
    """Cada `modulo.funcion()` de nuestros propios módulos tiene que existir."""
    modulos = _modulos()
    fallos: list[str] = []

    for archivo in _archivos():
        arbol = ast.parse(archivo.read_text())
        alias: dict[str, str] = {}

        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.module:
                for importado in nodo.names:
                    completo = f"{nodo.module}.{importado.name}"
                    if completo in modulos:
                        alias[importado.asname or importado.name] = completo
                    elif nodo.module in modulos and importado.name not in modulos[nodo.module]:
                        fallos.append(
                            f"{archivo.name}:{nodo.lineno} «{importado.name}» no existe "
                            f"en {nodo.module}"
                        )

        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Attribute) and isinstance(nodo.value, ast.Name):
                modulo = alias.get(nodo.value.id)
                if modulo and not nodo.attr.startswith("__") and nodo.attr not in modulos[modulo]:
                    fallos.append(
                            f"{archivo.name}:{nodo.lineno} {nodo.value.id}.{nodo.attr} "
                        f"no existe en {modulo}"
                    )

    assert not fallos, "\n".join(fallos)


def test_no_quedan_importaciones_sin_usar():
    fallos: list[str] = []

    for archivo in _archivos():
        texto = archivo.read_text()
        lineas = texto.splitlines()
        arbol = ast.parse(texto)

        for nodo in ast.walk(arbol):
            if not isinstance(nodo, (ast.Import, ast.ImportFrom)):
                continue
            if "noqa" in lineas[nodo.lineno - 1]:
                continue
            for importado in nodo.names:
                local = (importado.asname or importado.name).split(".")[0]
                if local == "annotations":
                    continue
                usos = sum(
                    1
                    for hijo in ast.walk(arbol)
                    if (isinstance(hijo, ast.Name) and hijo.id == local)
                    or (
                        isinstance(hijo, ast.Attribute)
                        and isinstance(hijo.value, ast.Name)
                        and hijo.value.id == local
                    )
                )
                if usos == 0 and f'"{local}"' not in texto and f"'{local}'" not in texto:
                    fallos.append(f"{archivo.name}:{nodo.lineno} importación sin usar «{local}»")

    assert not fallos, "\n".join(fallos)


def test_la_interfaz_no_importa_la_base_de_datos_directamente():
    """La UI habla con `services`, no con las tablas.

    Lo único que puede importar de `db` es `session`, que es de donde salen las
    transacciones. Los tipos del negocio están en `core.tipos`.
    """
    fallos: list[str] = []
    for archivo in (PAQUETE / "ui").rglob("*.py"):
        for nodo in ast.walk(ast.parse(archivo.read_text())):
            if (
                isinstance(nodo, ast.ImportFrom)
                and (nodo.module or "").startswith("vidrieria.db")
                and nodo.module != "vidrieria.db.session"
            ):
                fallos.append(f"{archivo.name}:{nodo.lineno} importa {nodo.module}")
    assert not fallos, "\n".join(fallos)


def test_el_motor_de_calculo_no_depende_de_nada():
    """core/ no puede importar db, ui ni reports. Es lo que lo hace probable."""
    fallos: list[str] = []
    prohibidos = ("vidrieria.db", "vidrieria.ui", "vidrieria.reports", "vidrieria.services")
    for archivo in (PAQUETE / "core").rglob("*.py"):
        for nodo in ast.walk(ast.parse(archivo.read_text())):
            modulo = getattr(nodo, "module", None) if isinstance(nodo, ast.ImportFrom) else None
            if modulo and modulo.startswith(prohibidos):
                fallos.append(f"{archivo.name}:{nodo.lineno} importa {modulo}")
    assert not fallos, "\n".join(fallos)
