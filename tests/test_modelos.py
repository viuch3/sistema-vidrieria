"""El modelo de datos es el contrato del que dependen todas las capas de arriba.

Estas pruebas no tocan la base: verifican el mapeo, que es donde se rompen las
decisiones de docs/decisiones.md sin que nadie se dé cuenta.
"""

from __future__ import annotations

from sqlalchemy import Float, Numeric

from vidrieria.db import modelos  # noqa: F401  registra las tablas
from vidrieria.db.base import Base


def test_estan_las_tablas_de_maestros():
    assert set(Base.metadata.tables) == {
        "parametro",
        "material",
        "producto",
        "producto_variable",
        "receta_linea",
    }


def test_ninguna_columna_usa_float():
    """Punto 4 de decisiones: el dinero jamás en coma flotante."""
    flotantes = [
        f"{tabla.name}.{columna.name}"
        for tabla in Base.metadata.tables.values()
        for columna in tabla.columns
        if isinstance(columna.type, Float)
    ]
    assert flotantes == []


def test_el_precio_tiene_dos_decimales():
    precio = Base.metadata.tables["material"].columns["precio_unitario"].type
    assert isinstance(precio, Numeric)
    assert (precio.precision, precio.scale) == (14, 2)


def test_borrar_un_producto_arrastra_sus_variables_y_su_receta():
    for tabla in ("producto_variable", "receta_linea"):
        clave = next(iter(Base.metadata.tables[tabla].c.producto_id.foreign_keys))
        assert clave.ondelete == "CASCADE", tabla


def test_no_se_puede_borrar_un_material_usado_en_una_receta():
    """Punto 5 de decisiones: los materiales se desactivan, no se borran."""
    clave = next(iter(Base.metadata.tables["receta_linea"].c.material_id.foreign_keys))
    assert clave.ondelete == "RESTRICT"


def test_una_variable_no_se_repite_dentro_del_mismo_producto():
    nombres = {r.name for r in Base.metadata.tables["producto_variable"].constraints}
    assert "variable_unica_por_producto" in nombres
