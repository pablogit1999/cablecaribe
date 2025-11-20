# -*- coding: utf-8 -*-
import os
import re
from datetime import datetime, timedelta, date
import calendar
import openpyxl
from decimal import Decimal, ROUND_HALF_UP

def rd(value):
    return float(Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

# Inicializar los modelos
SALE = env['sale.order']
SALE_LINE = env['sale.order.line']
PARTNER = env['res.partner']
PRODUCT = env['product.product']
PAYMENT_TERM = env['account.payment.term']
JOURNAL = env['account.journal']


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
ruta_errores = os.path.join(ruta_script, 'errores_importacion.txt')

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


ESTATE_MAP = {
    'ACTIVO': 'sale',
    'ANULADO': 'cancel',
    'CORTADO': 'sale',
    'CORTESIA': 'draft',
    'POR APROBAR': 'draft',
    'POR INSTALAR': 'sale',
    'POR REINSTALAR': 'draft',
    'RECHAZADO': 'cancel',
    'RETIRADO': 'cancel',
}

ESTATE_MAP_SALE = {
    'ACTIVO': '3_progress',
    'ANULADO': '6_churn',
    'CORTADO': '8_cut',
    'CORTESIA': '3_progress',
    'POR APROBAR': '1_draft',
    'POR INSTALAR': '9_to_install',
    'POR REINSTALAR': '10_to_reinstall',
    'RECHAZADO': '12_rejected',
    'RETIRADO': '11_removed',
}

PLAN_TYPE_MAP = {
    "Internet": "simple",
    "Internet + CATV": "duo",
    "CATV": "tv",
}

CUSTOMER_TYPE_MAP = {
    "NORMAL": "standard",
    "RESIDENCIAL": "residential",
    "CORPORATIVO": "corporate",
    "CORTESIA": "other",
}

CONTRACT_TYPE_MAP = {
    "PREPAGO": "pre",
    "POSTPAGO": "post",
}

# Índices de columnas (ajusta si tu layout cambia)
IDX_CONTRACT_ID = 2
IDX_FECHA = 4
IDX_FECHA_RENOV = 5
IDX_FECHA_VENC_XLS = 11
IDX_ESTADO = 14
IDX_CLIENTE_VAT = 15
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
LATITUD = 63
LONGITUD = 64

# print('Elimninar lineas')
# # ⚠️ cuidado: esto elimina TODAS las líneas de pedidos de venta
# env['sale.order.line'].search([]).unlink()


# IDX_PERIODO = 24  # <- se espera "Mensual" o "Anual" (puedes ajustar este índice)

soporte = PRODUCT.search([('name', '=', 'Soporte')], limit=1)
tax_911 = PRODUCT.search([('name', '=', '911')], limit=1)
tax_cr = PRODUCT.search([('name', '=', 'Timbre de la Cruz Roja')], limit=1)
payment_term = PAYMENT_TERM.search([('name', '=', 'Pago inmediato')], limit=1)
journal_id = JOURNAL.search([('name', '=', 'Facturas de cliente')], limit=1)

# Procesamiento principal
for row in sheet.iter_rows(min_row=linea_proceso,
                           values_only=True):  # Empezamos desde la fila 2 para evitar encabezados
    procesados += 1
    try:
        # Obtener datos con los nombres exactos de las columnas
        contract_id = str(row[IDX_CONTRACT_ID]).strip() if row[IDX_CONTRACT_ID] is not None else ''
        fecha = excel_a_fecha(str(row[IDX_FECHA]).strip()) if row[IDX_FECHA] is not None else False
        # fecha_renovacion = excel_a_fecha(str(row[IDX_FECHA_RENOV]).strip()) if row[
        #                                                                            IDX_FECHA_RENOV] is not None else False
        fecha_vencimiento_excel = excel_a_fecha(str(row[IDX_FECHA_VENC_XLS]).strip()) if row[
                                                                                             IDX_FECHA_VENC_XLS] is not None else False
        estado = ESTATE_MAP[str(row[IDX_ESTADO]).strip()] if row[IDX_ESTADO] else False
        estado_sale = ESTATE_MAP_SALE[str(row[IDX_ESTADO]).strip()] if row[IDX_ESTADO] else False
        cliente = str(row[IDX_CLIENTE_VAT]).strip() if row[IDX_CLIENTE_VAT] else ''
        tipo_plan = PLAN_TYPE_MAP.get(str(row[IDX_TIPO_PLAN]).strip()) if row[IDX_TIPO_PLAN] else False
        tipo_cliente = CUSTOMER_TYPE_MAP.get(str(row[IDX_TIPO_CLIENTE]).strip()) if row[IDX_TIPO_CLIENTE] else False
        producto_texto = str(row[IDX_PRODUCTO]).strip() if (len(row) > IDX_PRODUCTO and row[IDX_PRODUCTO]) else ''
        quintil_texto = str(row[IDX_PRODUCTO]).strip() if (len(row) > IDX_PRODUCTO and row[IDX_PRODUCTO]) else ''
        tarifa = (to_float(row[IDX_TARIFA], 0.0))
        olt_texto = str(row[IDX_OLT]).strip() if (len(row) > IDX_OLT and row[IDX_OLT]) else ''
        router_texto = str(row[IDX_ROUTER]).strip() if (len(row) > IDX_ROUTER and row[IDX_ROUTER]) else ''
        nap_texto = str(row[IDX_NAP]).strip() if (len(row) > IDX_NAP and row[IDX_NAP]) else ''
        serial_no_texto = str(row[IDX_SERIAL_NO]).strip() if (len(row) > IDX_SERIAL_NO and row[IDX_SERIAL_NO]) else ''
        ips_texto = str(row[IDX_IPS]).strip() if (len(row) > IDX_IPS and row[IDX_IPS]) else ''
        ipv6s_texto = str(row[IDX_IPV6S]).strip() if (len(row) > IDX_IPV6S and row[IDX_IPV6S]) else ''
        macs_texto = str(row[IDX_MACS]).strip() if (len(row) > IDX_MACS and row[IDX_MACS]) else ''
        vlan_texto = str(row[IDX_VLAN]).strip() if (len(row) > IDX_VLAN and row[IDX_VLAN]) else ''
        pppoe_texto = str(row[IDX_PPPOE]).strip() if (len(row) > IDX_PPPOE and row[IDX_PPPOE]) else ''
        box_texto = str(row[IDX_BOX]).strip() if (len(row) > IDX_BOX and row[IDX_BOX]) else ''
        vineta_texto = str(row[IDX_VINETA]).strip() if (len(row) > IDX_VINETA and row[IDX_VINETA]) else ''
        precinto_texto = str(row[IDX_PRECINTO]).strip() if (len(row) > IDX_PRECINTO and row[IDX_PRECINTO]) else ''
        technology_texto = str(row[IDX_TECHNOLOGY]).strip() if (
                len(row) > IDX_TECHNOLOGY and row[IDX_TECHNOLOGY]) else ''
        type_contract_texto = CONTRACT_TYPE_MAP.get(str(row[IDX_TYPE_CONTRACT]).strip()) if row[IDX_TYPE_CONTRACT] else False
        penalidad_texto = str(row[IDX_PENALIDAD]).strip() if (len(row) > IDX_PENALIDAD and row[IDX_PENALIDAD]) else ''
        quota_texto = str(row[IDX_QUOTA]).strip() if (len(row) > IDX_QUOTA and row[IDX_QUOTA]) else ''
        saldo_texto = str(row[IDX_SALDO]).strip() if (len(row) > IDX_SALDO and row[IDX_SALDO]) else ''
        latitude = str(row[LATITUD]).strip() if (len(row) > LATITUD and row[LATITUD]) else ''
        longitude = str(row[LONGITUD]).strip() if (len(row) > LONGITUD and row[LONGITUD]) else ''

        m = re.search(r'(?i)\bquintil\s*([123])\b', quintil_texto)
        quintil_num = int(m.group(1)) if m else None
        tiene_quintil = bool(m)
        MONTO_DESCUENTO_QUINTIL = {1: 8000.0, 2: 6000.0, 3: 4000.0}
        descuento_quintil = MONTO_DESCUENTO_QUINTIL.get(quintil_num, 0.0)

        quintil_tag = f"QUINTIL {quintil_num}" if m else ''

        lista_productos = []

        product_rec = False
        product_tv = False

        # Limpia el texto (ya traes producto_texto)
        candidato = re.sub(r'(?i)quintil[\w\s:/-]*', '', producto_texto)  # quita “QUINTIL …”
        candidato = re.sub(r'[/:]', ' ', candidato)  # reemplaza / :
        candidato = re.sub(r'\s+', ' ', candidato).strip()
        candidato = re.sub(r'\bFTTH\b', '', candidato, flags=re.IGNORECASE)
        candidato = re.sub(r'\bDUO\b', '', candidato, flags=re.IGNORECASE)

        # Detecta valor + unidad (mega/mb/m o giga/gb/g)
        m_vel = re.search(r'(\d+(?:[.,]\d+)?)\s*(m|mega?s?|mb|mbps|g|giga?s?|gb|gbps)\b', candidato,
                          flags=re.IGNORECASE)
        #Buscar subscription
        sale = SALE.search([('contract_number', '=', contract_id)], limit=1)

        if not sale:
            error_msg = f"[{procesados}] ❌ ERROR | Subscripcion no encontrada {contract_id}."
            errores.append(error_msg)
            print(error_msg)
            continue

        location_vals = {'name': contract_id,
                         'active':False,
                         'parent_id': sale.partner_id.id,
                         'type': 'other',
                         'street': sale.partner_id.street,
                         'street2': sale.partner_id.street2,
                         'zip': sale.partner_id.zip,
                         'country_id': sale.partner_id.country_id.id,
                         'county_id': sale.partner_id.county_id.id,
                         'district_id': sale.partner_id.district_id.id,
                         'neighborhood_id': sale.partner_id.neighborhood_id.id,
                         'partner_latitude': latitude,
                         'partner_longitude': longitude,
                         }
        location = PARTNER.create(location_vals)
        sale.write({'location_id': location.id})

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
print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")
