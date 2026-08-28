"""Clientes: alta, edición y búsqueda."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from vidrieria.db.modelos import Cliente


class DatosInvalidos(ValueError):
    """Falta algo o está mal escrito. El mensaje va dirigido al usuario."""


def _limpiar(texto: str | None) -> str | None:
    if texto is None:
        return None
    texto = texto.strip()
    return texto or None


def crear(
    sesion: Session,
    nombre: str,
    *,
    telefono: str | None = None,
    documento: str | None = None,
    correo: str | None = None,
    direccion: str | None = None,
    notas: str | None = None,
) -> Cliente:
    nombre = (nombre or "").strip()
    if not nombre:
        raise DatosInvalidos("El cliente necesita un nombre.")

    cliente = Cliente(
        nombre=nombre,
        telefono=_limpiar(telefono),
        documento=_limpiar(documento),
        correo=_limpiar(correo),
        direccion=_limpiar(direccion),
        notas=_limpiar(notas),
    )
    sesion.add(cliente)
    sesion.flush()
    return cliente


def actualizar(sesion: Session, cliente: Cliente, **campos: str | None) -> Cliente:
    if "nombre" in campos:
        nombre = (campos.pop("nombre") or "").strip()
        if not nombre:
            raise DatosInvalidos("El cliente necesita un nombre.")
        cliente.nombre = nombre

    for campo, valor in campos.items():
        if not hasattr(cliente, campo):
            raise DatosInvalidos(f"«{campo}» no es un dato del cliente.")
        setattr(cliente, campo, _limpiar(valor))

    sesion.flush()
    return cliente


def desactivar(sesion: Session, cliente: Cliente) -> None:
    """Los clientes no se borran: tienen cotizaciones colgando de ellos."""
    cliente.activo = False
    sesion.flush()


def obtener(sesion: Session, cliente_id: int) -> Cliente:
    cliente = sesion.get(Cliente, cliente_id)
    if cliente is None:
        raise DatosInvalidos(f"No existe el cliente {cliente_id}.")
    return cliente


def listar(sesion: Session, *, incluir_inactivos: bool = False) -> Sequence[Cliente]:
    consulta = select(Cliente).order_by(Cliente.nombre)
    if not incluir_inactivos:
        consulta = consulta.where(Cliente.activo.is_(True))
    return list(sesion.scalars(consulta))


def buscar(sesion: Session, texto: str, *, incluir_inactivos: bool = False) -> Sequence[Cliente]:
    """Busca por nombre, teléfono o documento. Sin texto, devuelve todos."""
    texto = (texto or "").strip()
    if not texto:
        return listar(sesion, incluir_inactivos=incluir_inactivos)

    patron = f"%{texto}%"
    consulta = select(Cliente).where(
        Cliente.nombre.ilike(patron)
        | Cliente.telefono.ilike(patron)
        | Cliente.documento.ilike(patron)
    )
    if not incluir_inactivos:
        consulta = consulta.where(Cliente.activo.is_(True))
    return list(sesion.scalars(consulta.order_by(Cliente.nombre)))
