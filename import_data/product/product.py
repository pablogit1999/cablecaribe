import openpyxl
import os
import pandas as pd

# Inicializar los modelos de Odoo
PRODUCT = env['product.template']
CATEGORY = env['product.category']
STOCK_LOCATION = env['stock.location']

# Ruta del archivo XLSX
nombre_archivo = input("📄 Ingresa el nombre del archivo XLSX (ej. productos.xlsx): ").strip()
ruta_script = os.path.dirname(os.path.abspath(__file__))
ruta_xlsx = os.path.join(ruta_script, nombre_archivo)

# Verificar si el archivo existe
if not os.path.exists(ruta_xlsx):
    raise FileNotFoundError(f"El archivo {nombre_archivo} no se encuentra en la ruta especificada.")

# Cargar el archivo XLSX
wb = openpyxl.load_workbook(ruta_xlsx)

# Especifica el nombre de la hoja que quieres leer
sheet_name = 'Productos'  # Cambia 'NombreDeLaHoja' por el nombre de la hoja
sheet = wb[sheet_name]

# Inicializar variables y contadores
errores = []
procesados = 0
created_total = 0
updated_total = 0
commit_interval = 50  # Número de registros para hacer commit
commit_counter = 0  # Contador de registros procesados para el commit
productos_creados = []  # Lista para almacenar los productos creados o actualizados

# Definir la ruta de errores
ruta_errores = os.path.join(ruta_script, 'errores_importacion.txt')  # Definir la ruta del archivo de errores

# Procesar los registros de productos
for row in sheet.iter_rows(min_row=2, values_only=True):  # Empezamos desde la fila 2 para evitar los encabezados
    procesados += 1
    try:
        categoria_padre = str(row[0]).strip()  # Categoria Padre
        categoria = str(row[1]).strip()  # Categoria
        nombre_producto = str(row[2]).strip()  # Nombre del Producto
        lote = str(row[3]).strip() if pd.notna(row[3]) else None  # Lote (si existe)

        # Buscar o crear la categoría padre
        category_parent = CATEGORY.search([('name', '=', categoria_padre)], limit=1)
        if not category_parent:
            category_parent = CATEGORY.create({'name': categoria_padre})

        # Buscar o crear la subcategoría
        category = CATEGORY.search([('name', '=', categoria), ('parent_id', '=', category_parent.id)], limit=1)
        if not category:
            category = CATEGORY.create({'name': categoria, 'parent_id': category_parent.id})

        # Verificar si el producto ya existe
        product = PRODUCT.search([('name', '=', nombre_producto), ('categ_id', '=', category.id)], limit=1)

        # Crear o actualizar el producto
        product_vals = {
            'name': nombre_producto,
            'categ_id': category.id,
            'type': 'product',  # Producto estándar
            'tracking': 'serial' if lote else 'none',
        }

        # Si el producto ya existe, actualizarlo
        if product:
            product.write(product_vals)
            updated_total += 1
            productos_creados.append(product)
            print(f"[{procesados}] ✅ ACTUALIZADO: {nombre_producto}")
        else:
            # Crear un nuevo producto
            product = PRODUCT.create(product_vals)
            created_total += 1
            productos_creados.append(product)
            print(f"[{procesados}] 🆕 CREADO: {nombre_producto}")

    except Exception as e:
        error_msg = f"[{procesados}] ❌ ERROR con {nombre_producto} | Error: {str(e)}"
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

# Guardar errores en un archivo
if errores:
    with open(ruta_errores, 'w', encoding='utf-8') as f:
        f.write('\n'.join(errores))
    print(f"⚠️ {len(errores)} errores guardados en: {ruta_errores}")

# Resumen del proceso
print(f"✅ Proceso finalizado: {updated_total} actualizados, {created_total} creados, {len(errores)} errores.")
