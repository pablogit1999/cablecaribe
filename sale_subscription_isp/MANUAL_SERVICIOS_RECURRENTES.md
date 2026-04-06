# Manual de Configuración y Uso
## Servicios Adicionales Recurrentes (con 911 y Cruz Roja opcional)

## 1. Objetivo
Permitir cobrar servicios adicionales de forma mensual como **cuotas independientes** dentro del contrato de suscripción ISP, con control de:
- IVA (según impuestos del producto y exoneración del cliente).
- Impuesto 911 (opcional por producto).
- Cruz Roja (opcional por producto).

Ejemplo: `IP FIJA`.

## 2. Alcance funcional
- Los servicios recurrentes **no se suman** a la cuota mensual principal (`2xxxxx`).
- Se genera una cuota separada por servicio recurrente (prefijo `5...`) para cada mes aplicable.
- Se facturan como cuotas normales, respetando su estado y flujo de pago.

## 3. Configuración inicial
### 3.1. Configurar el producto del servicio recurrente
Ruta sugerida: `Ventas/Productos` (o el menú equivalente en su instancia).

En el producto (plantilla), activar:
- `Servicio Adicional`
- `Servicio Adicional Recurrente`

Definir según necesidad:
- `Aplica Impuesto 911` (Sí/No)
- `Aplica Cruz Roja` (Sí/No)

Recomendación:
- Crear un producto dedicado, por ejemplo `IP FIJA`.
- Definir precio de lista e impuesto IVA del producto según política comercial.

### 3.2. Verificar productos base de tasas
El cálculo de 911 y Cruz Roja usa productos con códigos:
- `99` para 911
- `02` para Cruz Roja

Si no existen o están mal configurados, el cálculo será incorrecto.

## 4. Configuración por contrato
En la suscripción (contrato), usar la pestaña:
- `Servicios Recurrentes`

Agregar una línea por servicio:
- `Servicio`
- `Cantidad`
- `Precio Unitario`
- `Desde` (fecha de inicio)
- `Hasta` (opcional)
- `Activo` (encendido/apagado)

Notas:
- Si `Hasta` queda vacío, el cobro se mantiene mientras la línea esté activa.
- Si `Activo` se desmarca, deja de generar nuevas cuotas.

## 5. Operación y generación de cuotas
Las cuotas recurrentes independientes se generan en:
- Creación inicial de cuotas del contrato.
- Generación de cuotas futuras (proceso normal del módulo).

Reglas:
- Solo se crean para servicios activos en la fecha del período.
- Cada servicio crea su propia cuota independiente.
- El número de cuota usa formato interno con prefijo `5`.

## 6. Cálculo de montos
Por cada cuota de servicio recurrente:
- Base = `Cantidad * Precio Unitario`
- IVA = según impuesto del producto (0 si cliente exonerado)
- 911 = base * tasa 911 (si aplica)
- Cruz Roja = base * tasa Cruz Roja (si aplica)
- Total = Base + IVA + 911 + Cruz Roja

## 7. Facturación y cobro
- Las cuotas recurrentes aparecen en historial igual que otras cuotas.
- Se pueden facturar/pagar por el flujo habitual de `subscription.installment`.
- En factura se muestran como líneas del producto correspondiente del servicio adicional.

## 8. Ejemplo rápido: IP FIJA
1. Crear producto `IP FIJA`.
2. Marcar:
- `Servicio Adicional = Sí`
- `Servicio Adicional Recurrente = Sí`
- `Aplica Impuesto 911 = No` (si no corresponde)
- `Aplica Cruz Roja = No` (si no corresponde)
3. En contrato, pestaña `Servicios Recurrentes`, agregar:
- Servicio: `IP FIJA`
- Cantidad: `1`
- Precio Unitario: según tarifa
- Desde: primer mes de cobro
4. Generar cuotas: aparecerá cuota mensual independiente del servicio.

## 9. Buenas prácticas
- Usar un producto por tipo de servicio recurrente.
- Evitar reutilizar productos no recurrentes para cobros mensuales.
- Definir vigencia (`Desde/Hasta`) para controlar altas y bajas.
- Validar en ambiente de pruebas antes de producción.

## 10. Solución de problemas
### No se genera la cuota recurrente
Validar:
- La línea en contrato está `Activa`.
- La fecha del período está dentro de `Desde/Hasta`.
- El producto tiene `Servicio Adicional Recurrente`.

### Montos de 911/Cruz Roja en cero
Validar:
- Flags del producto (`Aplica 911` / `Aplica Cruz Roja`).
- Existencia/configuración de productos código `99` y `02`.

### IVA en cero
Validar:
- Exoneración del cliente.
- Impuestos configurados en el producto del servicio.

---
Manual aplicable a la funcionalidad de servicios adicionales recurrentes implementada en `sale_subscription_isp`.
