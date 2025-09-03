# -*- coding: utf-8 -*-
import os
from dataclasses import fields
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
    s = re.sub(r'[^\d.,-]', '', s)      # quita símbolo de moneda, espacios
    if s.count(',') == 1 and s.count('.') == 0:
        s = s.replace(',', '.')         # 123,45 -> 123.45
    elif s.count('.') > 1 and s.count(',') == 0:
        s = s.replace('.', '')          # 1.234.567 -> 1234567
    elif s.count(',') > 1 and s.count('.') == 0:
        s = s.replace(',', '')          # 1,234,567 -> 1234567
    try:
        return float(s)
    except:
        return default

# uso:
# tarifa = to_float(row[IDX_TARIFA], 0.0)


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
    "Internet": "internet",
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

# print('Elimninar lineas')
# # ⚠️ cuidado: esto elimina TODAS las líneas de pedidos de venta
# env['sale.order.line'].search([]).unlink()


# IDX_PERIODO = 24  # <- se espera "Mensual" o "Anual" (puedes ajustar este índice)

soporte = PRODUCT.search([('name', '=', 'Soporte')], limit=1)
tax_911 = PRODUCT.search([('name', '=', 'Otros Cargos')], limit=1)
tax_cr = PRODUCT.search([('name', '=', 'Timbre de la Cruz Roja')], limit=1)

# Procesamiento principal
for row in sheet.iter_rows(min_row=linea_proceso, values_only=True):  # Empezamos desde la fila 2 para evitar encabezados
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
        tarifa = (to_float(row[IDX_TARIFA], 0.0))

        m = re.search(r'(?i)\bquintil\s*([123])\b', quintil_texto)
        quintil_num = int(m.group(1)) if m else None
        tiene_quintil = bool(m)
        MONTO_DESCUENTO_QUINTIL = {1: 8000.0, 2: 6000.0, 3: 4000.0}
        descuento_quintil = MONTO_DESCUENTO_QUINTIL.get(quintil_num, 0.0)

        quintil_tag = f"QUINTIL {quintil_num}" if m else ''

        precio_base = (tarifa + descuento_quintil) / 1.1475 if tiene_quintil else (tarifa / 1.1475)

        precio_base2 = (tarifa + descuento_quintil) / 1.13 if tiene_quintil else (tarifa / 1.13)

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
        if 'basico' in producto_texto.lower():
            product_tv = PRODUCT.search([('name', 'ilike', 'Plan SOLOTV')], limit=1)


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

        plan_rec = env['sale.subscription.plan'].search([('name', '=', 'Mensual')], limit=1)
        plan_name = product_rec.name if product_rec else (product_tv.name if product_tv else False)
        sale_plan_id = env['cc.isp.plan'].search([('name', '=', plan_name)], limit=1)

        # Diccionario para sale.order (sin líneas) — estado se queda en borrador
        order_vals = {
            'company_id': env.user.company_id.id,
            'partner_id': partner.id,
            'state': 'draft',
            'contract_id': contract_id or False,
            'renewal_date': fecha_renovacion or False,
            'plan_type': tipo_plan or 'internet',
            'customer_type': tipo_cliente or 'standard',
            'plan_id': plan_rec.id,
            'date_order': date_order_dt or False,
            'validity_date': validity_date or False,
            'courtesy': tipo_cliente == 'other',
            'sale_plan_id': sale_plan_id,
            'quintil_flag': tiene_quintil,
            'quintil_id': env['cc.isp.quintil'].search([('name', '=', quintil_tag)], limit=1).id if tiene_quintil else False,
            'description': producto_texto,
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

        line_vals = []

        total_internet = 0
        total_tv = 0
        precio_soporte = 0
        precio = 0
        total_quintil = 0

        if tipo_plan == 'tv':
            soporte_sin_imp = (tarifa * 0.25)
            precio_soporte = soporte_sin_imp / 1.13
            total = tarifa - soporte_sin_imp
            total_tv = total / 1.13

            line_vals.append(
                {
                    'product_id': product_tv.id,
                    'name': product_tv.name,
                    'product_uom_qty': 1.0,
                    'product_uom': product_tv.uom_id.id,
                    'price_unit': total_tv,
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

        if tipo_plan == 'internet':
            if product_rec.id not in [22, 15]:
                soporte_sin_imp = ((tarifa + descuento_quintil) * 0.22)
                precio_soporte = soporte_sin_imp  / 1.13
                total = tarifa - soporte_sin_imp - descuento_quintil
                total_internet  = (total * 0.984749500) / 1.13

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
                    'price_unit': total_internet,
                }
            )

            line_vals.append(
                {
                    'product_id': product_tv.id,
                    'name': product_tv.name,
                    'product_uom_qty': 1.0,
                    'product_uom': product_tv.uom_id.id,
                    'price_unit': total_tv,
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

        if tipo_plan == 'internet' and product_rec:
            if product_rec.id in [22, 15]:

                total = 10000 - descuento_quintil
                total_internet = total / 1.13

                line_vals.append(
                    {
                        'product_id': product_rec.id,
                        'name': product_rec.name + (f" Con {quintil_tag}" if tiene_quintil else ""),
                        'product_uom_qty': 1.0,
                        'product_uom': product_rec.uom_id.id,
                        'price_unit': total,
                    }
                )

                line_vals.append(
                    {
                        'product_id': tax_cr.id,
                        'name': tax_cr.name,
                        'product_uom_qty': 1.0,
                        'product_uom': soporte.uom_id.id,
                        'price_unit': total * 0.01,
                    }
                )

                line_vals.append(
                    {
                        'product_id': tax_911.id,
                        'name': tax_911.name,
                        'product_uom_qty': 1.0,
                        'product_uom': product_rec.uom_id.id,
                        'price_unit': total * 0.0075,
                    }
                )

        # if tiene_quintil and descuento_quintil:
        #     # Busca un producto de tipo "Descuento" fijo previamente definido en tu catálogo
        #     descuento_product = env['product.product'].search([('default_code', '=', 'QUINTIL')],limit=1)
        #     if descuento_product:
        #         line_vals_descuento = {
        #             'product_id': descuento_product.id,
        #             'name': f"Descuento {quintil_tag}",
        #             'product_uom_qty': 1.0,
        #             'product_uom': descuento_product.uom_id.id,
        #             'price_unit': -descuento_quintil,  # negativo para restar del total
        #         }
        #         line_vals.append(line_vals_descuento)

        order.write({'order_line': [(5, 0, 0)] + [(0, 0, l) for l in line_vals]})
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
