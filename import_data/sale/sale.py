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
_fisica = env.ref("cr_electronic_invoice.Identificationtype_01").id
_juridica = env.ref("cr_electronic_invoice.Identificationtype_02").id
_dimex = env.ref("cr_electronic_invoice.Identificationtype_03").id
_nite = env.ref("cr_electronic_invoice.Identificationtype_04").id

distrito_dic = {
    449: ['ALEGRIA'],
    315: ['BATAN'],
    429: ['EL CAIRO'],
    358: ['FLORIDA'],
    400: ['GERMANIA'],
    230: ['LIMON'],
    234: ['MATINA'],
    316: ['MERCEDES'],
    313: ['PACUARITO'],
    361: ['POCORA'],
    232: ['SIQUIRRES']
}

ZONA_TO_ZONE_NAME = {
                'ALEGRIA': 'Alegria',
                'EL CAIRO': 'Alegria',
                'FLORIDA': 'Alegria',
                'GERMANIA': 'Alegria',
                'POCORA': 'Alegria',
                'SIQUIRRES': 'Alegria',
                'LIMON': 'Limón',
                'BATAN': 'Batan',
                'MATINA': 'Batan',
                'PACUARITO': 'Siquirres',
                'REVENTAZON': 'Siquirres',
            }

BARRIO_DICT = {
    "26 MILLAS": ["Milla 26"],
    "27 MILLAS": ["Milla 27"],
    "28 MILLAS": ["Milla 28"],
    "ALEGRIA CENTRO": ["Alegría"],
    "ALTOS GERMANIA": ["Los Altos"],
    "ASELICA": [],
    "BARRIO NUEVO": ["Barrio Nuevo", "Barrionuevo"],
    "BATAAN CENTRO": [],
    "BETANIA": ["Betania"],
    "BROOKLIN ESTE": ["Brooklin"],
    "BROOKLIN OESTE": ["Brooklin"],
    "CACAO": ["Cacao"],
    "CAIRO": ["Cairo"],
    "CALLE FRANCIA A FLORIDA": ["Francia"],
    "CALLE FUENTES": ["Fuente", "La Fuente"],
    "CALLE NUBES": ["Nubes", "Las Nubes"],
    "CALLE PEJE": ["Peje"],
    "CALLE PERAZA": ["Peraza"],
    "CALLE VUELTAS": ["Vueltas"],
    "CARIBBEAN SONG": [],
    "CARMEN": ["Carmen"],
    "CARRETERA TURRIALBA": [],
    "CENIZARO": ["Cenicero", "Ceniza", "Cenizo"],
    "CERRO ESPIRITU SANTO": ["Pueblo Santo", "Santo Cristo", "Santo Domingo"],
    "CIMARRONES": ["Cimarrones"],
    "CODELA": [],
    "COLINA": ["Colina"],
    "COOPEUTBA": ["Cooperativa"],
    "CORALES 1": ["Corales"],
    "CORALES 2": ["Corales"],
    "CORALES 3": ["Corales"],
    "COSTA RICA": [],
    "DAVAO": ["Davao"],
    "EL BAMBU": ["Bambú", "La Bambú"],
    "EL CARMEN": ["Carmen", "Alto del Carmen", "Carmen (parte)"],
    "EL CIVIL": ["Jobo Civil", "Pueblo Civil"],
    "EL COCAL": ["Cocal"],
    "EL COCO": ["Coco"],
    "EL COLEGIO": ["Colegios", "Colegios Norte", "Colonia Colegio"],
    "EL CRUCE": ["El Cruce", "Cruce"],
    "EL DESTIERRO": ["Destierro"],
    "EL QUEBRADOR": ["Quebrador", "Quebradón"],
    "EL TRIUNFO": ["Triunfo"],
    "FLORIDA": ["Florida", "San Luis (Florida)"],
    "FREEHOLD": ["Freehold"],
    "GALILEA": ["Galilea"],
    "GERMANIA": [],
    "GOLY": ["Goli"],
    "GRANO DE ORO": [],
    "HEREDIANA": ["Herediana", "Alto Herediana"],
    "IMAS": [],
    "INDIANAS": ["Indiana Dos", "Indiana Tres", "Indiana Uno"],
    "INVU NUEVO": ["INVU"],
    "INVU VIEJO": ["INVU"],
    "IROQUOIS": ["Iroquois"],
    "JACKSON": [],
    "JUAN PABLO II": [],
    "LA AMELIA": ["Amelia"],
    "LA ARGENTINA": ["Argentina"],
    "LA ESMERALDA": ["Esmeralda", "La Esmeralda", "Alto Esmeralda"],
    "LA FILA": ["Fila"],
    "LA FRANCIA": ["Francia"],
    "LA GUARIA": ["La Guaria", "Guaria"],
    "LA LOLA": ["Lola"],
    "LA PAZ": ["La Paz", "Jardines de la Paz"],
    "LA PIEDRA": ["La Piedra"],
    "LA RADIAL": [],
    "LA TRINIDAD": ["La Trinidad", "La Trinidad"],
    "LA UNION": ["La Unión", "Unión"],
    "LA VICTORIA": ["Victoria", "La Victoria"],
    "LA Y GRIEGA": ["I Griega"],
    "LA Y GRIEGA HEREDIANA": ["I Griega"],
    "LAS LOMAS": ["Lomas"],
    "LAS MERCEDES": ["Mercedes", "Las Mercedes"],
    "LAS PALMAS": ["Las Palmas", "Palmas"],
    "LIMON CENTRO": ["Limón"],
    "LOS ALMENDROS": ["Almendros"],
    "LOS CEIBOS": ["Ceibo", "Alto Ceibo", "El Ceibo"],
    "LOS COCOS": ["Coco", "El Coco"],
    "LOS LAURELES": ["Laureles"],
    "LOUISIANA": [],
    "LUZON": ["Luzón"],
    "MADRE DE DIOS": ["Madre de Dios"],
    "MANAGUITA": ["Managua"],
    "MANGAL": [],
    "MARIA AGUERO": [],
    "MARIA AUXILIADORA": ["María Auxiliadora"],
    "MATINA BOMBA": ["Matina"],
    "MATINA CENTRO": ["Matina"],
    "MATINITA 2": ["Matina"],
    "MILANO": ["Milano"],
    "MIRAFLORES BATAAN": ["Miraflores"],
    "MIRAFLORES SIQUIRRES": ["Miraflores"],
    "MONTE LIBANO": ["Monte"],
    "MONTEVERDE": ["Monteverde"],
    "MORAVIA": ["Moravia"],
    "MUCAP": [],
    "NAZARETH": ["Nazaret", "Nazareth", "Colonia Nazareth"],
    "PACUARE NUEVO": ["Pacuare", "Bajo Pacuare (norte)", "Bajo Pacuare (sur)"],
    "PACUARE VIEJO": ["Pacuare", "Bajo Pacuare (norte)", "Bajo Pacuare (sur)"],
    "PACUARITO": ["Pacuarito", "Altos de Pacuarito"],
    "PALMIRAS": ["Palmira", "Palmiras"],
    "PALMIRAS ABAJO": ["Palmira", "Palmiras"],
    "PALMIRAS ARRIBA": ["Palmira", "Palmiras"],
    "PAMBON": [],
    "PLACERES": [],
    "POCORA CENTRO": ["Pocora Sur."],
    "POCORA NORTE": ["Pocora Sur."],
    "POCORA SUR": ["Pocora Sur."],
    "PORTON IBERIA": ["Portón"],
    "PUEBLO NUEVO": ["Pueblo Nuevo"],
    "RAMAL 7": ["Ramal Siete"],
    "RIO HONDO": ["Río Hondo"],
    "ROOSEVELT": ["Roosevelt"],
    "SAN ALBERTO": ["San Alberto Nuevo", "San Alberto Viejo"],
    "SAN CARLOS PACUARITO": ["San Carlos"],
    "SAN ISIDRO": ["San Isidro"],
    "SAN LUIS DE PACUARITO": ["San Luis"],
    "SAN MARTIN": [],
    "SAN RAFAEL": [],
    "SANTA EDUVIGES": ["Santa Eduviges"],
    "SANTA EMILIA": ["Emilia", "Calle Emilia"],
    "SANTA MARTA": ["Santa Marta"],
    "SANTA ROSA": ["Santa Rosa", "Vaca (Santa Rosa)"],
    "SIGLO XXI": ["Siglo Veintiuno"],
    "SIQUIRRES CENTRO": [],
    "SIQUIRRITOS": [],
    "TOBIAS BAGLIO": [],
    "URB MERAYO": [],
    "URBA EL ESFUERZO": [],
    "URBANIZACION LOS ANGELES": ["Angeles"],
    "URBANIZACION PACUARE": ["Pacuare"],
    "VILLA BONITA": ["Bonita"],
    "WALTER CESPEDES": [],
    "ZONA BANDECO": []
}


zona_list = ['Limón', 'Alegria', 'Batan', 'Siquirres']

for zona in zona_list:
    if not env['res.partner.zone'].search([('name', '=', zona)], limit=1):
        env['res.partner.zone'].create({'name': zona})

def get_distrito_id_by_name(name):
    name = name.strip().upper()
    for key, names in distrito_dic.items():
        if name in names:
            return key
    return None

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

country_cr = env['res.country'].search([('code', '=', 'CR')], limit=1).id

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
        razon_social = str(row[IDX_RAZON_SOCIAL]).strip() if row[IDX_RAZON_SOCIAL] else ''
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

        if m_vel:
            valor_str = m_vel.group(1)  # ej. "15" o "1.5"
            unidad_raw = m_vel.group(2).lower()
            unidad = 'G' if unidad_raw.startswith('g') else 'M'

            # Normaliza número a variantes "1.5" y "1_5"
            valor_dot = valor_str.replace(',', '.')
            valor_us = valor_dot.replace('.', '_')

            # Ajustamos la búsqueda para detectar correctamente el valor con la unidad
            variantes = [
                f"Plan {valor_dot}{unidad}", f"Plan {valor_us}{unidad}",
                f"{valor_dot}{unidad}", f"{valor_dot} {unidad}",
                f"{valor_us}{unidad}", f"{valor_us} {unidad}",
                f"{valor_dot}{unidad}-", f"{valor_dot}{unidad}_",
                f"{valor_us}{unidad}-", f"{valor_us}{unidad}_",
            ]

            for v in variantes:
                product_rec = PRODUCT.search([('sale_ok', '=', True), ('name', 'ilike', v)], limit=1)
                if product_rec:
                    break

            # Fallback: número + letra (AND)
            if not product_rec:
                product_rec = PRODUCT.search([
                    ('sale_ok', '=', True),
                    ('name', 'ilike', valor_dot),
                    ('name', 'ilike', unidad),
                ], limit=1)
        # Si el texto contiene "basico" o "tv", asigna un producto específico
        if 'basico' in producto_texto.lower() or tipo_plan == 'duo':
            product_tv = PRODUCT.search([('name', 'ilike', 'Plan SOLOTV')], limit=1)

        if not product_rec and tipo_plan == 'duo':
            product_rec = PRODUCT.search([('name', '=', 'Plan 10M')], limit=1)

        # Validación: identificación (VAT) obligatoria
        if not cliente:
            error_msg = f"[{procesados}] ❌ ERROR | Fila sin identificación (VAT), no se puede crear la orden."
            errores.append(error_msg)
            print(error_msg)
            continue

        # Buscar partner por VAT
        partner = PARTNER.search([('vat', '=', cliente)], limit=1)

        # Obtener valores de provincia, ciudad, distrito, zona, barrio (por código)
        provincia_codigo = str(row[25]).strip() if row[25] else ''
        ciudad_codigo = str(row[26]).strip() if row[26] else ''
        distrito_codigo = str(row[28]).strip() if row[28] else ''
        zona_codigo_raw = str(row[28]).strip().upper() if row[28] else ''
        barrio_codigo = str(row[29]).strip() if row[29] else ''
        barrio_valores = BARRIO_DICT.get(barrio_codigo, [])

        distrito_obj = county_obj = state_obj = country_obj = False

        # --- Zona / zone_id ---
        zone_rec = False
        zone_name = ZONA_TO_ZONE_NAME.get(zona_codigo_raw)
        if zone_name:
            zone_rec = env['res.partner.zone'].search(
                [('name', '=', zone_name)],
                limit=1
            )

        # --- Distrito / county / state / country ---
        if distrito_codigo:
            if distrito_codigo == 'Sin parroquia':
                distrito_codigo = ciudad_codigo

            distrito_id = get_distrito_id_by_name(distrito_codigo)
            distrito_obj = env['res.country.district'].browse(distrito_id) if distrito_id else False

            if not distrito_obj and distrito_codigo.upper() == 'REVENTAZON':
                distrito_obj = env['res.country.district'].search(
                    [('name', 'ilike', 'Reventazón')],
                    limit=1
                )

            county_obj = distrito_obj.county_id if distrito_obj else False
            state_obj = county_obj.state_id if county_obj else False
            country_obj = state_obj.country_id if state_obj else False

        if distrito_obj:
            barrio_valores = env['res.country.neighborhood'].search([('name', 'in', barrio_valores), ('district_id', '=', distrito_obj.id)], limit=1)

            # Crear barrio solo si no existe, y solo si tiene nombre válido
            if not barrio_valores:

                # Validar nombre del barrio
                nombre_barrio = barrio_codigo.strip() if barrio_codigo else ""
                if not nombre_barrio or nombre_barrio.lower() == "sin nombre":
                    # No crear barrio si el nombre no es válido
                    barrio_valores = False
                else:
                    Neighborhood = env['res.country.neighborhood']
                    existente = Neighborhood.search([
                        ('name', '=', nombre_barrio),
                        ('district_id', '=', distrito_obj.id)
                    ], limit=1)

                    if existente:
                        barrio_valores = existente
                    else:
                        barrio_valores = Neighborhood.create({
                            'name': nombre_barrio,
                            'district_id': distrito_obj.id,
                            'code': '00'
                        })
                        print('Barrio creado:', barrio_valores.name)

        # --- Tipo de identificación ---
        if len(cliente) == 9:
            identificacion_ruc = _fisica
        elif len(cliente) == 10:
            identificacion_ruc = _juridica
        elif len(cliente) in [11, 12]:
            identificacion_ruc = _dimex
        else:
            identificacion_ruc = _nite

        nacimiento = excel_a_fecha(str(row[17]).strip()) if row[17] else False

        partner_vals = {
            'name': razon_social,
            'vat': cliente,
            'identification_id': identificacion_ruc,
            'street': str(row[34]).strip() if row[34] else '',
            'street2': str(row[35]).strip() if row[35] else '',
            'district_id': distrito_obj.id if distrito_obj else False,
            'neighborhood': barrio_codigo,
            'neighborhood_id': barrio_valores.id if barrio_valores else False,
            'county_id': county_obj.id if county_obj else False,
            'state_id': state_obj.id if state_obj else False,
            'country_id': country_obj.id if country_obj else country_cr,
            'zone_id': zone_rec.id if zone_rec else False,
            'email': str(row[36]).strip() if row[36] else '',
            'phone': str(row[37]).strip() if row[37] else '',
            'mobile': str(row[38]).strip() if row[38] else '',
            'comment': str(row[2]).strip() if row[2] else '',
            'partner_latitude': to_float(row[63], 0.0) if len(row) > 63 else 0.0,
            'partner_longitude': to_float(row[64], 0.0) if len(row) > 64 else 0.0,
            'active': True,
            'lang': 'es_CR',
            'birthdate_date': nacimiento or False,
            'customer_rank': 1,
            'quintil_id': env['cable.caribe.quintil'].search(
                [('name', '=', quintil_tag)],
                limit=1
            ).id if quintil_tag else False,
            'quintil_flag': True if quintil_tag else False,
        }

        # Crear o actualizar el partner
        if partner:
            partner.write(partner_vals)
            updated_total += 1
            print(f"[{procesados}] 🔄 ACTUALIZADO Partner {cliente} ({razon_social})")
        else:
            partner = PARTNER.create(partner_vals)
            created_total += 1
            print(f"[{procesados}] 🆕 CREADO Partner {cliente} ({razon_social})")

        # --- date_order como datetime (12:00 del día) ---
        date_order_dt = False
        if fecha:
            date_order_dt = datetime(fecha.year, fecha.month, fecha.day, 12, 0, 0)


        validity_date = False

        if fecha:
            same_month_next_year = date(fecha.year + 1, fecha.month, 1)
            validity_date = ultimo_dia_mes(same_month_next_year)
        if fecha_vencimiento_excel:
            validity_date = fecha_vencimiento_excel

        plan_rec = env['sale.subscription.plan'].search([('name', '=', 'Mensual')], limit=1)
        plan_name = product_rec.name if product_rec else (product_tv.name if product_tv else False)
        if plan_name:
            sale_plan_id = env['smartolt.plan'].search([('name', '=', plan_name)], limit=1)
        else:
            sale_plan_id = False

        # Diccionario para sale.order (sin líneas) — estado se queda en borrador
        order_vals = {
            'company_id': env.user.company_id.id,
            'partner_id': partner.id if partner else False,
            'state': 'draft' or estado,
            'subscription_state': estado_sale,
            'contract_number': contract_id or False,
            # 'renewal_date': fecha_renovacion or False,
            'plan_type': tipo_plan or 'simple',
            'customer_type': tipo_cliente or 'standard',
            'plan_id': plan_rec.id if plan_rec else False,
            'contract_date': date_order_dt or False,
            # 'validity_date': validity_date or False,
            # 'courtesy': tipo_cliente == 'other',
            'sale_plan_id': sale_plan_id.id if sale_plan_id else False,
            'quintil_flag': tiene_quintil,
            'quintil_id': env['cable.caribe.quintil'].search([('name', '=', quintil_tag)],
                                                       limit=1).id if tiene_quintil else False,
            'description': producto_texto,
            # campos adicionales aquí
            'olt': olt_texto.replace('<br>', ''),
            'router': router_texto.replace('<br>', ''),
            # 'nap': nap_texto.replace('<br>', ''),
            'nap': box_texto.replace('<br>', ''),
            'serial_no': serial_no_texto.replace('<br>', ''),
            'ips': ips_texto.replace('<br>', ''),
            'ipv6s': ipv6s_texto.replace('<br>', ''),
            'macs': macs_texto.replace('<br>', ''),
            'vlan': vlan_texto.replace('<br>', ''),
            'pppoe': pppoe_texto.replace('<br>', ''),
            'box': box_texto.replace('<br>', ''),
            'vineta': vineta_texto.replace('<br>', ''),
            'precinto': precinto_texto.replace('<br>', ''),
            'technology': technology_texto.replace('<br>', ''),
            'type_contract': type_contract_texto.replace('<br>', ''),
            'end_date': fecha_vencimiento_excel,
            'penalidad': penalidad_texto.replace(' ', ''),
            'payment_term_id': payment_term.id if payment_term else False,
            'journal_id': journal_id.id if journal_id else False,
            'activated': True if estado_sale == '3_progress' else False,
            'next_invoice_date': (datetime.now().date().replace(day=calendar.monthrange(datetime.now().year, datetime.now().month)[1]) + timedelta(days=1)),
            'quote_due': quota_texto.replace(' ', '') if quota_texto else False,
            'balance_payment': saldo_texto.replace(' ', '') if saldo_texto else False,
            'invoice_status': 'no',
            'was_imported': True,
        }

        # Crear o actualizar por contract_id (si viene)
        order = False
        if contract_id:
            order = SALE.search([('contract_number', '=', contract_id)], limit=1)

        if order:
            order.write({'state': 'draft'})
            order.write(order_vals)
            order.write({'subscription_state': estado_sale})
            updated_total += 1
            print(f"[{procesados}] 🔄 ACTUALIZADO Contrato {contract_id} (VAT {cliente})")
        else:
            order = SALE.create(order_vals)
            order.write({'subscription_state': estado_sale})  # actualizar estado después de crear
            created_total += 1
            print(f"[{procesados}] 🆕 CREADO Contrato {contract_id or order.name} (VAT {cliente})")

        line_vals = []

        total_internet = 0
        total_tv = 0
        precio_soporte = 0
        precio = 0
        total_quintil = 0
        diferencia = 0
        # print('------------>', product_rec, product_tv)
        if product_rec or product_tv:
            if tipo_plan == 'tv' and product_tv:
                soporte_sin_imp = (tarifa * 0.25)
                precio_soporte = rd(soporte_sin_imp / 1.13)
                total = tarifa - soporte_sin_imp
                total_tv = rd(total / 1.13)
                iva = (precio_soporte + total_tv) * 1.13

                if iva != tarifa:
                    diferencia = rd(tarifa - iva)


                line_vals.append(
                    {
                        'product_id': product_tv.id,
                        'name': product_tv.name,
                        'product_uom_qty': 1.0,
                        'product_uom': product_tv.uom_id.id,
                        'price_unit': total_tv + diferencia,
                    }
                )

                line_vals.append(
                    {
                        'product_id': soporte.id,
                        'name': soporte.name,
                        'product_uom_qty': 1.0,
                        'product_uom': soporte.uom_id.id,
                        'price_unit': precio_soporte,
                    }
                )

            if tipo_plan == 'simple' and product_rec:
                if product_rec.id not in [22, 15]:
                    soporte_sin_imp = (tarifa + descuento_quintil) * 0.22
                    precio_soporte = soporte_sin_imp / 1.13
                    total = tarifa - soporte_sin_imp - descuento_quintil
                    total_internet = (total * 0.984749500) / 1.13

                    line_vals.append(
                        {
                            'product_id': product_rec.id,
                            'name': product_rec.name + (f" Con {quintil_tag}" if tiene_quintil else ""),
                            'product_uom_qty': 1.0,
                            'product_uom': product_rec.uom_id.id,
                            'price_unit': total_internet,
                        }
                    )

                    line_vals.append(
                        {
                            'product_id': soporte.id,
                            'name': soporte.name,
                            'product_uom_qty': 1.0,
                            'product_uom': soporte.uom_id.id,
                            'price_unit': precio_soporte,
                        }
                    )

                    line_vals.append(
                        {
                            'product_id': tax_cr.id,
                            'name': tax_cr.name,
                            'product_uom_qty': 1.0,
                            'product_uom': soporte.uom_id.id,
                            'price_unit': total_internet * 0.01,
                        }
                    )

                    line_vals.append(
                        {
                            'product_id': tax_911.id,
                            'name': tax_911.name,
                            'product_uom_qty': 1.0,
                            'product_uom': product_rec.uom_id.id,
                            'price_unit': total_internet * 0.0075,
                        }
                    )

            if tipo_plan == 'duo':
                soporte_sin_imp = ((tarifa + descuento_quintil) * 0.168756027000964)
                precio_soporte = soporte_sin_imp / 1.13
                total = tarifa - soporte_sin_imp - descuento_quintil

                total_tv = (total * 0.68954) / 1.13
                total_internet = (total * 0.3057254) / 1.13

                line_vals.append(
                    {
                        'product_id': product_rec.id,
                        'name': product_rec.name + (f" Con {quintil_tag}" if tiene_quintil else ""),
                        'product_uom_qty': 1.0,
                        'product_uom': product_rec.uom_id.id,
                        'price_unit': total_internet + total_tv,
                    }
                )

                line_vals.append(
                    {
                        'product_id': soporte.id,
                        'name': soporte.name,
                        'product_uom_qty': 1.0,
                        'product_uom': soporte.uom_id.id,
                        'price_unit': precio_soporte,
                    }
                )

                line_vals.append(
                    {
                        'product_id': tax_cr.id,
                        'name': tax_cr.name,
                        'product_uom_qty': 1.0,
                        'product_uom': soporte.uom_id.id,
                        'price_unit': total_internet * 0.01,
                    }
                )

                line_vals.append(
                    {
                        'product_id': tax_911.id,
                        'name': tax_911.name,
                        'product_uom_qty': 1.0,
                        'product_uom': product_rec.uom_id.id,
                        'price_unit': total_internet * 0.0075,
                    }
                )

            if tipo_plan == 'simple' and product_rec:
                if product_rec.id in [22, 15]:
                    soporte_sin_imp = ((tarifa + descuento_quintil) * 0.22)
                    precio_soporte = soporte_sin_imp / 1.13
                    total = tarifa - soporte_sin_imp - descuento_quintil
                    total_internet = (total * 0.984749500) / 1.13

                    if descuento_quintil != 0 or tarifa < 10000:
                        total_internet = 10000 - descuento_quintil

                    line_vals.append(
                        {
                            'product_id': product_rec.id,
                            'name': product_rec.name + (f" Con {quintil_tag}" if tiene_quintil else ""),
                            'product_uom_qty': 1.0,
                            'product_uom': product_rec.uom_id.id,
                            'price_unit': total_internet,
                        }
                    )

                    if descuento_quintil == 0:
                        line_vals.append(
                            {
                                'product_id': soporte.id,
                                'name': soporte.name,
                                'product_uom_qty': 1.0,
                                'product_uom': soporte.uom_id.id,
                                'price_unit': precio_soporte,
                            }
                        )

                    line_vals.append(
                        {
                            'product_id': tax_cr.id,
                            'name': tax_cr.name,
                            'product_uom_qty': 1.0,
                            'product_uom': soporte.uom_id.id,
                            'price_unit': total_internet * 0.01,
                        }
                    )

                    line_vals.append(
                        {
                            'product_id': tax_911.id,
                            'name': tax_911.name,
                            'product_uom_qty': 1.0,
                            'product_uom': product_rec.uom_id.id,
                            'price_unit': total_internet * 0.0075,
                        }
                    )

            order.write({'order_line': [(5, 0, 0)] + [(0, 0, l) for l in line_vals]})
            order.write({'state': estado})
            if not line_vals:
                error_msg = f"[{procesados}] ❌ ERROR | No se pudo identificar producto desde: '{producto_texto}'."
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
print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")
