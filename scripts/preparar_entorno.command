#!/usr/bin/env bash
# Prepara el entorno de desarrollo. Se puede ejecutar con doble clic desde Finder.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Sistema Vidriería · preparación del entorno"
echo "==========================================="
echo

# ---- 1. Python 3.12 -------------------------------------------------------
echo "1/4  Buscando Python 3.12…"
PY=""
for candidato in \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 \
    python3.12
do
    if command -v "$candidato" >/dev/null 2>&1; then PY="$candidato"; break; fi
done

if [ -z "$PY" ]; then
    echo "✗  No encontré Python 3.12."
    echo "   Descárgalo del instalador universal2 de https://www.python.org/downloads/"
    echo "   (el proyecto está fijado en 3.12 porque PySide6 6.7.3 no soporta 3.13)"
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
BIN_POSTGRES="/Applications/Postgres.app/Contents/Versions/latest/bin"
[ -d "$BIN_POSTGRES" ] && export PATH="$BIN_POSTGRES:$PATH"

NOMBRE_BASE="${VIDRIERIA_DB_NOMBRE:-vidrieria_dev}"
if command -v createdb >/dev/null 2>&1; then
    if createdb "$NOMBRE_BASE" 2>/dev/null; then
        echo "    ✓ base '$NOMBRE_BASE' creada"
    else
        echo "    · la base '$NOMBRE_BASE' ya existía (o Postgres.app no está abierto)"
    fi
else
    echo "    ⚠ no encontré 'createdb'."
    echo "      Instala Postgres.app desde https://postgresapp.com y ábrelo una vez."
fi

echo
echo "Listo. Para arrancar:"
echo "    ./.venv/bin/vidrieria          # abre la aplicación"
echo "    ./.venv/bin/pytest             # corre las pruebas"
echo "    ./.venv/bin/python scripts/prueba_humo.py"
