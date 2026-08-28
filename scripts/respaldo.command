#!/usr/bin/env bash
# Copia de seguridad de la base de datos. Doble clic desde Finder.
#
# Un Mac de 2015 con un solo disco guarda todo el historial del negocio. Este script
# es lo único que separa "se dañó el computador" de "se perdió la contabilidad".
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/_comun.sh

CARPETA="${VIDRIERIA_RESPALDOS:-$HOME/Respaldos Vidrieria}"
CUANTOS_GUARDAR=30

echo "Sistema Vidriería · respaldo"
echo "============================"

if ! buscar_postgres || ! command -v pg_dump >/dev/null 2>&1; then
    echo "✗  No encontré pg_dump. ¿Está instalado y abierto Postgres.app?"
    exit 1
fi

BASE="$(nombre_base)"
mkdir -p "$CARPETA"
ARCHIVO="$CARPETA/$BASE-$(date +%Y-%m-%d-%H%M).dump"

# Formato comprimido de PostgreSQL (-Fc): ocupa menos y se restaura con pg_restore.
if ! pg_dump -Fc "$BASE" -f "$ARCHIVO"; then
    echo "✗  No se pudo respaldar. ¿Está abierto Postgres.app?"
    rm -f "$ARCHIVO"
    exit 1
fi

TAMANO=$(du -h "$ARCHIVO" | cut -f1)
echo "✓  Guardado: $ARCHIVO  ($TAMANO)"

# Se conservan los últimos respaldos; los más viejos se van borrando solos para que
# la carpeta no crezca sin control.
SOBRAN=$(ls -1t "$CARPETA/$BASE-"*.dump 2>/dev/null | tail -n +$((CUANTOS_GUARDAR + 1)) || true)
if [ -n "$SOBRAN" ]; then
    echo "$SOBRAN" | while read -r viejo; do rm -f "$viejo"; done
    echo "   (se borraron los respaldos más viejos; se conservan los últimos $CUANTOS_GUARDAR)"
fi

echo
echo "IMPORTANTE: este archivo está en el mismo computador que la base."
echo "Cópialo a una USB o a la nube. Un respaldo que vive en el disco que se daña"
echo "no es un respaldo."
