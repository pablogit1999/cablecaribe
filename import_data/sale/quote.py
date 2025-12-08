# -*- coding: utf-8 -*-
import os
import re
from datetime import datetime, timedelta, date
import calendar
import openpyxl
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd


def rd(value):
    return float(Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

# Inicializar los modelos
SALE = env['sale.order']
SALE_LINE = env['sale.order.line']
PARTNER = env['res.partner']
PRODUCT = env['product.product']
PAYMENT_TERM = env['account.payment.term']
JOURNAL = env['account.journal']

# Buscar si ya existe Reventazón
# Buscar el cantón donde va Reventazón
county_obj = env['res.country.district'].search([('name', 'ilike', 'Reventazón')], limit=1)

if not county_obj:
    state_obj = env['res.country.county'].search([('name', 'ilike', 'Siquirres')], limit=1)  # ejemplo
    county_obj = env['res.country.district'].create({
        'code': '07',
        'name': 'Reventazón',
        'county_id': state_obj.id
    })
    env.cr.commit()

# -------------------------
# Utilidades adicionales
# -------------------------
def ultimo_dia_mes(d):
    """Devuelve el último día del mes de la fecha d (tipo date)."""
    # Ir al día 28 y sumar 4 días cae en el siguiente mes
    nxt = d.replace(day=28) + timedelta(days=4)
    return nxt - timedelta(days=nxt.day)


# Solicitar el nombre del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. contratos.xlsx): ").strip()
linea_proceso = int(input("Linea a procesar (Por defecto esta en 2): ").strip() or "2")

# Ruta del archivo
ruta_script = os.path.dirname(os.path.abspath(__file__))
ruta_xlsx = os.path.join(ruta_script, nombre_archivo)

# Verificar si el archivo existe
if not os.path.exists(ruta_xlsx):
    raise FileNotFoundError(f"El archivo {nombre_archivo} no se encuentra en la ruta especificada.")

# Cargar el archivo XLSX
wb = openpyxl.load_workbook(ruta_xlsx, data_only=True)
sheet = wb.active  # Obtener la hoja activa

# Inicializar variables y contadores
errores = []
procesados = 0
created_total = 0
updated_total = 0
commit_interval = 500  # Número de registros para hacer commit
commit_counter = 0  # Contador de registros procesados para el commit

# Definir la ruta de errores
ruta_errores = os.path.join(ruta_script, 'errores_importacion_cuotas.txt')

def excel_a_fecha(valor):
    """Convierte diferentes formatos a datetime.date:
       - Si es número (serial Excel) -> convierte asumiendo base 1899-12-30
       - Si es string -> intenta varios formatos comunes
       - Si es datetime/date -> lo deja
    """
    if valor in (None, '', False):
        return False
    if isinstance(valor, (datetime,)):
        return valor.date()
    if isinstance(valor, (float, int)):
        # serial Excel (Windows): base 1899-12-30
        base = datetime(1899, 12, 30)
        return (base + timedelta(days=float(valor))).date()
    if isinstance(valor, str):
        v = valor.strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(v, fmt).date()
            except Exception:
                continue
    return False


def to_float(v, default=0.0):
    if v in (None, '', False):
        return default
    s = str(v).strip()
    s = re.sub(r'[^\d.,-]', '', s)  # quita símbolo de moneda, espacios
    if s.count(',') == 1 and s.count('.') == 0:
        s = s.replace(',', '.')  # 123,45 -> 123.45
    elif s.count('.') > 1 and s.count(',') == 0:
        s = s.replace('.', '')  # 1.234.567 -> 1234567
    elif s.count(',') > 1 and s.count('.') == 0:
        s = s.replace(',', '')  # 1,234,567 -> 1234567
    try:
        return float(s)
    except:
        return default


# uso:
# tarifa = to_float(row[IDX_TARIFA], 0.0)


# Índices de columnas (ajusta si tu layout cambia)
IDX_CONTRACT_ID = 1
IDX_FECHA = 4
IDX_FECHA_RENOV = 5
IDX_FECHA_VENC_XLS = 11
IDX_ESTADO = 14
IDX_CLIENTE_VAT = 15
IDX_RAZON_SOCIAL = 16
IDX_TIPO_PLAN = 22
IDX_TIPO_CLIENTE = 23
IDX_PRODUCTO = 44
IDX_TARIFA = 41

# IDX_ESTADO_SALE = 14

IDX_OLT = 45
IDX_ROUTER = 46
IDX_NAP = 47
IDX_SERIAL_NO = 48
IDX_IPS = 49
IDX_IPV6S = 50
IDX_MACS = 51
IDX_VLAN = 52
IDX_PPPOE = 53
IDX_BOX = 54
IDX_VINETA = 55
IDX_PRECINTO = 56
IDX_TECHNOLOGY = 57
IDX_TYPE_CONTRACT = 59
# IDX_DURATION = 14
IDX_PENALIDAD = 13
IDX_SALDO = 42
IDX_QUOTA = 40

# print('Elimninar lineas')
# # ⚠️ cuidado: esto elimina TODAS las líneas de pedidos de venta
# env['sale.order.line'].search([]).unlink()


# IDX_PERIODO = 24  # <- se espera "Mensual" o "Anual" (puedes ajustar este índice)

soporte = PRODUCT.search([('name', '=', 'Soporte')], limit=1)
tax_911 = PRODUCT.search([('name', '=', '911')], limit=1)
tax_cr = PRODUCT.search([('name', '=', 'Timbre de la Cruz Roja')], limit=1)
payment_term = PAYMENT_TERM.search([('name', '=', 'Pago inmediato')], limit=1)
journal_id = JOURNAL.search([('name', '=', 'Facturas de cliente')], limit=1)

# Referencias en Odoo para Costa Rica


country_cr = env['res.country'].search([('code', '=', 'CR')], limit=1).id
ORDER = env['sale.order']

# Procesamiento principal
for row in sheet.iter_rows(min_row=linea_proceso,
                           values_only=True):  # Empezamos desde la fila 2 para evitar encabezados
    procesados += 1
    try:
        # Obtener datos con los nombres exactos de las columnas
        contract_id = str(row[IDX_CONTRACT_ID]).strip().zfill(7) if row[IDX_CONTRACT_ID] is not None else ''

        anterior = row[9]
        enero = row[10]
        febrero = row[11]
        marzo = row[12]
        abril = row[13]
        mayo = row[14]
        junio = row[15]
        julio = row[16]
        agosto = row[17]
        septiembre = row[18]
        octubre = row[19]
        noviembre = row[20]
        diciembre = row[21]

        order = ORDER.search([('contract_number', '=', contract_id)], limit=1)
        ORDER.search([('contract_number', '=', '0041942')], limit=1)

        if order:
            print(f"{procesados}\t[{contract_id}] 🔄 Encontrado)")
            if anterior > 0:
                if anterior > 1200:
                    order.create_month_quote(anterior - 1200, "01/12/2024")
                else:
                    order.create_month_quote(anterior, "01/01/2024")
            if enero > 0:
                if enero > 1200:
                    order.create_month_quote(enero - 1200, "01/01/2025")
                else:
                    order.create_month_quote(enero, "01/01/2025")
            if febrero > 0:
                if febrero > 1200:
                    order.create_month_quote(febrero - 1200, "01/02/2025")
                else:
                    order.create_month_quote(febrero, "01/02/2025")
            if marzo > 0:
                if marzo > 1200:
                    order.create_month_quote(marzo - 1200, "01/03/2025")
                else:
                    order.create_month_quote(marzo, "01/03/2025")
            if abril > 0:
                if abril > 1200:
                    order.create_month_quote(abril - 1200, "01/04/2025")
                else:
                    order.create_month_quote(abril, "01/04/2025")
            if mayo > 0:
                if mayo > 1200:
                    order.create_month_quote(mayo - 1200, "01/05/2025")
                else:
                    order.create_month_quote(mayo, "01/05/2025")
            if junio > 0:
                if junio > 1200:
                    order.create_month_quote(junio - 1200, "01/06/2025")
                else:
                    order.create_month_quote(junio, "01/06/2025")
            if julio > 0:
                if julio > 1200:
                    order.create_month_quote(julio - 1200, "01/07/2025")
                else:
                    order.create_month_quote(julio, "01/07/2025")
            if agosto > 0:
                if agosto > 1200:
                    order.create_month_quote(agosto - 1200, "01/08/2025")
                else:
                    order.create_month_quote(agosto, "01/08/2025")
            if septiembre > 0:
                if septiembre > 1200:
                    order.create_month_quote(septiembre - 1200, "01/09/2025")
                else:
                    order.create_month_quote(septiembre, "01/09/2025")
            if octubre > 0:
                if octubre > 1200:
                    order.create_month_quote(octubre - 1200, "01/10/2025")
                else:
                    order.create_month_quote(octubre, "01/10/2025")
            if noviembre > 0:
                if noviembre > 1200:
                    order.create_month_quote(noviembre - 1200, "01/11/2025")
                else:
                    order.create_month_quote(noviembre, "01/11/2025")
            if diciembre > 0:
                order.create_month_quote(diciembre, "01/12/2025")
        else:
            error_msg = f"{procesados}\t[{contract_id}] ❌ No encontrado)"
            errores.append(error_msg)
            print(error_msg)

    except Exception as e:
        error_msg = f"[{procesados}] ❌ ERROR | {e}"
        errores.append(error_msg)
        print(error_msg)

    # Commit cada 500 registros
    commit_counter += 1
    if commit_counter >= commit_interval:
        env.cr.commit()
        commit_counter = 0

# Commit final para los registros restantes
if commit_counter > 0:
    env.cr.commit()

# Guardar errores en un archivo
if errores:
    with open(ruta_errores, 'w', encoding='utf-8') as f:
        f.write('\n'.join(errores))
    print(f"⚠️ {len(errores)} errores guardados en: {ruta_errores}")

# Resumen del proceso
print(f"✅ Proceso finalizado: {len(errores)} Errores.")
