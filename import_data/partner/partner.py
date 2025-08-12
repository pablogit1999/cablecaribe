import openpyxl
import os
import pandas as pd

# Inicializar el modelo PARTNER
PARTNER = env['res.partner']

# Solicitar el nombre del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. proveedores.xlsx): ").strip()

# Solicitar si es cliente o proveedor
tipo_entidad = input("👤 ¿Deseas importar como 1=Cliente o 2=Proveedor?: ").strip()

country_cr = env['res.country'].search([('code', '=', 'CR')], limit=1).id

# print(f"🌎 País seleccionado: {country_cr.name}")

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
ruc = env.ref("cr_electronic_invoice.Identificationtype_02").id  # RUC
cedula = env.ref("cr_electronic_invoice.Identificationtype_01").id  # Cédula
pasaporte = env.ref("cr_electronic_invoice.Identificationtype_03").id  # Pasaporte

# Procesar los registros con RUC
for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar los encabezados
    procesados += 1
    try:
        # Obtener datos con los nombres exactos de las columnas
        razon_social = str(row[2]).strip()  # Nombre Completos
        nombre_comercial = str(row[2]).strip()  # Nombre Comercial
        direccion = str(row[14]).strip()  # Direccion
        correo = str(row[15]).strip()  # Email

        # Asegurarse de que ruc y cedula sean cadenas de texto y manejar casos de NaN
        ruc_value = str(row[0]).strip() if pd.notna(row[0]) else ''
        cedula_value = str(row[0]).strip() if pd.notna(row[1]) else ''

        # Si el RUC no está lleno, ignorar este registro
        if not ruc_value:
            continue

        # Obtener valores de provincia, ciudad y distrito (por código)
        provincia_codigo = str(row[11])  # Provincia: Número
        ciudad_codigo = str(row[12])  # Ciudad: Número
        distrito_codigo = str(row[13])  # Distrito: Número

        # Buscar provincia, ciudad y distrito por código en Odoo
        # Verificar que los códigos de provincia, ciudad y distrito no sean vacíos
        if provincia_codigo and ciudad_codigo and distrito_codigo:
            # Buscar la provincia
            provincia = env['res.country.state'].search(
                [('code', '=', provincia_codigo), ('country_id', '=', country_cr)], limit=1)

            # Si no se encuentra provincia, continuar con la siguiente iteración o asignar None
            if not provincia:
                print(f"❌ Provincia no encontrada para el código: {provincia_codigo}")
                provincia = None

            # Buscar la ciudad, solo si se encontró la provincia
            if provincia:
                ciudad = env['res.country.county'].search(
                    [('code', '=', '0' + ciudad_codigo), ('state_id', '=', provincia.id)], limit=1)
                if not ciudad:
                    print(f"❌ Ciudad no encontrada para el código: {ciudad_codigo}")
                    ciudad = None
            else:
                ciudad = None

            # Buscar el distrito, solo si se encontró la ciudad
            if ciudad:
                distrito = env['res.country.district'].search(
                    [('code', '=', '0' + distrito_codigo), ('county_id', '=', ciudad.id)], limit=1)
                if not distrito:
                    print(f"❌ Distrito no encontrado para el código: {distrito_codigo}")
                    distrito = None
            else:
                distrito = None
        else:
            # Si alguno de los códigos está vacío, asignamos None
            provincia = ciudad = distrito = None
            print("❌ Códigos de provincia, ciudad o distrito no válidos.")

        # Crear el contacto con RUC si está presente
        partner_data = {
            'name': razon_social,
            'vat': ruc_value,
            'identification_id': ruc,
            'street': direccion,
            'city': ciudad.name if ciudad else '',  # Nombre de la ciudad
            'state_id': provincia.id if provincia else False,  # Usamos el ID de la provincia encontrada
            'district_id': distrito.id if distrito else False,  # Usamos el ID del distrito encontrado
            'county_id': ciudad.id if ciudad else False,
            'country_id': country_cr,  # Verificación del país
            'email': correo,
            'phone': str(row[7]).strip(),  # Telefono
            'mobile': str(row[8]).strip(),
            'comment': str(row[9]).strip(),  # Contrato
            'active': True,
            'lang': 'es_CR',
            'customer_rank': 1 if es_cliente else 0,
            'supplier_rank': 1 if es_proveedor else 0,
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

# Procesar los registros con Cédula
# for row in sheet.iter_rows(min_row=2, values_only=True):
#     procesados += 1
#     try:
#         # Obtener datos con los nombres exactos de las columnas (ignorando las que no se necesitan)
#         razon_social = str(row[2]).strip()  # Nombre Completos
#         nombre_comercial = str(row[2]).strip()  # Nombre Comercial
#         direccion = str(row[14]).strip()  # Direccion
#         correo = str(row[15]).strip()  # Email
#
#         # Asegurarse de que ruc y cedula sean cadenas de texto y manejar casos de NaN
#         ruc_value = str(row[0]).strip() if pd.notna(row[0]) else ''
#         cedula_value = str(row[0]).strip() if pd.notna(row[1]) else ''
#
#         # Si la cédula está vacía, ignorar el registro
#         if not cedula_value:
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
#             provincia = env['res.country.state'].search(
#                 [('code', '=', provincia_codigo), ('country_id', '=', country_cr)], limit=1)
#
#             # Si no se encuentra provincia, continuar con la siguiente iteración o asignar None
#             if not provincia:
#                 print(f"❌ Provincia no encontrada para el código: {provincia_codigo}")
#                 provincia = None
#
#             # Buscar la ciudad, solo si se encontró la provincia
#             if provincia:
#                 ciudad = env['res.country.county'].search(
#                     [('code', '=', '0' + ciudad_codigo), ('state_id', '=', provincia.id)], limit=1)
#                 if not ciudad:
#                     print(f"❌ Ciudad no encontrada para el código: {ciudad_codigo}")
#                     ciudad = None
#             else:
#                 ciudad = None
#
#             # Buscar el distrito, solo si se encontró la ciudad
#             if ciudad:
#                 distrito = env['res.country.district'].search(
#                     [('code', '=', '0' + distrito_codigo), ('county_id', '=', ciudad.id)], limit=1)
#                 if not distrito:
#                     print(f"❌ Distrito no encontrado para el código: {distrito_codigo}")
#                     distrito = None
#             else:
#                 distrito = None
#         else:
#             # Si alguno de los códigos está vacío, asignamos None
#             provincia = ciudad = distrito = None
#             print("❌ Códigos de provincia, ciudad o distrito no válidos.")
#
#         # Crear el contacto con Cédula si está presente
#         partner_data = {
#             'name': razon_social,
#             'vat': cedula_value,
#             'identification_id': cedula,
#             'street': direccion,
#             'city': ciudad.name if ciudad else '',  # Nombre de la ciudad
#             'state_id': provincia.id if provincia else False,  # Usamos el ID de la provincia encontrada
#             'district_id': distrito.id if distrito else False,  # Usamos el ID del distrito encontrado
#             'county_id': ciudad.id if ciudad else False,
#             'country_id': country_cr,  # Verificación del país
#             'email': correo,
#             'phone': str(row[7]).strip(), # Telefono
#             'mobile': str(row[8]).strip(),
#             'comment': str(row[9]).strip(),  # Contrato
#             'active': True,
#             'lang': 'es_CR',
#             'customer_rank': 1 if es_cliente else 0,
#             'supplier_rank': 1 if es_proveedor else 0,
#         }
#
#         partner = PARTNER.search([('vat', '=', cedula_value)], limit=1)
#         if partner:
#             partner.write(partner_data)
#             updated_total += 1
#             print(f"[{procesados}] ✅ ACTUALIZADO: {cedula_value} ({razon_social})")
#         else:
#             partner = PARTNER.create(partner_data)
#             created_total += 1
#             contactos_creados.append(partner)  # Agregar el contacto creado a la lista
#             print(f"[{procesados}] 🆕 CREADO: {cedula_value} ({razon_social})")
#
#     except Exception as e:
#         error_msg = f"[{procesados}] ❌ ERROR con Cédula - Razón social: {razon_social} | Error: {str(e)}"
#         errores.append(error_msg)
#         print(error_msg)
#
#     # Realizar commit cada 500 registros procesados
#     commit_counter += 1
#     if commit_counter >= commit_interval:
#         env.cr.commit()  # Hacer commit
#         commit_counter = 0  # Reiniciar contador

# Hacer un commit final para los registros restantes
if commit_counter > 0:
    env.cr.commit()

# Ejecutar el metodo action_get_economic_activities para todos los contactos creados o actualizados
contactos_ids = [contacto.id for contacto in contactos_creados]  # Obtener los IDs de los contactos creados o actualizados

# Ejecutar el metodo en masa para los contactos
try:
    contactos = PARTNER.browse(contactos_ids)
    contactos.action_get_economic_activities()
    print(f"🧑‍💼 Ejecutado action_get_economic_activities para {len(contactos)} contactos.")
except Exception as e:
    print(f"❌ Error al ejecutar action_get_economic_activities para los contactos. Error: {str(e)}")

# Guardar errores en un archivo
if errores:
    with open(ruta_errores, 'w', encoding='utf-8') as f:
        f.write('\n'.join(errores))
    print(f"⚠️ {len(errores)} errores guardados en: {ruta_errores}")

# Resumen del proceso
print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")
