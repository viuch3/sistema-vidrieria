# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
Versiones según [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

## [0.9.0] — 2026-08-29

Prototipo completo, listo para mostrarle al cliente. Se marca 0.9 y no 1.0 porque
todavía no ha corrido con datos reales en la máquina donde va a vivir.

### Agregado

- **Cotizador**: clientes, renglones con medidas y variables por producto, total en
  vivo y guardado con precios congelados.
- **Productos y recetas**: el vidriero crea sus productos, declara qué datos pide cada
  uno y escribe las fórmulas de consumo. Botón para probar la receta sin guardar nada.
- **Motor de precios**: evaluador de fórmulas restringido, desperdicio por material,
  margen por producto e IVA, con el desglose que se congela dentro de la cotización.
- **Documentos**: PDF de cotización para el cliente y orden de taller sin ningún dato
  de plata.
- **Taller**: tablero con los estados del trabajo y las transiciones permitidas.
- **Cartera**: anticipos, abonos, saldos pendientes y reparto de lo que entró por
  medio de pago.
- **Gastos**: en qué se va la plata, con reparto por categoría y por material, y la
  diferencia entre lo que entró y lo que salió en el periodo.
- **Configuración**: margen, IVA, desperdicio, anticipo, vigencia y datos del negocio.
- Numeración anual de cotizaciones (`COT-2026-0001`), que reinicia cada enero.
- Respaldo y restauración con `pg_dump`, e instalador para la máquina del cliente.
- Registro de actividad en `~/Library/Logs/Sistema Vidrieria` y aviso con detalle
  técnico cuando algo falla.
- Menú **Ayuda → Acerca de** con versión, entorno y acceso a la carpeta del registro.
- Integración continua en GitHub Actions: estilo, pruebas contra PostgreSQL y
  verificación de que las migraciones levantan la base desde cero y se pueden
  deshacer.
- `scripts/bloquear_dependencias.command` para congelar las versiones exactas que se
  instalarán en la máquina del cliente.

### Decidido

- Todo el dinero en pesos enteros: el peso colombiano no tiene centavos en
  circulación. Ver `docs/decisiones.md`.
- El anticipo mínimo se redondea hacia arriba, para que la cifra que el sistema pide
  sea exactamente la que acepta.
- Versiones fijadas (Python 3.12, PySide6 6.7.3, PostgreSQL 18) para que la aplicación
  corra en una Mac Intel de 2014-2015. Ver `docs/compatibilidad.md`.

### Pendiente para 1.0

- Correr la prueba de humo en la Mac del cliente.
- Cargar su catálogo y sus precios reales.
- Acompañar la primera semana de uso.
