"""La orden de taller no puede llevar precios. Aquí se comprueba de verdad."""

from __future__ import annotations

from dataclasses import fields
from decimal import Decimal

from vidrieria.core.documentos import (
    MaterialTaller,
    PiezaTaller,
    orden_de_taller,
    pieza_de_taller,
    resumen_de_materiales,
)


class MaterialFalso:
    """Como lo que sale de la base: con plata incluida."""

    def __init__(self, nombre, unidad, cantidad, precio, costo):
        self.material_nombre = nombre
        self.unidad = unidad
        self.cantidad_total = Decimal(cantidad)
        self.nota = None
        self.precio_unitario = Decimal(precio)
        self.costo = Decimal(costo)


class ItemFalso:
    def __init__(self, materiales, descripcion="Ventana corrediza"):
        self.descripcion = descripcion
        self.ancho = Decimal("1.20")
        self.alto = Decimal("1.50")
        self.cantidad = Decimal("2")
        self.variables = {"naves": "2"}
        self.materiales = materiales
        self.total = Decimal("444036.60")
        self.costo_materiales = Decimal("276400.00")


def item_de_ejemplo():
    return ItemFalso(
        [
            MaterialFalso("Perfil marco", "ML", "11.88", "12000", "142560"),
            MaterialFalso("Vidrio 4 mm", "M2", "3.78", "28000", "105840"),
        ]
    )


def test_la_pieza_de_taller_lleva_medidas_y_materiales():
    pieza = pieza_de_taller(item_de_ejemplo())
    assert pieza.descripcion == "Ventana corrediza"
    assert pieza.medidas == "1.20 × 1.50 m"
    assert pieza.variables == {"naves": "2"}
    assert [m.material for m in pieza.materiales] == ["Perfil marco", "Vidrio 4 mm"]


def test_ningun_campo_del_taller_tiene_que_ver_con_plata():
    prohibidos = ("precio", "costo", "total", "utilidad", "margen", "iva")
    for clase in (PiezaTaller, MaterialTaller):
        for campo in fields(clase):
            assert not any(palabra in campo.name for palabra in prohibidos), campo.name


def test_los_valores_de_la_pieza_no_contienen_los_importes():
    """Aunque alguien agregue un campo, los números de plata no deben aparecer."""
    pieza = pieza_de_taller(item_de_ejemplo())
    texto = repr(pieza)
    for importe in ("444036.60", "276400.00", "12000", "142560"):
        assert importe not in texto


def test_el_resumen_suma_el_mismo_material_entre_piezas():
    piezas = orden_de_taller([item_de_ejemplo(), item_de_ejemplo()])
    resumen = {m.material: m.cantidad for m in resumen_de_materiales(piezas)}
    assert resumen["Perfil marco"] == Decimal("23.76")
    assert resumen["Vidrio 4 mm"] == Decimal("7.56")


def test_el_resumen_sale_ordenado():
    piezas = orden_de_taller([item_de_ejemplo()])
    nombres = [m.material for m in resumen_de_materiales(piezas)]
    assert nombres == sorted(nombres)
