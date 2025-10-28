import os

import openpyxl
import pandas as pd
from datetime import datetime, timedelta, date
import re

# Inicializar el modelo PARTNER
PARTNER = env['res.partner']

# Solicitar el nombre del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. proveedores.xlsx): ").strip()

# Solicitar si es cliente o proveedor
tipo_entidad = input("👤 ¿Deseas importar como 1=Cliente o 2=Proveedor?: ").strip()

country_cr = env['res.country'].search([('code', '=', 'CR')], limit=1).id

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


def get_distrito_id_by_name(name):
    name = name.strip().upper()
    for key, names in distrito_dic.items():
        if name in names:
            return key
    return None


# Validar tipo de entidad
if tipo_entidad not in ['1', '2']:
    raise ValueError("Solo puedes ingresar 1 (cliente) o 2 (proveedor)")

# Determinar si es cliente o proveedor
es_cliente = tipo_entidad == '1'
es_proveedor = tipo_entidad == '2'

# Ruta del archivo
ruta_script = os.path.dirname(os.path.abspath(__file__))
ruta_xlsx = os.path.join(ruta_script, nombre_archivo)

# Verificar si el archivo existe
if not os.path.exists(ruta_xlsx):
    raise FileNotFoundError(f"El archivo {nombre_archivo} no se encuentra en la ruta especificada.")

# Cargar el archivo XLSX
wb = openpyxl.load_workbook(ruta_xlsx)
sheet = wb.active  # Obtener la hoja activa

# Inicializar variables y contadores
errores = []
procesados = 0
created_total = 0
updated_total = 0
commit_interval = 500  # Número de registros para hacer commit
commit_counter = 0  # Contador de registros procesados para el commit
contactos_creados = []  # Lista para almacenar los contactos creados o actualizados

# Definir la ruta de errores
ruta_errores = os.path.join(ruta_script, 'errores_importacion.txt')  # Definir la ruta del archivo de errores

# Referencias en Odoo para Costa Rica
_fisica = env.ref("cr_electronic_invoice.Identificationtype_01").id
_juridica = env.ref("cr_electronic_invoice.Identificationtype_02").id
_dimex = env.ref("cr_electronic_invoice.Identificationtype_03").id
_nite = env.ref("cr_electronic_invoice.Identificationtype_04").id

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

# Buscar si ya existe Reventazón
# Buscar el cantón donde va Reventazón
county_obj = env['res.country.district'].search([('name', 'ilike', 'Reventazón')], limit=1)

if not county_obj:
    # Si no existe, puedes crearlo (solo si sabes la provincia/state correcta)
    state_obj = env['res.country.county'].search([('name', 'ilike', 'Siquirres')], limit=1)  # ejemplo
    county_obj = env['res.country.district'].create({
        'code': '07',
        'name': 'Reventazón',
        'county_id': state_obj.id
    })
    env.cr.commit()  # Hacer commit para que exista antes de crear el distrito


# Commit para asegurar que existe antes de procesar el Excel
for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar los encabezados
    procesados += 1
    try:
        # Obtener datos con los nombres exactos de las columnas
        razon_social = str(row[2]).strip()  # Nombre Completos
        nombre_comercial = str(row[2]).strip()  # Nombre Comercial
        direccion = str(row[14]).strip()  # Direccion
        direccion2 = str(row[15]).strip()  # Direccion
        correo = str(row[16]).strip()  # Email
        latitud = float(row[17]) if pd.notna(row[17]) else 0
        longitud = float(row[18]) if pd.notna(row[18]) else 0
        nacimiento = excel_a_fecha((row[19]).strip())  # Fecha de Nacimiento
        quintil_texto = str(row[44]).strip() if (len(row) > 44 and row[44]) else ''

        m = re.search(r'(?i)\bquintil\s*([123])\b', quintil_texto)
        quintil_num = int(m.group(1)) if m else None

        quintil_tag = f"QUINTIL {quintil_num}" if m else ''

        # Asegurarse de que ruc y cedula sean cadenas de texto y manejar casos de NaN
        ruc_value = str(row[0]).strip() if pd.notna(row[0]) else ''

        # Si el RUC no está lleno, ignorar este registro
        if not ruc_value:
            continue

        # Obtener valores de provincia, ciudad y distrito (por código)
        provincia_codigo = str(row[11])  # Provincia: Número
        ciudad_codigo = str(row[12])  # Ciudad: Número
        distrito_codigo = str(row[13])  # Distrito: Número

        distrito_obj = None
        county_obj = None
        state_obj = None
        country_obj = None

        if distrito_codigo:
            if distrito_codigo == 'Sin parroquia':
                distrito_codigo = ciudad_codigo
            distrito_id = get_distrito_id_by_name(distrito_codigo)
            distrito_obj = env['res.country.district'].browse(distrito_id) if distrito_id else None
            if not distrito_obj and distrito_codigo == 'REVENTAZON':
                distrito_obj = env['res.country.district'].search([('name', 'ilike', 'Reventazón')], limit=1)
            county_obj = distrito_obj.county_id if distrito_obj else ''
            state_obj = county_obj.state_id if county_obj else ''
            country_obj = state_obj.country_id if state_obj else ''

        # Crear el contacto con RUC si está presente
        if len(ruc_value) == 9:
            identificacion_ruc = _fisica
        elif len(ruc_value) == 10:
            identificacion_ruc = _juridica
        elif len(ruc_value) in [11, 12]:
            identificacion_ruc = _dimex
        else:
            identificacion_ruc = _nite


        partner_data = {
            'name': razon_social,
            'vat': ruc_value,
            'identification_id': identificacion_ruc,
            'street': direccion,
            'street2': direccion2,
            'district_id': distrito_obj.id if distrito_obj else False,
            'county_id': county_obj.id if county_obj else False,
            'state_id': state_obj.id if state_obj else False,
            'country_id': country_obj.id if country_obj else country_cr,
            'email': correo,
            'phone': str(row[7]).strip(),  # Telefono
            'mobile': str(row[8]).strip() or '',
            'comment': str(row[9]).strip() or '',  # Contrato
            'partner_latitude': latitud,
            'partner_longitude': longitud,
            'active': True,
            'lang': 'es_CR',
            'birthdate_date': nacimiento if nacimiento else False,
            'customer_rank': 1 if es_cliente else 0,
            'supplier_rank': 1 if es_proveedor else 0,
            'quintil_id': env['cc.isp.quintil'].search([('name', '=', quintil_tag)],
                                                       limit=1).id if quintil_tag else False,
            'quintil_flag': True if quintil_tag else False,
        }

        partner = PARTNER.search([('vat', '=', ruc_value)], limit=1)
        if partner:
            partner.write(partner_data)
            contactos_creados.append(partner)
            updated_total += 1
            print(f"[{procesados}] ✅ ACTUALIZADO: {ruc_value} ({razon_social})")
        else:
            partner = PARTNER.create(partner_data)
            created_total += 1
            contactos_creados.append(partner)  # Agregar el contacto creado a la lista
            print(f"[{procesados}] 🆕 CREADO: {ruc_value} ({razon_social})")

    except Exception as e:
        error_msg = f"[{procesados}] ❌ ERROR con RUC - Razón social: {razon_social} | Error: {str(e)}"
        errores.append(error_msg)
        print(error_msg)

    # Realizar commit cada 500 registros procesados
    commit_counter += 1
    if commit_counter >= commit_interval:
        env.cr.commit()  # Hacer commit
        commit_counter = 0  # Reiniciar contador

# Hacer un commit final para los registros restantes
if commit_counter > 0:
    env.cr.commit()

# Ejecutar el metodo action_get_economic_activities para todos los contactos creados o actualizados
contactos_ids = [contacto.id for contacto in
                 contactos_creados]  # Obtener los IDs de los contactos creados o actualizados

# Ejecutar el metodo en masa para los contactos
# try:
#     contactos = PARTNER.browse(contactos_ids)
#     contactos.action_get_economic_activities()
#     print(f"🧑‍💼 Ejecutado action_get_economic_activities para {len(contactos)} contactos.")
# except Exception as e:
#     print(f"❌ Error al ejecutar action_get_economic_activities para los contactos. Error: {str(e)}")

# for contacto in contactos_creados:
#     try:
#         contacto.action_get_economic_activities()
#         print(f"🧑‍💼 Ejecutado action_get_economic_activities para: {contacto.name} (ID: {contacto.id})")
#     except Exception as e:
#         error_msg = f"❌ Error al ejecutar action_get_economic_activities para {contacto.name} (ID: {contacto.id}): {str(e)}"
#         errores.append(error_msg)
#         print(error_msg)

# Guardar errores en un archivo
if errores:
    with open(ruta_errores, 'w', encoding='utf-8') as f:
        f.write('\n'.join(errores))
    print(f"⚠️ {len(errores)} errores guardados en: {ruta_errores}")

# Resumen del proceso
print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")
