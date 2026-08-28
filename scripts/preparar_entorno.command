#!/usr/bin/env bash
# Prepara el entorno de desarrollo. Se puede ejecutar con doble clic desde Finder.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/_comun.sh

echo "Sistema Vidriería · preparación del entorno"
echo "==========================================="
echo

# ---- 1. Python 3.12 -------------------------------------------------------
echo "1/4  Buscando Python 3.12…"
if ! PY="$(buscar_python312)"; then
    explicar_falta_de_python
    echo
    echo "   Lo que sí hay:"
    command -v python3 >/dev/null 2>&1 && echo "     python3 → $(python3 -V 2>&1)"
    exit 1
fi
echo "    ✓ $("$PY" -V) en $PY"

# ---- 2. Entorno virtual ---------------------------------------------------
echo "2/4  Entorno virtual en .venv…"
[ -d .venv ] || "$PY" -m venv .venv
echo "    ✓ listo"

# ---- 3. Dependencias ------------------------------------------------------
echo "3/4  Instalando dependencias (puede tardar, PySide6 pesa)…"
./.venv/bin/python -m pip install --quiet --upgrade pip
./.venv/bin/python -m pip install --quiet -e ".[dev]"
echo "    ✓ instaladas"

# ---- 4. Base de datos -----------------------------------------------------
echo "4/4  Base de datos…"
buscar_postgres || true

NOMBRE_BASE="$(nombre_base)"
if command -v createdb >/dev/null 2>&1; then
    for base in "$NOMBRE_BASE" vidrieria_test; do
        if createdb "$base" 2>/dev/null; then
            echo "    ✓ base '$base' creada"
        else
            echo "    · la base '$base' ya existía (o Postgres.app no está abierto)"
        fi
    done
else
    echo "    ⚠ no encontré 'createdb'."
    echo "      1. Descarga Postgres.app de https://postgresapp.com"
    echo "      2. Arrástrala a Aplicaciones y ábrela"
    echo "      3. Pulsa 'Initialize' (sin ese paso no hay servidor)"
    echo "      4. Vuelve a correr este script"
    echo "      No hace falta tocar el PATH del sistema: este script busca sola la app."
fi

echo
echo "Listo. Para arrancar:"
echo "    ./.venv/bin/vidrieria          # abre la aplicación"
echo "    ./.venv/bin/pytest             # corre las pruebas"
echo "    ./.venv/bin/python scripts/prueba_humo.py"
