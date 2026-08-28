"""El modelo de datos es el contrato del que dependen todas las capas de arriba.

Estas pruebas no tocan la base: verifican el mapeo, que es donde se rompen las
decisiones de docs/decisiones.md sin que nadie se dé cuenta.
"""

from __future__ import annotations

from sqlalchemy import Float, Numeric

from vidrieria.db import modelos  # noqa: F401  registra las tablas
from vidrieria.db.base import Base


def test_estan_las_tablas_de_maestros():
    assert {
        "parametro",
        "material",
        "producto",
        "producto_variable",
        "receta_linea",
    } <= set(Base.metadata.tables)


def test_estan_las_tablas_comerciales():
    assert {
        "cliente",
        "cotizacion",
        "cotizacion_item",
        "item_material",
        "pago",
    } <= set(Base.metadata.tables)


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


def test_la_migracion_no_prefija_los_check_a_mano():
    """La convención del metadata ya antepone 'ck_<tabla>_' a cada CHECK.

    Escribirlo también en la migración genera 'ck_material_ck_material_…' y
    'alembic check' reporta la diferencia. Esta prueba evita repetir ese error.
    """
    from pathlib import Path

    migraciones = Path(__file__).resolve().parents[1] / "src/vidrieria/db/migrations/versions"
    for archivo in migraciones.glob("*.py"):
        assert 'name="ck_' not in archivo.read_text(), archivo.name


def test_material_declara_sus_check_en_el_modelo():
    """El modelo y la migración tienen que declarar las mismas restricciones.

    Si solo las crea la migración, la base queda con un CHECK que las clases no
    conocen y 'alembic check' lo reporta como sobrante en cada corrida.
    """
    from sqlalchemy import CheckConstraint

    nombres = {
        str(restriccion.name)
        for restriccion in Base.metadata.tables["material"].constraints
        if isinstance(restriccion, CheckConstraint)
    }
    for esperado in ("tipo_material", "unidad_medida", "precio_no_negativo"):
        assert any(nombre.endswith(esperado) for nombre in nombres), (esperado, nombres)
