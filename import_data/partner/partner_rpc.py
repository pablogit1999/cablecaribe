import xmlrpc.client
# import openpyxl
# import os
#
# # Configuración de conexión a Odoo
# url = "http://190.61.52.154:9080"  # Cambia esto por la URL de tu servidor Odoo
# db = "cablecaribe_v3"  # Nombre de tu base de datos
# username = "admin@manexware.com"  # Nombre de usuario de Odoo
# password = "admin"  # Contraseña de Odoo
#
# # Conexión a Odoo usando XML-RPC
# common = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/common')
# models = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/object')
#
# # Autenticación
# uid = common.authenticate(db, username, password, {})
#
# # Solicitar el nombre del archivo XLSX
# nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. proveedores.xlsx): ").strip()
#
# # Solicitar si es cliente o proveedor
# tipo_entidad = input("👤 ¿Deseas importar como 1=Cliente o 2=Proveedor?: ").strip()
#
# # Buscar el país de Costa Rica
# country_cr = models.execute_kw(db, uid, password, 'res.country', 'search', [[('code', '=', 'CR')]], {'limit': 1})
# country_cr = models.execute_kw(db, uid, password, 'res.country', 'read', [country_cr], {'fields': ['id']})[0]['id']
#
# # Validar tipo de entidad
# if tipo_entidad not in ['1', '2']:
#     raise ValueError("Solo puedes ingresar 1 (cliente) o 2 (proveedor)")
#
# # Determinar si es cliente o proveedor
# es_cliente = tipo_entidad == '1'
# es_proveedor = tipo_entidad == '2'
#
# # Ruta del archivo
# ruta_script = os.path.dirname(os.path.abspath(__file__))
# ruta_xlsx = os.path.join(ruta_script, nombre_archivo)
#
# # Verificar si el archivo existe
# if not os.path.exists(ruta_xlsx):
#     raise FileNotFoundError(f"El archivo {nombre_archivo} no se encuentra en la ruta especificada.")
#
# # Cargar el archivo XLSX
# wb = openpyxl.load_workbook(ruta_xlsx)
# sheet = wb.active  # Obtener la hoja activa
#
# # Inicializar variables y contadores
# errores = []
# procesados = 0
# created_total = 0
# updated_total = 0
# commit_interval = 500  # Número de registros para hacer commit
# commit_counter = 0  # Contador de registros procesados para el commit
# contactos_creados = []  # Lista para almacenar los contactos creados o actualizados
#
# # Definir la ruta de errores
# ruta_errores = os.path.join(ruta_script, 'errores_importacion.txt')  # Definir la ruta del archivo de errores
#
# # Referencias en Odoo para Costa Rica
# ruc_ref = models.execute_kw(db, uid, password, 'ir.model.data', 'search', [
#     [('module', '=', 'cr_electronic_invoice'), ('name', '=', 'Identificationtype_02')]
# ], {'limit': 1})
# cedula_ref = models.execute_kw(db, uid, password, 'ir.model.data', 'search', [
#     [('module', '=', 'cr_electronic_invoice'), ('name', '=', 'Identificationtype_01')]
# ], {'limit': 1})
#
# # Procesar los registros con RUC
# for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar los encabezados
#     procesados += 1
#     try:
#         # Obtener datos con los nombres exactos de las columnas
#         razon_social = str(row[2]).strip()  # Nombre Completo
#         nombre_comercial = str(row[2]).strip()  # Nombre Comercial
#         direccion = str(row[14]).strip()  # Dirección
#         correo = str(row[15]).strip()  # Email
#
#         # Asegurarse de que ruc y cedula sean cadenas de texto y manejar casos de NaN
#         ruc_value = str(row[0]).strip() if row[0] else ''  # Verificar si el valor no es vacío
#         cedula_value = str(row[0]).strip() if row[1] else ''  # Verificar si el valor no es vacío
#
#         # Si el RUC no está lleno, ignorar este registro
#         if not ruc_value:
#             continue
#
#         # Obtener valores de provincia, ciudad y distrito (por código)
#         provincia_codigo = str(row[11])  # Provincia: Número
#         ciudad_codigo = str(row[12])  # Ciudad: Número
#         distrito_codigo = str(row[13])  # Distrito: Número
#
#         # Buscar provincia, ciudad y distrito por código en Odoo
#         # Verificar que los códigos de provincia, ciudad y distrito no sean vacíos
#         if provincia_codigo and ciudad_codigo and distrito_codigo:
#             # Buscar la provincia
#             provincia = models.execute_kw(db, uid, password, 'res.country.state', 'search', [[('code', '=', provincia_codigo), ('country_id', '=', country_cr)]], {'limit': 1})
#             if provincia:
#                 provincia = models.execute_kw(db, uid, password, 'res.country.state', 'read', [provincia], {'fields': ['id']})[0]['id']
#             else:
#                 provincia = False
#
#             # Buscar la ciudad
#             if provincia:
#                 ciudad = models.execute_kw(db, uid, password, 'res.country.county', 'search', [[('code', '=', '0'+ciudad_codigo), ('state_id', '=', provincia)]], {'limit': 1})
#                 if ciudad:
#                     ciudad = models.execute_kw(db, uid, password, 'res.country.county', 'read', [ciudad], {'fields': ['id']})[0]['id']
#                 else:
#                     ciudad = False
#
#             # Buscar el distrito
#             if ciudad:
#                 distrito = models.execute_kw(db, uid, password, 'res.country.district', 'search', [[('code', '=', '0'+distrito_codigo), ('county_id', '=', ciudad)]], {'limit': 1})
#                 if distrito:
#                     distrito = models.execute_kw(db, uid, password, 'res.country.district', 'read', [distrito], {'fields': ['id']})[0]['id']
#                 else:
#                     distrito = False
#             else:
#                 distrito = False
#
#         # Crear el contacto con RUC si está presente
#         partner_data = {
#             'name': razon_social,
#             'vat': ruc_value,
#             # 'identification_id': ruc_ref[0],  # ID de tipo de identificación para RUC
#             'street': direccion,
#             'city': ciudad if ciudad else '',
#             'state_id': provincia if provincia else False,
#             'district_id': distrito if distrito else False,
#             'county_id': ciudad if ciudad else False,
#             'country_id': country_cr,
#             'email': correo,
#             'phone': str(row[7]).strip(),
#             'mobile': str(row[8]).strip(),
#             'comment': str(row[9]).strip(),
#             'active': True,
#             'lang': 'es_CR',
#             'customer_rank': 1 if es_cliente else 0,
#             'supplier_rank': 1 if es_proveedor else 0,
#         }
#
#         partner_id = models.execute_kw(db, uid, password, 'res.partner', 'search', [[('vat', '=', ruc_value), ('active', 'in', [True, False])]], {'limit': 1})
#
#         if partner_id:
#             # Si existe, actualizar los datos del contacto
#             models.execute_kw(db, uid, password, 'res.partner', 'write', [partner_id, partner_data])
#             updated_total += 1
#             print(f"[{procesados}] ✅ ACTUALIZADO: {ruc_value} ({razon_social})")
#         else:
#             # Si no existe, lo creamos
#             partner_id = models.execute_kw(db, uid, password, 'res.partner', 'create', [partner_data])
#             created_total += 1
#             contactos_creados.append(partner_id)  # Agregar el contacto creado a la lista
#             print(f"[{procesados}] 🆕 CREADO: {ruc_value} ({razon_social})")
#
#     except Exception as e:
#         error_msg = f"[{procesados}] ❌ ERROR con RUC - Razón social: {razon_social} | Error: {str(e)}"
#         errores.append(error_msg)
#         print(error_msg)
#
#     # Realizar commit cada 500 registros procesados
#     commit_counter += 1
#     if commit_counter >= commit_interval:
#         # No se necesita commit explícito con XML-RPC
#         commit_counter = 0  # Reiniciar contador
#
# # Guardar errores en un archivo
# if errores:
#     with open(ruta_errores, 'w', encoding='utf-8') as f:
#         f.write('\n'.join(errores))
#     print(f"⚠️ {len(errores)} errores guardados en: {ruta_errores}")
#
# # Resumen del proceso
# print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")

import openpyxl
import os

# Configuración de conexión a Odoo
url = "http://190.61.52.154:9080"  # Cambia esto por la URL de tu servidor Odoo
db = "cablecaribe_v3"  # Nombre de tu base de datos
username = "admin@manexware.com"  # Nombre de usuario de Odoo
password = "admin"  # Contraseña de Odoo

# Conexión a Odoo usando XML-RPC
common = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/common')
models = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/object')

# Autenticación
uid = common.authenticate(db, username, password, {})

# Solicitar el nombre del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. proveedores.xlsx): ").strip()

# Solicitar si es cliente o proveedor
tipo_entidad = input("👤 ¿Deseas importar como 1=Cliente o 2=Proveedor?: ").strip()

# Buscar el país de Costa Rica
country_cr = models.execute_kw(db, uid, password, 'res.country', 'search', [[('code', '=', 'CR')]], {'limit': 1})
country_cr = models.execute_kw(db, uid, password, 'res.country', 'read', [country_cr], {'fields': ['id']})[0]['id']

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
ruc_ref = models.execute_kw(db, uid, password, 'ir.model.data', 'search', [
    [('module', '=', 'cr_electronic_invoice'), ('name', '=', 'Identificationtype_02')]
], {'limit': 1})
cedula_ref = models.execute_kw(db, uid, password, 'ir.model.data', 'search', [
    [('module', '=', 'cr_electronic_invoice'), ('name', '=', 'Identificationtype_01')]
], {'limit': 1})

# Obtener todos los partners existentes con RUC
existing_partners_ruc = models.execute_kw(db, uid, password, 'res.partner', 'search_read', [
    [('vat', '!=', False)]
], {'fields': ['vat', 'id']})

# Crear un diccionario con RUC como clave y el ID de partner como valor
existing_partners_dict = {partner['vat']: partner['id'] for partner in existing_partners_ruc}

# Procesar los registros con RUC
for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar los encabezados
    procesados += 1
    try:
        # Obtener datos con los nombres exactos de las columnas
        razon_social = str(row[2]).strip()  # Nombre Completo
        nombre_comercial = str(row[2]).strip()  # Nombre Comercial
        direccion = str(row[14]).strip()  # Dirección
        correo = str(row[15]).strip()  # Email

        # Asegurarse de que ruc y cedula sean cadenas de texto y manejar casos de NaN
        ruc_value = str(row[0]).strip() if row[0] else ''  # Verificar si el valor no es vacío
        cedula_value = str(row[0]).strip() if row[1] else ''  # Verificar si el valor no es vacío

        # Si el RUC no está lleno, ignorar este registro
        if not ruc_value:
            continue

        # Obtener valores de provincia, ciudad y distrito (por código)
        provincia_codigo = str(row[11])  # Provincia: Número
        ciudad_codigo = str(row[12])  # Ciudad: Número
        distrito_codigo = str(row[13])  # Distrito: Número

        # Buscar provincia, ciudad y distrito por código en Odoo
        # Verificar que los códigos de provincia, ciudad y distrito no sean vacíos
        provincia = None
        ciudad = None
        distrito = None

        # Buscar la provincia
        if provincia_codigo:
            provincia = models.execute_kw(db, uid, password, 'res.country.state', 'search', [
                [('code', '=', provincia_codigo), ('country_id', '=', country_cr)]
            ], {'limit': 1})
            if provincia:
                provincia = \
                models.execute_kw(db, uid, password, 'res.country.state', 'read', [provincia], {'fields': ['id']})[0][
                    'id']

        # Buscar la ciudad
        if ciudad_codigo and provincia:
            ciudad = models.execute_kw(db, uid, password, 'res.country.county', 'search', [
                [('code', '=', '0' + ciudad_codigo), ('state_id', '=', provincia)]
            ], {'limit': 1})
            if ciudad:
                ciudad = \
                models.execute_kw(db, uid, password, 'res.country.county', 'read', [ciudad], {'fields': ['id']})[0][
                    'id']

        # Buscar el distrito
        if distrito_codigo and ciudad:
            distrito = models.execute_kw(db, uid, password, 'res.country.district', 'search', [
                [('code', '=', '0' + distrito_codigo), ('county_id', '=', ciudad)]
            ], {'limit': 1})
            if distrito:
                distrito = \
                models.execute_kw(db, uid, password, 'res.country.district', 'read', [distrito], {'fields': ['id']})[0][
                    'id']

        # Preparar datos del partner
        partner_data = {
            'name': razon_social,
            'vat': ruc_value,
            # 'identification_id': ruc_ref[0] if ruc_ref else None,
            'street': direccion,
            'city': ciudad if ciudad else '',
            'state_id': provincia if provincia else False,
            'district_id': distrito if distrito else False,
            'county_id': ciudad if ciudad else False,
            'country_id': country_cr,
            'email': correo,
            'phone': str(row[7]).strip(),
            'mobile': str(row[8]).strip(),
            'comment': str(row[9]).strip(),
            'active': True,
            'lang': 'es_CR',
            'customer_rank': 1 if es_cliente else 0,
            'supplier_rank': 1 if es_proveedor else 0,
        }

        partner_id = existing_partners_dict.get(ruc_value)

        if partner_id:
            # Si existe, actualizar los datos del contacto
            models.execute_kw(db, uid, password, 'res.partner', 'write', [partner_id, partner_data])
            updated_total += 1
            print(f"[{procesados}] ✅ ACTUALIZADO: {ruc_value} ({razon_social})")
        else:
            # Si no existe, lo creamos
            partner_id = models.execute_kw(db, uid, password, 'res.partner', 'create', [partner_data])
            created_total += 1
            contactos_creados.append(partner_id)  # Agregar el contacto creado a la lista
            print(f"[{procesados}] 🆕 CREADO: {ruc_value} ({razon_social})")

    except Exception as e:
        error_msg = f"[{procesados}] ❌ ERROR con RUC - Razón social: {razon_social} | Error: {str(e)}"
        errores.append(error_msg)
        print(error_msg)

    # Realizar commit cada 500 registros procesados
    commit_counter += 1
    if commit_counter >= commit_interval:
        commit_counter = 0  # Reiniciar contador

# Guardar errores en un archivo
if errores:
    with open(ruta_errores, 'w', encoding='utf-8') as f:
        f.write('\n'.join(errores))
    print(f"⚠️ {len(errores)} errores guardados en: {ruta_errores}")

# Resumen del proceso
print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")
