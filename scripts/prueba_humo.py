"""Prueba de humo: ¿corre este proyecto en esta máquina?

Pensada para el día que tengamos enfrente la Mac 2014-2015 del cliente. Verifica las
tres cosas de las que depende todo el sistema y las muestra en una ventana:

    1. Qt dibuja una ventana (PySide6 6.7.3 en macOS Intel).
    2. PostgreSQL responde.
    3. ReportLab genera un PDF.

No importa nada del paquete `vidrieria`: se puede copiar suelta a una USB.

Uso:
    ./.venv/bin/python scripts/prueba_humo.py
"""

from __future__ import annotations

import getpass
import os
import platform
import sys
from pathlib import Path

Resultado = tuple[str, bool, str]


def revisar_python() -> Resultado:
    version = platform.python_version()
    ok = version.startswith("3.12")
    detalle = f"Python {version} · {platform.machine()} · macOS {platform.mac_ver()[0] or '?'}"
    return ("Python 3.12", ok, detalle if ok else f"{detalle} (el proyecto espera 3.12)")


def revisar_qt() -> Resultado:
    try:
        import PySide6
        from PySide6.QtCore import qVersion
    except Exception as error:
        return ("PySide6 / Qt", False, f"{type(error).__name__}: {error}")
    return ("PySide6 / Qt", True, f"PySide6 {PySide6.__version__} sobre Qt {qVersion()}")


def revisar_base_de_datos() -> Resultado:
    try:
        from sqlalchemy import create_engine, text
    except Exception as error:
        return ("PostgreSQL", False, f"Falta SQLAlchemy: {error}")

    usuario = os.environ.get("USER") or getpass.getuser()
    nombre = os.environ.get("VIDRIERIA_DB_NOMBRE", "vidrieria_dev")
    url = os.environ.get(
        "VIDRIERIA_DB_URL", f"postgresql+psycopg://{usuario}@localhost:5432/{nombre}"
    )
    try:
        with create_engine(url).connect() as conexion:
            version = conexion.execute(text("SELECT version()")).scalar_one()
    except Exception as error:
        return ("PostgreSQL", False, f"{type(error).__name__} — ¿está abierto Postgres.app?")
    return ("PostgreSQL", True, version.split(" on ")[0])


def revisar_pdf() -> Resultado:
    destino = Path.home() / "Desktop" / "prueba_humo_vidrieria.pdf"
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        lienzo = canvas.Canvas(str(destino), pagesize=letter)
        lienzo.setFont("Helvetica-Bold", 20)
        lienzo.drawString(72, 700, "Sistema Vidriería")
        lienzo.setFont("Helvetica", 12)
        lienzo.drawString(72, 675, "Prueba de humo: si ves este PDF, ReportLab funciona.")
        lienzo.showPage()
        lienzo.save()
    except Exception as error:
        return ("ReportLab (PDF)", False, f"{type(error).__name__}: {error}")
    return ("ReportLab (PDF)", True, f"generado en {destino}")


def mostrar_ventana(resultados: list[Resultado]) -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

    app = QApplication(sys.argv)
    ventana = QWidget()
    ventana.setWindowTitle("Prueba de humo · Sistema Vidriería")
    ventana.resize(640, 320)

    disposicion = QVBoxLayout(ventana)
    titulo = QLabel("Prueba de humo")
    titulo.setStyleSheet("font-size: 24px; font-weight: 600;")
    disposicion.addWidget(titulo)

    for nombre, ok, detalle in resultados:
        etiqueta = QLabel(f"{'✓' if ok else '✗'}  {nombre}\n     {detalle}")
        etiqueta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        etiqueta.setStyleSheet(f"color: {'#1a7f37' if ok else '#b3261e'};")
        disposicion.addWidget(etiqueta)

    disposicion.addStretch(1)
    ventana.show()
    return app.exec()


def main() -> int:
    resultados = [revisar_python(), revisar_qt(), revisar_base_de_datos(), revisar_pdf()]

    print("\nPrueba de humo · Sistema Vidriería\n" + "=" * 42)
    for nombre, ok, detalle in resultados:
        print(f"{'✓' if ok else '✗'}  {nombre:<16} {detalle}")
    print()

    todo_bien = all(ok for _, ok, _ in resultados)
    print("Todo en orden." if todo_bien else "Hay fallas: revisa docs/compatibilidad.md")

    if any(nombre == "PySide6 / Qt" and ok for nombre, ok, _ in resultados):
        mostrar_ventana(resultados)

    return 0 if todo_bien else 1


if __name__ == "__main__":
    raise SystemExit(main())
