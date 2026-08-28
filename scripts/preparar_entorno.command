#!/usr/bin/env bash
# Prepara el entorno de desarrollo. Se puede ejecutar con doble clic desde Finder.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Sistema Vidriería · preparación del entorno"
echo "==========================================="
echo

# ---- 1. Python 3.12 -------------------------------------------------------
echo "1/4  Buscando Python 3.12…"

es_312() { "$1" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' 2>/dev/null; }

PY=""
for candidato in \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 \
    /opt/homebrew/bin/python3.12 \
    /usr/local/bin/python3.12 \
    "$(command -v python3.12 2>/dev/null || true)" \
    "$(command -v python3 2>/dev/null || true)"
do
    if [ -n "$candidato" ] && [ -x "$candidato" ] && es_312 "$candidato"; then
        PY="$candidato"; break
    fi
done

if [ -z "$PY" ]; then
    echo "✗  No encontré Python 3.12 en esta Mac."
    echo
    echo "   Lo que sí hay:"
    if command -v python3 >/dev/null 2>&1; then
        echo "     python3 → $(python3 -V 2>&1) en $(command -v python3)"
    fi
    if [ -d /Library/Frameworks/Python.framework/Versions ]; then
        for v in /Library/Frameworks/Python.framework/Versions/*/; do
            echo "     instalado de python.org → $(basename "$v")"
        done
    fi
    echo
    echo "   Descarga el INSTALADOR (.pkg), no el código fuente (.tgz):"
    echo "     https://www.python.org/ftp/python/3.12.10/python-3.12.10-macos11.pkg"
    echo
    echo "   3.12.10 es la última 3.12 con instalador binario; de ahí en adelante"
    echo "   python.org solo publica código fuente. Es universal2 (Intel y Apple"
    echo "   Silicon) y sirve desde macOS 10.13, así que es la misma que va en la"
    echo "   Mac del cliente."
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
for app in /Applications/Postgres.app "$HOME/Applications/Postgres.app"; do
    if [ -d "$app/Contents/Versions/latest/bin" ]; then
        export PATH="$app/Contents/Versions/latest/bin:$PATH"
        break
    fi
done

NOMBRE_BASE="${VIDRIERIA_DB_NOMBRE:-vidrieria_dev}"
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
