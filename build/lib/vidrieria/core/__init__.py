"""Motor de cálculo: funciones puras.

Aquí van las fórmulas de receta, el consumo de material, el desperdicio, el margen y
el IVA. Este paquete **no importa nada** de `db`, `ui` ni `reports`: si necesita un
precio, se lo pasan como argumento. Por eso se puede probar entero con pytest sin
abrir una ventana ni levantar la base de datos.
"""
