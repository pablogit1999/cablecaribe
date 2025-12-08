import openpyxl
import os
import pandas as pd

# Inicializar los modelos de Odoo
PRODUCT = env['product.template']
CATEGORY = env['product.category']
STOCK_LOCATION = env['stock.location']
LOT = env['stock.lot']
QUANT = env['stock.quant']

# Ruta del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. lotes.xlsx): ").strip()
ruta_script = os.path.dirname(os.path.abspath(__file__))
ruta_xlsx = os.path.join(ruta_script, nombre_archivo)

# Verificar si el archivo existe
if not os.path.exists(ruta_xlsx):
    raise FileNotFoundError(f"El archivo {nombre_archivo} no se encuentra en la ruta especificada.")

# Cargar el archivo XLSX
wb = openpyxl.load_workbook(ruta_xlsx)

# Especifica la hoja a leer
sheet_name = 'ONUS TECNICOS'  # Cambia al nombre de tu hoja
sheet = wb[sheet_name]

# Inicializar contadores y lista de errores
procesados = 0
lotes_creados = 0
errores = []

# Recorrer las filas de la hoja (saltando la primera fila de encabezado)
for row in sheet.iter_rows(min_row=2, values_only=True):
    procesados += 1
    try:
        nombre_producto = str(row[0]).strip()  # Nombre del producto
        lote_name = str(row[1]).strip()        # Número de lote
        ubicacion_name = str(row[2]).strip()   # Nombre de ubicación

        # Buscar el producto
        product = PRODUCT.search([('name', '=', nombre_producto)], limit=1)
        if not product:
            # 👉 Si no existe, lo creamos
            product = PRODUCT.create({
                'name': nombre_producto,
                'type': 'product',                 # Producto almacenable
                'tracking': 'serial',              # Ya lo dejamos con seguimiento por serie
                'company_id': env.user.company_id.id,
            })
            print(f"[{procesados}] 🆕 Producto CREADO: {nombre_producto}")
        else:
            # Verificar que el producto tiene seguimiento por número de serie
            if product.tracking != 'serial':
                product.write({'tracking': 'serial'})
                print(f"[{procesados}] ✅ Se actualizó el producto {nombre_producto} para seguimiento por número de serie.")

        # Normalizar el nombre de la ubicación (eliminar espacios y convertir a mayúsculas)
        ubicacion_name_normalizada = ubicacion_name.strip().upper()

        # if ubicacion_name_normalizada == 'BODEGA HEAD END':
        #     ubicacion_name_normalizada = 'Existencias'

        # Buscar la ubicación, si no existe la creamos
        location = STOCK_LOCATION.search([('name', '=', ubicacion_name_normalizada)], limit=1)
        if not location:
            # Si no se encuentra la ubicación, la creamos
            location = STOCK_LOCATION.create({
                'name': ubicacion_name_normalizada,
                'usage': 'internal',  # Uso interno para almacén
                'company_id': env.user.company_id.id
            })
            print(f"🆕 Ubicación creada: {ubicacion_name_normalizada}")
        else:
            print(f"[{procesados}] ✅ Ubicación encontrada: {ubicacion_name_normalizada}")

        # Crear o verificar el lote
        lot = LOT.search([
            ('name', '=', lote_name),
            ('product_id', '=', product.product_variant_id.id)
        ], limit=1)

        if not lot:
            lot = LOT.create({
                'name': lote_name,
                'product_id': product.product_variant_id.id,
                'company_id': env.user.company_id.id,
                'location_id': location.id,  # Asignar la ubicación al lote
            })
            lotes_creados += 1
            print(f"[{procesados}] 🏷️ Lote CREADO: {lote_name} para producto {nombre_producto}")
        else:
            # Si el lote existe, se actualiza la ubicación
            lot.write({
                'location_id': location.id,
            })
            print(f"[{procesados}] ⚠️ Lote EXISTENTE: {lote_name} para producto {nombre_producto} - Ubicación actualizada")

        # Actualizar el stock (agregar 1 unidad) para cada lote en la ubicación correspondiente
        quant = QUANT.search([
            ('lot_id', '=', lot.id),
            ('location_id', '=', location.id)
        ], limit=1)

        if not quant:
            # Si no existe un registro de cantidad para este lote y ubicación, lo creamos
            QUANT.create({
                'product_id': product.product_variant_id.id,
                'location_id': location.id,
                'lot_id': lot.id,
                'quantity': 1.0,  # Agregar 1 unidad
                'company_id': env.user.company_id.id
            })
            print(f"[{procesados}] 🏷️ Stock CREADO: 1 unidad en la ubicación {ubicacion_name_normalizada} para el lote {lote_name}")
        else:
            # Si ya existe, solo actualizamos la cantidad
            quant.write({
                'quantity': quant.quantity + 1  # Agregar 1 unidad al stock existente
            })
            print(f"[{procesados}] ✅ Stock ACTUALIZADO: 1 unidad en la ubicación {ubicacion_name_normalizada} para el lote {lote_name}")

        # Realizar commit cada 100 registros procesados
        if procesados % 100 == 0:
            env.cr.commit()

    except Exception as e:
        errores.append(f"[{procesados}] ❌ ERROR: {str(e)}")
        print(f"[{procesados}] ❌ ERROR: {str(e)}")

# Hacer commit final para los registros restantes
env.cr.commit()

# Resumen final
print(f"\n✅ Proceso finalizado: {lotes_creados} lotes creados, {len(errores)} errores en {procesados} registros.")

# Guardar errores en un archivo
if errores:
    ruta_errores = os.path.join(ruta_script, 'errores_lotes.txt')
    with open(ruta_errores, 'w', encoding='utf-8') as f:
        f.write('\n'.join(errores))
    print(f"⚠️ Errores guardados en: {ruta_errores}")
