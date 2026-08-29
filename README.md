# Sistema Vidriería

[![CI](https://github.com/viuch3/sistema-vidrieria/actions/workflows/ci.yml/badge.svg)](https://github.com/viuch3/sistema-vidrieria/actions/workflows/ci.yml)

Software de gestión para carpintería de aluminio y vidrio: cotizaciones, órdenes de
taller, estados de obra y control de cartera.

Aplicación **de escritorio para macOS**. Corre 100 % en la máquina del negocio: sin
internet, sin servidor externo, sin navegador.

## Estado

🚧 Construyendo el **prototipo** para presentarle al cliente.

**Hitos 1 a 7 terminados.** El prototipo está completo: se configuran materiales y
recetas, se cotiza, salen los dos PDF, el tablero mueve los trabajos y la cartera
muestra los saldos. Falta el Hito 8 —datos reales, pulido y prueba en la Mac del
cliente—, que solo se puede hacer con esa máquina delante.

## La idea que define el producto

El sistema **no trae productos ni fórmulas de fábrica**. El vidriero crea sus propios
productos ("ventana corrediza 2 naves", "división de baño") y escribe él mismo las
reglas de consumo de material:

```
Perfil marco   →  2 * (ancho + alto)          metros lineales
Felpa          →  2 * alto * naves            metros lineales
Rodamientos    →  2 * naves                   unidades
Vidrio         →  ancho * alto * naves        metros cuadrados
```

A partir de ahí, escribir ancho y alto basta para obtener el precio. Esa pantalla de
recetas es el corazón del sistema y lo que hay que mostrar primero en la demo: el
programa se adapta a cómo cotiza él, no al revés.

## Plan hasta la demo

| Hito | Qué entrega | Se puede mostrar |
|---|---|---|
| 1 ✅ | Entorno, estructura, conexión a la base, ventana que abre | — |
| 2 ✅ | Materiales, productos y **editor de recetas con fórmulas** | ✅ el corazón |
| 3 ✅ | Motor de cálculo con tests (desperdicio, m² mínimo, margen, IVA) | — |
| 4 ✅ | Clientes y cotizador con total en vivo | ✅ |
| 5 ✅ | PDF de cotización · orden de taller **sin precios** | ✅ el gancho |
| 6 ✅ | Tablero de estados de obra | ✅ |
| 7 ✅ | Anticipos, abonos y panel de saldos | ✅ |
| + ✅ | Gastos del taller y caja del periodo | ✅ |
| 8 | Datos de ejemplo, pulido visual y prueba en una Mac vieja | ✅ demo |

Cada hito termina en commits revisables y deja la aplicación funcionando.

## Stack

Python 3.12 · PySide6 6.7.3 (Qt) · PostgreSQL 18 · SQLAlchemy 2 + Alembic · ReportLab

⚠️ Las versiones están **fijadas** para que la app corra en la Mac 2014-2015 del
cliente. Lee [docs/compatibilidad.md](docs/compatibilidad.md) antes de instalar o
actualizar cualquier paquete: la versión actual de PySide6 **no funciona** en esa
máquina.

## Estructura

```
src/vidrieria/
  core/       cálculo de precios y fórmulas — funciones puras, sin base de datos
  db/         modelos SQLAlchemy, sesión y migraciones Alembic
  services/   casos de uso: crear cotización, aprobar obra, registrar abono
  reports/    generación de PDF
  ui/         ventanas PySide6
tests/        sobre todo de core/ y services/
scripts/      instalación en la Mac del cliente, respaldos, datos de ejemplo
```

## Documentación

- [CHANGELOG.md](CHANGELOG.md) — qué cambió en cada versión
- [docs/decisiones.md](docs/decisiones.md) — por qué está construido así y qué reglas no se rompen
- [docs/compatibilidad.md](docs/compatibilidad.md) — versiones fijadas y restricciones de la Mac vieja

## Convenciones

Commits en español con [Conventional Commits](https://www.conventionalcommits.org/):
`feat(core): calcular consumo de perfil según ancho y alto`.
Tipos: `feat` `fix` `docs` `refactor` `test` `chore` · ámbitos: `core` `db` `ui`
`reports` `services` `scripts`. Un commit, una idea.

Nombres de dominio en español (`Cotizacion`, `precio_unitario`, `naves`) para que el
código hable como el taller.

## Cómo ejecutarlo

Requisitos: **Python 3.12** (instalador universal2 de [python.org](https://www.python.org/downloads/))
y **[Postgres.app](https://postgresapp.com)** abierto al menos una vez.

```bash
./scripts/preparar_entorno.command          # crea .venv, instala todo y crea las bases
./.venv/bin/alembic upgrade head            # crea las tablas
./.venv/bin/python scripts/datos_ejemplo.py # carga un taller de ejemplo
./.venv/bin/vidrieria                       # abre la aplicación
./.venv/bin/pytest                          # corre las pruebas
./.venv/bin/ruff check .                    # revisa el estilo del código
./.venv/bin/python scripts/prueba_humo.py   # verifica Qt + PostgreSQL + PDF
```

`prueba_humo.py` es el script que hay que correr el primer día que tengamos enfrente la
Mac del cliente: si esas tres cosas funcionan ahí, el resto del proyecto también.

Para cambiar la conexión a la base, copia `.env.ejemplo` como `.env` y edítalo.

## En la máquina del cliente

```bash
./scripts/instalar.command      # Python, Postgres.app, dependencias, base y accesos
./scripts/respaldo.command      # copia comprimida a ~/Respaldos Vidrieria
./scripts/restaurar.command     # vuelve al último respaldo (o al que se le indique)
```

`instalar.command` deja dos accesos en el Escritorio: **Vidriería** para abrir el
programa y **Respaldo Vidriería** para la copia de seguridad. Necesita internet una
sola vez, para bajar las dependencias.

El respaldo se guarda en el mismo computador, así que **hay que copiarlo a una USB o a
la nube**: un respaldo que vive en el disco que se daña no es un respaldo. Y conviene
probar `restaurar.command` antes de necesitarlo — un respaldo que nunca se restauró no
se sabe si sirve.
