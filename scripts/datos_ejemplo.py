"""Carga un taller de ejemplo para poder mostrar el sistema funcionando.

Los precios son inventados y están para que el vidriero los corrija en pantalla
durante la demostración: esa corrección es justamente lo que hay que mostrarle.

Uso:
    ./.venv/bin/python scripts/datos_ejemplo.py
    ./.venv/bin/python scripts/datos_ejemplo.py --rehacer   # borra y vuelve a cargar
"""

from __future__ import annotations

import sys
from datetime import date, timedelta

from sqlalchemy import select

from vidrieria.db.modelos import (
    Cliente,
    Cotizacion,
    CotizacionItem,
    Gasto,
    ItemMaterial,
    Material,
    Pago,
    Producto,
    ProductoVariable,
    RecetaLinea,
)
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.services import clientes, cotizaciones, gastos, maestros, parametros
from vidrieria.services.cotizaciones import Renglon
from vidrieria.services.maestros import LineaNueva, VariableNueva

MATERIALES = [
    # (nombre, tipo, unidad, precio, desperdicio propio)
    ("Perfil marco 3831", "PERFIL", "ML", "12000", None),
    ("Perfil hoja 3832", "PERFIL", "ML", "10500", None),
    ("Perfil riel superior", "PERFIL", "ML", "9800", None),
    ("Vidrio crudo 4 mm", "VIDRIO", "M2", "28000", "0.05"),
    ("Vidrio templado 8 mm", "VIDRIO", "M2", "95000", "0.03"),
    ("Felpa", "INSUMO", "ML", "900", None),
    ("Empaque de vinilo", "INSUMO", "ML", "1200", None),
    ("Silicona (cartucho)", "INSUMO", "UNIDAD", "14000", "0"),
    ("Rodamiento", "ACCESORIO", "UNIDAD", "3500", "0"),
    ("Cerradura de ventana", "ACCESORIO", "UNIDAD", "18000", "0"),
    ("Brazo proyectante", "ACCESORIO", "UNIDAD", "22000", "0"),
    ("Herraje para división de baño", "ACCESORIO", "UNIDAD", "85000", "0"),
    ("Mano de obra e instalación", "INSUMO", "M2", "35000", "0"),
]

PRODUCTOS = [
    {
        "nombre": "Ventana corrediza",
        "descripcion": "Marco, hojas corredizas y vidrio crudo.",
        "variables": [VariableNueva("naves", "Número de naves", 2, minimo=1, maximo=6)],
        "receta": [
            ("Perfil marco 3831", "2 * (ancho + alto)", "Marco perimetral"),
            ("Perfil hoja 3832", "naves * 2 * (ancho / naves + alto)", "Hojas"),
            ("Perfil riel superior", "ancho", None),
            ("Vidrio crudo 4 mm", "ancho * alto", None),
            ("Felpa", "2 * alto * naves", None),
            ("Empaque de vinilo", "2 * (ancho + alto)", None),
            ("Rodamiento", "2 * naves", None),
            ("Silicona (cartucho)", "techo((ancho + alto) / 6)", "Rinde 6 m por cartucho"),
            ("Mano de obra e instalación", "ancho * alto", None),
        ],
    },
    {
        "nombre": "Ventana proyectante",
        "descripcion": "Hoja que abre hacia afuera con brazos proyectantes.",
        "variables": [],
        "receta": [
            ("Perfil marco 3831", "2 * (ancho + alto)", "Marco"),
            ("Perfil hoja 3832", "2 * (ancho + alto)", "Hoja"),
            ("Vidrio crudo 4 mm", "ancho * alto", None),
            ("Empaque de vinilo", "2 * (ancho + alto)", None),
            ("Brazo proyectante", "2", "Un par por hoja"),
            ("Cerradura de ventana", "1", None),
            ("Silicona (cartucho)", "techo((ancho + alto) / 6)", None),
            ("Mano de obra e instalación", "ancho * alto", None),
        ],
    },
    {
        "nombre": "División de baño en templado",
        "descripcion": "Vidrio templado de 8 mm con herrajes. Casi sin aluminio.",
        "variables": [],
        "receta": [
            # maximo(...) es el metro cuadrado mínimo facturable.
            ("Vidrio templado 8 mm", "maximo(ancho * alto, 0.5)", "Mínimo 0,5 m²"),
            ("Herraje para división de baño", "1", "Juego completo"),
            ("Silicona (cartucho)", "techo((ancho + alto) / 6)", None),
            ("Mano de obra e instalación", "maximo(ancho * alto, 0.5)", None),
        ],
    },
]


def _hay_datos(sesion) -> bool:
    return sesion.scalar(select(Material).limit(1)) is not None


def _borrar_todo(sesion) -> None:
    """Borra en orden inverso a las dependencias."""
    for modelo in (
        Pago, ItemMaterial, CotizacionItem, Cotizacion, Gasto,
        RecetaLinea, ProductoVariable, Producto, Material, Cliente,
    ):
        for fila in sesion.scalars(select(modelo)):
            sesion.delete(fila)
    sesion.flush()


def cargar(rehacer: bool = False) -> None:
    with sesion_de_trabajo() as sesion:
        if _hay_datos(sesion):
            if not rehacer:
                print("Ya hay datos cargados. Usa --rehacer para borrarlos y empezar de nuevo.")
                return
            print("Borrando lo que había…")
            _borrar_todo(sesion)

        parametros.asegurar(sesion)
        parametros.guardar(sesion, "negocio_nombre", "Vidriería y Aluminios del Sur")
        parametros.guardar(sesion, "negocio_telefono", "300 000 0000")
        parametros.guardar(sesion, "negocio_direccion", "Calle 00 # 00-00, Bogotá")

        por_nombre = {
            nombre: maestros.crear_material(
                sesion, nombre, tipo, unidad, precio, desperdicio_pct=desperdicio
            )
            for nombre, tipo, unidad, precio, desperdicio in MATERIALES
        }
        print(f"  {len(por_nombre)} materiales")

        for definicion in PRODUCTOS:
            producto = maestros.crear_producto(
                sesion, definicion["nombre"], descripcion=definicion["descripcion"]
            )
            if definicion["variables"]:
                maestros.definir_variables(sesion, producto, definicion["variables"])
            maestros.definir_receta(
                sesion,
                producto,
                [
                    LineaNueva(por_nombre[material].id, formula, nota)
                    for material, formula, nota in definicion["receta"]
                ],
            )
            print(f"  producto: {producto.nombre} ({len(producto.receta)} materiales)")

        don_luis = clientes.crear(
            sesion, "Luis Fernando Gómez", telefono="300 111 2233",
            direccion="Carrera 10 # 20-30, apto 302",
        )
        clientes.crear(sesion, "Constructora El Roble S.A.S.", telefono="601 555 4433",
                       documento="900123456-1")

        corrediza = sesion.scalar(select(Producto).where(Producto.nombre == "Ventana corrediza"))
        gastados = [
            ("Compra de perfilería", "1850000", "MATERIALES", "Perfil marco 3831", 12),
            ("Lámina de vidrio crudo", "980000", "MATERIALES", "Vidrio crudo 4 mm", 9),
            ("Rodamientos y felpa", "240000", "MATERIALES", None, 6),
            ("Arriendo del local", "1200000", "ARRIENDO", None, 5),
            ("Pago a operario", "800000", "NOMINA", None, 3),
            ("Acarreo de instalación", "90000", "TRANSPORTE", None, 2),
            ("Disco de corte", "65000", "HERRAMIENTA", None, 1),
        ]
        for descripcion, monto, categoria, material, hace_dias in gastados:
            gastos.registrar(
                sesion,
                descripcion,
                monto,
                categoria=categoria,
                fecha=date.today() - timedelta(days=hace_dias),
                material_id=por_nombre[material].id if material else None,
            )
        print(f"  {len(gastados)} gastos de ejemplo")

        cotizacion = cotizaciones.crear(
            sesion,
            don_luis.id,
            [
                Renglon(corrediza.id, "1.20", "1.50", cantidad=2, variables={"naves": 2}),
                Renglon(corrediza.id, "2.40", "1.50", cantidad=1, variables={"naves": 3}),
            ],
            fecha=date.today() - timedelta(days=2),
            direccion_obra="Carrera 10 # 20-30, apto 302",
            notas="Instalación acordada para la próxima semana.",
        )
        print(f"  cotización N.º {cotizacion.numero} por {cotizacion.total}")

    print("Listo. Abre la aplicación con: ./.venv/bin/vidrieria")


if __name__ == "__main__":
    cargar(rehacer="--rehacer" in sys.argv)
