# Compatibilidad y entorno

> Este es el documento más importante del proyecto en su fase inicial. Todo lo demás
> se puede corregir después; instalar la versión equivocada de PySide6 significa
> descubrir en la entrega que la aplicación **no abre** en la máquina del cliente.

## Las dos máquinas

| | Desarrollo | Cliente |
|---|---|---|
| Equipo | MacBook Air M3 | Mac 2014-2015 |
| Arquitectura | `arm64` (Apple Silicon) | `x86_64` (Intel) |
| macOS | Reciente | **Por confirmar** — máximo oficial para esos modelos es Monterey (12) |
| Rol | Se escribe y se prueba el código | Se ejecuta el programa a diario |

### Confirmar la Mac del cliente (pendiente)

En esa máquina, Terminal → pegar y enviar el resultado:

```bash
sw_vers; uname -m; sysctl -n hw.memsize | awk '{print $1/1073741824 " GB RAM"}'; df -h /
```

## El problema de fondo

Qt 6.11 (la versión actual de PySide6, 6.11.2 de agosto de 2026) **exige macOS 13 o
superior**, y una Mac de 2014-2015 no pasa de macOS 12. Un `pip install pyside6` sin
versión fija instala la última y produce una app que funciona perfecto en el M3 y no
arranca en la Mac del cliente.

Lo mismo aplica al revés con el chip: el equipo de desarrollo es ARM y el del cliente
es Intel, así que **todas las dependencias deben tener rueda (`wheel`) universal2 o
x86_64**, sin compilar nada en la máquina vieja.

## Versiones fijadas

| Paquete | Versión | Rueda macOS | Sirve en |
|---|---|---|---|
| Python | **3.12.10** (`python-3.12.10-macos11.pkg`, universal2, macOS 10.13+) | — | Intel y ARM |
| PySide6 | **6.7.3** | `macosx_11_0_universal2`, `cp39-abi3` | macOS 11+ (Big Sur, Monterey) — Intel y ARM |
| psycopg (binary) | **3.3.x** | `macosx_10_13_x86_64` (cp312) y `macosx_11_0_arm64` | Intel y ARM |
| SQLAlchemy | **2.0.x** | — | Ambas |
| Alembic | **1.x** | — | Ambas |
| ReportLab | **5.x** | `py3-none-any` (Python puro) | Ambas |
| PostgreSQL | **18**, vía Postgres.app **2.9.6** | App universal, requiere macOS 10.15+ | Intel y ARM |

Notas:

- PySide6 6.7.3 es la **última versión que exige Python < 3.13**, por eso el proyecto
  se fija en Python 3.12 y no en 3.13.
- **3.12.10 es la última 3.12 con instalador binario.** De 3.12.11 en adelante
  python.org publica solo código fuente (`.tgz`), que no sirve para instalar: hay que
  bajar `python-3.12.10-macos11.pkg`.
- Se usa el instalador de **python.org**, no Homebrew: Homebrew en Macs viejas ya no
  garantiza binarios precompilados y termina compilando durante horas.
- Postgres.app instala PostgreSQL como una aplicación normal: se arrastra a
  Aplicaciones, se abre, se pulsa *Initialize*. No hay servicios que configurar a mano.

### Plan B si la Mac del cliente resulta ser Catalina (10.15) o anterior

PySide6 **6.4.3** publica rueda `macosx_10_9_universal2` y llega hasta ahí. Es más
vieja, pero el proyecto no usa nada exótico de Qt, así que el cambio sería fijar otra
versión y volver a probar. Ese es justamente el motivo de la prueba de humo temprana.

## Prueba de humo en la Mac del cliente

Todavía no hay acceso a esa máquina, así que el riesgo sigue abierto. Desde el Hito 1
se mantiene `scripts/prueba_humo.py`: un programa de 30 líneas que

1. abre una ventana de PySide6 con un botón,
2. se conecta a PostgreSQL y muestra `SELECT version()`,
3. genera un PDF de una página con ReportLab.

Se ejecuta **el primer día que se tenga esa Mac enfrente** — idealmente el mismo día de
la demo, antes de mostrar nada. Si corre, el grueso del riesgo técnico desaparece; si
no, se cambia la versión fijada y se vuelve a probar, sin haber perdido el trabajo
hecho.

Mientras tanto, el prototipo se demuestra en la MacBook M3. La demo no depende de la
máquina del cliente.

## Cómo llega el programa a la Mac del cliente

No se puede empaquetar un `.app` de Intel desde una Mac M3: PyInstaller no cruza
arquitecturas. Se descartó también la rueda universal2 para todo, que es frágil y no
aporta nada frente a la opción elegida.

**`scripts/instalar.command`**: comprueba Python 3.12 y Postgres.app, crea el entorno,
instala las dependencias fijadas, crea la base, aplica las migraciones y deja dos
accesos en el Escritorio (abrir el programa y respaldar). Es lo más simple y lo más
fácil de arreglar estando en el taller.

Necesita internet una sola vez. Si esa Mac no tiene conexión, el plan B es bajar las
ruedas por adelantado desde el equipo de desarrollo, forzando la plataforma del
cliente:

```bash
pip download -d vendor --only-binary=:all: \
    --platform macosx_11_0_universal2 --platform macosx_10_13_x86_64 \
    --python-version 3.12 --implementation cp .
```

y luego instalar con `pip install --no-index --find-links vendor .` en esa máquina.

## Respaldos

La base de datos vive solo en esa máquina. `scripts/respaldo.command` ejecuta `pg_dump`
en formato comprimido a `~/Respaldos Vidrieria`, con la fecha en el nombre, y conserva
los últimos 30. `scripts/restaurar.command` hace el camino de vuelta.

Dos cosas que hay que decirle al cliente, y que están impresas en la salida del script:

1. El respaldo queda en el mismo disco que la base. **Hay que copiarlo a una USB o a la
   nube.** Un respaldo que vive en el disco que se daña no es un respaldo.
2. Hay que **probar la restauración** antes de necesitarla. Un respaldo que nunca se
   restauró no se sabe si sirve.

Sin esto, un disco dañado en un Mac de 2015 borra el historial del negocio.

## Fuentes

- [Qt 6.11 · Supported Platforms](https://doc.qt.io/qt-6/supported-platforms.html)
- [PySide6 en PyPI (versión actual)](https://pypi.org/project/PySide6/#files)
- [PySide6 6.7.3 · archivos](https://pypi.org/project/PySide6/6.7.3/#files)
- [PySide6 6.4.3 · archivos](https://pypi.org/project/PySide6/6.4.3/#files)
- [psycopg-binary · archivos](https://pypi.org/project/psycopg-binary/#files)
- [ReportLab · archivos](https://pypi.org/project/reportlab/#files)
- [Postgres.app · descargas y requisitos](https://postgresapp.com/downloads.html)
