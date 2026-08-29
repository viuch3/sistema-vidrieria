# Decisiones

Por qué el proyecto está construido así. Si algo aquí cambia, se actualiza este archivo
en el mismo commit.

## 1 · Aplicación de escritorio con PySide6, no web

El cliente pidió que no fuera "una página". PySide6 (Qt 6) da un programa que se abre
desde el Dock, con su ventana y sus menús, sin navegador ni servidor que arrancar. Una
sola tecnología: nada de HTML, plantillas ni JavaScript.

**Costo aceptado:** más código de interfaz, y empaquetar para macOS es delicado (no se
puede generar el ejecutable Intel desde la Mac M3).
**Mitigación:** la lógica de negocio vive fuera de `ui/`, así que una versión web
futura reemplazaría solo la capa de interfaz.

## 2 · PostgreSQL, no SQLite

Integridad referencial real (nada de pagos sin obra ni cotizaciones huérfanas) y tipo
`NUMERIC` nativo para dinero. Postgres.app lo vuelve práctico: aplicación universal,
requiere macOS 10.15+, se arrastra a Aplicaciones y se inicializa con un clic — no hay
servicios que configurar en la máquina del cliente.

**Costo aceptado:** una pieza más instalada, que debe arrancar al iniciar sesión, y los
respaldos con `pg_dump` son responsabilidad del proyecto.
Como el acceso a datos va por SQLAlchemy, cambiar de motor algún día no reescribe la
lógica de negocio.

## 3 · Versiones fijadas por la Mac del cliente

PySide6 actual exige macOS 13+, y una Mac 2014-2015 no pasa de Monterey (12). Por eso
el proyecto se fija en **PySide6 6.7.3 y Python 3.12**, y ninguna dependencia puede
requerir compilación en esa máquina. El detalle completo está en
[compatibilidad.md](compatibilidad.md).

## 4 · `Decimal` para el dinero, y todo en pesos enteros

En Python `0.1 + 0.2` da `0.30000000000000004`. Sumando renglones, aplicando margen e
IVA y redondeando, eso se convierte en un total que no cuadra con la suma impresa
delante del cliente. Por eso:

- Python: `decimal.Decimal` para todo importe y toda cantidad. Nunca se construye un
  `Decimal` desde un `float`: siempre desde texto o entero.
- PostgreSQL: `NUMERIC(14,2)` para dinero, `NUMERIC(12,4)` para medidas y cantidades.

**Y todo importe se redondea al peso**, no al centavo. El peso colombiano no tiene
centavos en circulación: cobrar $ 444.036,60 no significa nada en el mostrador, y un
sistema que los muestra se ve amateur. El redondeo es `ROUND_HALF_UP` —como redondea
una persona— y ocurre en cada renglón del desglose, no solo al final, para que la
suma impresa cuadre exactamente con el total.

Las columnas siguen siendo `NUMERIC(14,2)` a propósito: no cuesta nada y deja la
puerta abierta si algún día hace falta más precisión.

Lo que dice la norma colombiana, que respalda esta decisión:

- El IVA **se puede** aproximar al múltiplo de diez pesos más cercano
  (Decreto 1625 de 2016). Es opcional, así que aquí se redondea al peso, que es más
  fino y evita explicaciones.
- Aproximar al múltiplo de mil aplica a **declaraciones y recibos de pago**
  (arts. 577 y 802 del Estatuto Tributario), no a las facturas.
- El redondeo nunca puede ir en contra del consumidor (Ley 1480 de 2011 y la SIC).
  Redondear al peso con `ROUND_HALF_UP` mueve como máximo 50 centavos por renglón,
  una cifra que ni siquiera existe físicamente.

No se redondea el total a múltiplos de 100 o 1.000, aunque quede más bonito: eso
rompería la igualdad entre la suma de los renglones y el total, que es justo lo que
hace confiable el papel.

## 5 · Los precios se congelan dentro de la cotización

Cada renglón guarda **una copia** de lo que se usó para calcularlo: material, cantidad
consumida, precio unitario del momento, desperdicio, margen e IVA aplicados.

Sin esto, subir el precio del aluminio en marzo cambiaría el total de una cotización
emitida en enero, y el PDF que el cliente tiene en la mano dejaría de coincidir con el
sistema.

Consecuencias: los totales guardados son inmutables (para cambiar precios se crea una
versión nueva); un material o una receta **no se borran**, se marcan como inactivos; y
la orden de taller sale de ese mismo desglose congelado, filtrando el dinero, así que
el operario corta exactamente lo que se cotizó.

## 6 · Las fórmulas de receta se evalúan de forma segura

El vidriero escribe reglas como `2 * (ancho + alto)` desde la pantalla de recetas. Eso
significa evaluar texto en tiempo de ejecución, y hacerlo con `eval()` deja abierta la
puerta a ejecutar cualquier cosa en el computador del cliente.

Se usa un evaluador propio sobre el módulo `ast` de la biblioteca estándar:

- solo números, las variables declaradas (`ancho`, `alto`, `cantidad`, `naves`…),
  los operadores `+ - * / ( )` y unas pocas funciones autorizadas (`min`, `max`,
  `redondear`);
- cualquier otra cosa se rechaza con un mensaje entendible;
- las fórmulas se validan **al guardarlas**, no al cotizar: una receta rota no llega
  nunca al mostrador;
- opera con `Decimal`, coherente con el punto 4.

Vive en `core/formulas.py`, sin dependencias de base de datos ni de interfaz.

## 7 · La lógica de negocio no vive en la interfaz

```
ui/  →  services/  →  core/   (cálculo puro)
                   →  db/     (SQLAlchemy → PostgreSQL)
                   →  reports/ (PDF)
```

Las flechas nunca se devuelven: `core/` no importa nada de `db/` ni de `ui/`. Si el
motor de cálculo necesita un precio, se lo pasan como argumento. Así el cálculo se
prueba con `pytest` sin abrir una sola ventana, que es justo lo que hay que poder
verificar contra el cuaderno del vidriero.

Reglas asociadas: nada de SQL suelto en la interfaz; la orden de taller no *oculta* los
precios, simplemente la función que la arma no los recibe; migraciones con Alembic
desde el primer modelo, porque el cliente va a tener datos reales.

## 8 · Parámetros de negocio, no supuestos escritos en el código

El sistema no asume cómo cobra el vidriero. Todo esto son campos editables en la
pantalla de configuración, con un valor inicial razonable que él corrige en la demo:

| Parámetro | Valor inicial | Nota |
|---|---|---|
| Moneda | COP, en pesos enteros | Ver punto 4 |
| IVA | 19 %, con opción de no discriminarlo | Muchos talleres cotizan sin IVA |
| Margen | 35 % | Puede definirse por producto |
| Desperdicio de perfil | 10 % | |
| Largo de tira de aluminio | 6,00 m | Para calcular retazo |
| m² mínimo facturable | 0,50 m² por paño | |
| Anticipo | 50 % | Habilita el paso a producción |
| Vigencia de la cotización | 15 días | |

Los productos, las recetas y los precios **los carga él**: el sistema se entrega con
tres o cuatro ejemplos para la demo, no con un catálogo inventado.
