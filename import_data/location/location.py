# Datos quemados: Códigos de ubicaciones y estantes
ubicaciones_data = [
    {'almacen': 'ALMACEN ENTREGAS', 'estante': '02', 'ubicaciones': ['02-01-01', '02-01-02', '02-01-03', '02-01-04', '02-01-05']},
    {'almacen': 'ALMACEN ENTREGAS', 'estante': '03', 'ubicaciones': ['03-02-01', '03-02-02', '03-02-03', '03-02-04', '03-02-05']},
    {'almacen': 'ALMACEN ENTREGAS', 'estante': '04', 'ubicaciones': ['04-02-01', '04-02-02', '04-02-03', '04-02-04', '04-02-05']},
    {'almacen': 'ALMACEN ENTREGAS', 'estante': '05', 'ubicaciones': ['05-02-01', '05-02-02', '05-02-03', '05-02-04', '05-02-05']}
]

# Crear o buscar el almacén
almacen_name = 'ALMACEN ENTREGAS'
almacen = env['stock.warehouse'].search([('name', '=', almacen_name)], limit=1)

if not almacen:
    almacen = env['stock.warehouse'].create({'name': almacen_name})
    print(f"Almacén creado: {almacen_name}")
else:
    print(f"Almacén encontrado: {almacen_name}")

# Crear o actualizar las ubicaciones y sub-ubicaciones
for almacen_data in ubicaciones_data:
    estante = almacen_data['estante']

    # Buscar o crear el estante principal
    ubicacion_estante = env['stock.location'].search([
        ('name', '=', estante),
        ('location_id', '=', almacen.lot_stock_id.id)
    ], limit=1)

    if not ubicacion_estante:
        ubicacion_estante = env['stock.location'].create({
            'name': f'{estante}',  # Nombre basado en el código del estante
            'location_id': almacen.lot_stock_id.id,  # Asignar al almacén principal
            'usage': 'internal',  # Tipo de ubicación
        })
        print(f"Estante creado: {ubicacion_estante.name}")
    else:
        print(f"Estante actualizado: {ubicacion_estante.name}")

    # Crear o actualizar las sub-ubicaciones
    for sububicacion_codigo in almacen_data['ubicaciones']:
        # Nombre basado en el código del estante y sub-ubicación
        nombre_sububicacion = f'{estante}-{sububicacion_codigo}'

        # Verificar que el nombre no esté vacío o nulo
        if not nombre_sububicacion:
            raise ValueError("El nombre de la sub-ubicación no puede ser vacío")

        # Buscar la sub-ubicación
        ubicacion_sub = env['stock.location'].search([
            ('name', '=', nombre_sububicacion),
            ('location_id', '=', ubicacion_estante.id)
        ], limit=1)

        if not ubicacion_sub:
            # Crear la sub-ubicación si no existe
            ubicacion_sub = env['stock.location'].create({
                'name': nombre_sububicacion,  # Nombre basado en el código
                'location_id': ubicacion_estante.id,  # Asignar al estante
                'usage': 'internal',  # Tipo de ubicación
            })
            print(f"Sub-ubicación creada: {ubicacion_sub.name}")
        else:
            # Actualizar la sub-ubicación si ya existe
            ubicacion_sub.write({'name': nombre_sububicacion})
            print(f"Sub-ubicación actualizada: {ubicacion_sub.name}")

# Confirmar la transacción y guardar en la base de datos
env.cr.commit()
print("Transacción confirmada y registros guardados en la base de datos.")
