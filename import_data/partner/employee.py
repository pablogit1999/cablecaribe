import openpyxl
import os
import pandas as pd

# Inicializar los modelos de Odoo
PARTNER = env['res.partner']
EMPLOYEE = env['hr.employee']
JOB_TITLE = env['hr.job']
BANK_ACCOUNT = env['res.partner.bank']

# Referencias en Odoo para Costa Rica
ruc = env.ref("cr_electronic_invoice.Identificationtype_02").id  # RUC
cedula = env.ref("cr_electronic_invoice.Identificationtype_01").id  # Cédula
pasaporte = env.ref("cr_electronic_invoice.Identificationtype_03").id  # Pasaporte

# Ruta del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. proveedores.xlsx): ").strip()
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
country = env['res.country'].search([('code', '=', 'CR')], limit=1).id

# Procesar los registros con RUC
for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar los encabezados
    procesados += 1
    try:
        # Unificación del nombre completo
        primer_nombre = str(row[2]).strip()  # 1er NOMBRE
        segundo_nombre = str(row[3]).strip()  # 2do NOMBRE
        primer_apellido = str(row[0]).strip()  # 1er APELLIDO
        segundo_apellido = str(row[1]).strip()  # 2do APELLIDO

        # Unir los nombres
        nombre_completo = f"{primer_nombre} {segundo_nombre} {primer_apellido} {segundo_apellido}"

        # Identificación
        ruc_value = str(row[4]).strip() if pd.notna(row[4]) else ''

        # Si el valor del RUC no es numérico o está vacío, se omite el registro
        if not ruc_value.isdigit():
            continue

        # Obtener el correo y teléfono
        correo = str(row[6]).strip()  # CORREO ELECTRONICO
        telefono_empresa = str(row[7]).strip()  # TELEFONO EMPRESA
        telefono_personal = str(row[8]).strip()  # TELEFONO PERSONAL
        cuenta_bancaria = str(row[12]).strip() if pd.notna(row[12]) else ''

        # Crear o actualizar el contacto con la identificación (RUC)
        partner_data = {
            'name': nombre_completo,
            'vat': ruc_value,
            'identification_id': ruc,  # Asignar el tipo de identificación RUC
            # 'street': str(row[9]).strip(),  # DIRECCION
            'email': correo,
            'phone': telefono_empresa,
            'mobile': telefono_personal,
            'active': True,
            'lang': 'es_CR',
            'country_id': country,
        }

        # Buscar el contacto por identificación (RUC)
        partner = PARTNER.search([('vat', '=', ruc_value)], limit=1)

        # Si el contacto ya existe, actualizarlo
        if partner:
            try:
                partner.write(partner_data)
                contactos_creados.append(partner)
                updated_total += 1
                print(f"[{procesados}] ✅ ACTUALIZADO: {ruc_value} ({nombre_completo})")
            except Exception as e:
                error_msg = f"[{procesados}] ❌ ERROR al actualizar el contacto {ruc_value} ({nombre_completo}) | Error: {str(e)}"
                errores.append(error_msg)
                print(error_msg)
        # Si el contacto no existe, crear uno nuevo
        else:
            try:
                partner = PARTNER.create(partner_data)
                created_total += 1
                contactos_creados.append(partner)
                print(f"[{procesados}] 🆕 CREADO: {ruc_value} ({nombre_completo})")
            except Exception as e:
                error_msg = f"[{procesados}] ❌ ERROR al crear el contacto {ruc_value} ({nombre_completo}) | Error: {str(e)}"
                errores.append(error_msg)
                print(error_msg)

        # Crear o asociar el empleado con el puesto
        job_name = str(row[9]).strip()  # El puesto de trabajo (ej. "Instalador", "Oficina", etc.)

        # Verificar si el puesto de trabajo ya existe
        job = JOB_TITLE.search([('name', '=', job_name)], limit=1)

        # Si el puesto no existe, crearlo
        if not job:
            try:
                job = JOB_TITLE.create({'name': job_name})
                print(f"🆕 Puesto de trabajo creado: {job_name}")
            except Exception as e:
                error_msg = f"❌ Error al crear el puesto de trabajo: {job_name} | Error: {str(e)}"
                errores.append(error_msg)
                print(error_msg)

        # Asociar el puesto con el empleado
        employee_data = {
            'name': nombre_completo,
            'work_email': correo,
            'work_phone': telefono_empresa,
            'address_id': partner.id,  # Asociamos el empleado con el contacto
            # 'user_partner_id': partner.id,
            'work_contact_id': partner.id,
            'job_id': job.id if job else False  # Asociamos el puesto con el empleado
        }

        # Verificar si el empleado ya existe por su identificación
        employee = EMPLOYEE.search([('work_contact_id', '=', partner.id)], limit=1)  # Buscar por el contacto asociado
        if employee:
            employee.write(employee_data)
            print(f"[{procesados}] ✅ Empleado ACTUALIZADO: {nombre_completo}")
        else:
            employee = EMPLOYEE.create(employee_data)
            print(f"[{procesados}] 🆕 Empleado CREADO: {nombre_completo}")

        if cuenta_bancaria:
            try:
                bank_account_data = {
                    'acc_number': cuenta_bancaria,
                    'partner_id': partner.id,  # Asociamos la cuenta bancaria con el contacto
                }
                bank_account = BANK_ACCOUNT.create(bank_account_data)  # Crear la cuenta bancaria
                partner.write({'bank_ids': [(4, bank_account.id)]})  # Asociamos la cuenta bancaria al contacto
                print(f"[{procesados}] 🏦 Cuenta bancaria asociada a {nombre_completo}")
            except Exception as e:
                error_msg = f"[{procesados}] ❌ ERROR al asociar la cuenta bancaria para {nombre_completo} | Error: {str(e)}"
                errores.append(error_msg)
                print(error_msg)

    except Exception as e:
        error_msg = f"[{procesados}] ❌ ERROR con RUC - Razón social: {nombre_completo} | Error: {str(e)}"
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
contactos_ids = [contacto.id for contacto in contactos_creados]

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
