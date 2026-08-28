#!/usr/bin/env bash
# Restaura la base desde un respaldo. Doble clic desde Finder.
#
# Un respaldo que nunca se ha restaurado no se sabe si sirve. Este script existe para
# probarlo antes de necesitarlo de verdad.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/_comun.sh

CARPETA="${VIDRIERIA_RESPALDOS:-$HOME/Respaldos Vidrieria}"

echo "Sistema Vidriería · restaurar un respaldo"
echo "========================================"

if ! buscar_postgres || ! command -v pg_restore >/dev/null 2>&1; then
    echo "✗  No encontré pg_restore. ¿Está instalado y abierto Postgres.app?"
    exit 1
fi

BASE="$(nombre_base)"
ARCHIVO="${1:-}"

if [ "$#" -gt 1 ]; then
    echo "aviso: solo se usa el primer argumento; el resto se ignora."
fi

if [ -z "$ARCHIVO" ]; then
    ARCHIVO=$(ls -1t "$CARPETA/$BASE-"*.dump 2>/dev/null | head -1 || true)
    if [ -z "$ARCHIVO" ]; then
        echo "✗  No hay respaldos en $CARPETA"
        echo "   También puedes indicar el archivo: ./scripts/restaurar.command ruta/al.dump"
        exit 1
    fi
    echo "Se usará el más reciente:"
fi

# Se comprueba el archivo ANTES de pedir confirmación: preguntar "¿seguro?" por algo
# que ni siquiera existe es la forma de que la gente deje de leer las advertencias.
if [ ! -f "$ARCHIVO" ]; then
    echo "✗  No existe el archivo: $ARCHIVO"
    echo
    echo "   Respaldos disponibles en $CARPETA:"
    ls -1t "$CARPETA/$BASE-"*.dump 2>/dev/null | head -5 | sed 's/^/     /' || echo "     (ninguno)"
    exit 1
fi

echo "   $ARCHIVO  ($(du -h "$ARCHIVO" | cut -f1))"
echo
echo "Esto BORRA el contenido actual de la base '$BASE' y lo reemplaza."
printf "Escribe RESTAURAR para continuar: "
read -r respuesta
[ "$respuesta" = "RESTAURAR" ] || { echo "Cancelado."; exit 0; }

# --clean borra los objetos antes de recrearlos; --if-exists evita errores si falta
# alguno. Se restaura sobre la base existente en vez de borrarla, porque borrarla
# exige que nadie esté conectado.
pg_restore --clean --if-exists --no-owner -d "$BASE" "$ARCHIVO"

echo
echo "✓  Restaurado. Abre la aplicación y revisa que estén tus datos."
