# -*- coding: utf-8 -*-
import os
from datetime import datetime, timedelta, date  # <-- necesario para excel_a_fecha y date_order
import re
import openpyxl


# Inicializar los modelos
SALE = env['sale.order']
SALE_LINE = env['sale.order.line']
PARTNER = env['res.partner']
PRODUCT = env['product.product']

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
    s = re.sub(r'[^\d.,-]', '', s)           # quita moneda/espacios
    if s.count(',') == 1 and s.count('.') == 0:
        s = s.replace(',', '.')              # 1.234,56 -> 1234.56
    elif s.count('.') > 1 and s.count(',') == 0:
        s = s.replace('.', '')               # 1.234.567 -> 1234567
    elif s.count(',') > 1 and s.count('.') == 0:
        s = s.replace(',', '')               # 1,234,567 -> 1234567
    try:
        return float(s)
    except:
        return default

# uso:
tarifa = to_float(row[IDX_TARIFA], 0.0)


ESTATE_MAP = {
    'ACTIVO': 'sale',
    'ANULADO': 'cancel',
    'CORTADO': 'cut',
    'CORTESIA': 'draft',
    'POR APROBAR': 'draft',
    'POR INSTALAR': 'to_install',
    'POR REINSTALAR': 'to_reinstall',
    'RECHAZADO': 'rejected',
    'RETIRADO': 'removed',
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

# IDX_PERIODO = 24  # <- se espera "Mensual" o "Anual" (puedes ajustar este índice)

# Procesamiento principal
for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar encabezados
    procesados += 1
    try:
        # Obtener datos con los nombres exactos de las columnas
        contract_id = str(row[IDX_CONTRACT_ID]).strip() if row[IDX_CONTRACT_ID] is not None else ''
        fecha = excel_a_fecha(str(row[IDX_FECHA]).strip()) if row[IDX_FECHA] is not None else False
        fecha_renovacion = excel_a_fecha(str(row[IDX_FECHA_RENOV]).strip()) if row[IDX_FECHA_RENOV] is not None else False
        fecha_vencimiento_excel = excel_a_fecha(str(row[IDX_FECHA_VENC_XLS]).strip()) if row[IDX_FECHA_VENC_XLS] is not None else False
        estado = ESTATE_MAP[str(row[IDX_ESTADO]).strip()] if row[IDX_ESTADO] else False
        cliente = str(row[IDX_CLIENTE_VAT]).strip() if row[IDX_CLIENTE_VAT] else ''
        tipo_plan = PLAN_TYPE_MAP.get(str(row[IDX_TIPO_PLAN]).strip()) if row[IDX_TIPO_PLAN] else False
        tipo_cliente = CUSTOMER_TYPE_MAP.get(str(row[IDX_TIPO_CLIENTE]).strip()) if row[IDX_TIPO_CLIENTE] else False
        producto_texto = str(row[IDX_PRODUCTO]).strip() if (len(row) > IDX_PRODUCTO and row[IDX_PRODUCTO]) else ''
        quintil_texto = str(row[IDX_PRODUCTO]).strip() if (len(row) > IDX_PRODUCTO and row[IDX_PRODUCTO]) else ''
        tarifa = float(str(row[IDX_TARIFA]).replace(',', '.')) if row[IDX_TARIFA] not in (None, '') else 0.0

        # print('--------------------_>', tarifa)

        m = re.search(r'(?i)\bquintil\s*([123])\b', quintil_texto)
        quintil_num = int(m.group(1)) if m else None
        tiene_quintil = bool(m)
        DESCUENTO_POR_QUINTIL = {1: 40.0, 2: 60.0, 3: 80.0}
        descuento_quintil = DESCUENTO_POR_QUINTIL.get(quintil_num, 0.0)
        quintil_tag = f"QUINTIL {quintil_num}" if m else ''

        product_rec = False

        # Limpia el texto (ya traes producto_texto)
        candidato = re.sub(r'(?i)quintil[\w\s:/-]*', '', producto_texto)  # quita “QUINTIL …”
        candidato = re.sub(r'[/:]', ' ', candidato)  # reemplaza / :
        candidato = re.sub(r'\s+', ' ', candidato).strip()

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

            # Intenta varias formas comunes que aparecen en tus nombres
            variantes = [
                f"{valor_dot}{unidad}", f"{valor_dot} {unidad}",
                f"{valor_us}{unidad}", f"{valor_us} {unidad}",
                f"Plan {valor_dot}{unidad}", f"Plan {valor_us}{unidad}",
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

        # Último fallback: busca por el texto limpio completo
        if not product_rec and candidato:
            product_rec = PRODUCT.search([('sale_ok', '=', True), ('name', 'ilike', candidato)], limit=1)

        # print('--------------------->', product_rec.name if product_rec else 'No encontrado', '<---------------------')

        # Validación: identificación (VAT) obligatoria
        if not cliente:
            error_msg = f"[{procesados}] ❌ ERROR | Fila sin identificación (VAT), no se puede crear la orden."
            errores.append(error_msg)
            print(error_msg)
            continue

        # Buscar partner por VAT
        partner = PARTNER.search([('vat', '=', cliente)], limit=1)
        if not partner:
            error_msg = f"[{procesados}] ❌ ERROR | Partner no encontrado para VAT {cliente}."
            errores.append(error_msg)
            print(error_msg)
            continue

        # --- date_order como datetime (12:00 del día) ---
        date_order_dt = False
        if fecha:
            date_order_dt = datetime(fecha.year, fecha.month, fecha.day, 12, 0, 0)

        # --- "hasta" (validity_date): último día del mismo mes del año siguiente ---
        validity_date = False
        if fecha:
            same_month_next_year = date(fecha.year + 1, fecha.month, 1)
            validity_date = ultimo_dia_mes(same_month_next_year)
        # Si Excel trae un vencimiento, lo respetamos (si no quieres, comenta esta línea)
        if fecha_vencimiento_excel:
            validity_date = fecha_vencimiento_excel


        plan_rec = PlanModel.search([('name', '=', 'Mensual')], limit=1)


        # Diccionario para sale.order (sin líneas) — estado se queda en borrador
        order_vals = {
            'company_id': env.user.company_id.id,
            'partner_id': partner.id,
            'state': 'draft',
            'contract_id': contract_id or False,
            'renewal_date': fecha_renovacion or False,
            'plan_type': tipo_plan or 'simple',
            'customer_type': tipo_cliente or 'standard',
            'plan_id': plan_rec.id,
            'date_order': date_order_dt or False,
            'validity_date': validity_date or False,
            'courtesy': tipo_cliente == 'other',
            'quintil_flag': tiene_quintil,
            'quintil_id': env['cc.isp.quintil'].search([('name', '=', quintil_tag)], limit=1).id if tiene_quintil else False,
        }

        # Crear o actualizar por contract_id (si viene)
        order = False
        if contract_id:
            order = SALE.search([('contract_id', '=', contract_id)], limit=1)

        if order:
            order.write(order_vals)
            updated_total += 1
            print(f"[{procesados}] 🔄 ACTUALIZADO Contrato {contract_id} (VAT {cliente})")
        else:
            order = SALE.create(order_vals)
            created_total += 1
            print(f"[{procesados}] 🆕 CREADO Contrato {contract_id or order.name} (VAT {cliente})")

        if product_rec:
            line_vals = {
                'product_id': product_rec.id,
                'name': producto_texto or product_rec.name,
                'product_uom_qty': 1.0,
                'product_uom': product_rec.uom_id.id,
                'price_unit': tarifa,
                'discount': descuento_quintil if tiene_quintil else 0.0,  # 40/60/80 o 0
            }
            # Borrar líneas existentes y dejar solo la nueva
            order.write({'order_line': [(5, 0, 0), (0, 0, line_vals)]})
        else:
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
