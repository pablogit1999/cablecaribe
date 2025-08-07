import xmlrpc.client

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

# Parte 1: Eliminar cuentas existentes (excepto las permitidas)
codigos_permitidos = [
    '0.111101', '0.111201', '0.11121',
    '0.112001', '0.211001', '0.212101', '0.410001', '0.511301',
    '100.004.001.000.000', '200.001.000.000.000', '100.001.001.000.000',
    '200.002.002.000.000',
]

# Buscar todas las cuentas contables
all_accounts = models.execute_kw(db, uid, password,
                                 'account.account', 'search',
                                 [[]]  # Obtener todas las cuentas contables
                                 )

# Eliminar todas las cuentas que no están en la lista de códigos permitidos
for account_id in all_accounts:
    account = models.execute_kw(db, uid, password, 'account.account', 'read', [account_id],
                                {'fields': ['code', 'name']})
    if account and account[0]['code'] not in codigos_permitidos:
        print(f"🗑️ Eliminando cuenta: {account[0]['code']} - {account[0]['name']}")
        models.execute_kw(db, uid, password, 'account.account', 'unlink', [[account_id]])

# Parte 2: Actualizar las cuentas de "Cuentas por cobrar" y "Cuentas por pagar"
cuentas_a_actualizar = [
    {'code': '0.112001', 'new_code': '100.004.001.000.000', 'name': 'Cuentas por cobrar'},
    {'code': '0.211001', 'new_code': '200.001.000.000.000', 'name': 'Cuentas por pagar'},
    {'code': '0.111101', 'new_code': '100.001.001.000.000', 'name': 'Caja Chica Colones Cuadrilla'},
    {'code': '0.212101', 'new_code': '200.002.002.000.000', 'name': 'Impuesto Ventas por Pagar 13%'}
]

for cuenta in cuentas_a_actualizar:
    cuenta_actual = models.execute_kw(db, uid, password, 'account.account', 'search', [[('code', '=', cuenta['code'])]])

    if cuenta_actual:
        # Actualizar la cuenta
        print(f"🔄 Actualizando cuenta {cuenta['code']} a {cuenta['new_code']} - {cuenta['name']}")
        models.execute_kw(db, uid, password, 'account.account', 'write', [cuenta_actual, {
            'code': cuenta['new_code'],
            'name': cuenta['name']
        }])

# Parte 3: Crear nuevas cuentas contables desde un diccionario
cuentas_data = [
    # Banco y efectivo
    {'code': '0.111201', 'name': 'ONVOPAY', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '0.111202', 'name': 'GTI', 'reconcile': False, 'account_type': 'asset_cash'},
    # {'code': '0.111203', 'name': 'GTI (copia)', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.001.000.000', 'name': 'Caja Chica Colones Cuadrilla', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.001', 'name': 'Bco BN Cta  ₡', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.002', 'name': 'Bco BN Cta $', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.003', 'name': 'Bco BAC Cta  ₡', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.004', 'name': 'Bco  BAC Cta $', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.005', 'name': 'Banco BAC San José ₡', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.006', 'name': 'Banco BAC San José $', 'reconcile': False, 'account_type': 'asset_cash'},
    {'code': '100.001.002.002.007', 'name': 'Banco BAC San José SIMPE', 'reconcile': False, 'account_type': 'asset_cash'},

    # Activos corrientes
    {'code': '100.003.001.000.000', 'name': 'Equipo/ Inventaro', 'reconcile': False, 'account_type': 'asset_current'},
    {'code': '100.004.001.000.000', 'name': 'Cuentas por cobrar', 'reconcile': True, 'account_type': 'asset_receivable'},
    {'code': '100.004.002.000.000', 'name': 'Cuenta por cobrar socios', 'reconcile': True, 'account_type': 'asset_receivable'},
    {'code': '100.005.001.001.000', 'name': 'Polizas', 'reconcile': False, 'account_type': 'asset_current'},
    {'code': '100.006.001.001.000', 'name': 'Prepago Unopetrol - Combustble movil', 'reconcile': False, 'account_type': 'asset_prepayments'},
    {'code': '110.001.001.000.000', 'name': 'Activos Terreno/ Equipo/ Servidores/ Fibra', 'reconcile': False, 'account_type': 'asset_fixed'},
    {'code': '110.001.001.002.000', 'name': 'Activos Intangibles - ERP', 'reconcile': False, 'account_type': 'asset_fixed'},
    {'code': '110.002.001.000.000.copy', 'name': 'Depr. Terreno/ Equipo/ Servidores/ Fibra', 'reconcile': False, 'account_type': 'asset_fixed'},
    {'code': '110.002.002.000.000', 'name': 'Depr. Intangibles ERP', 'reconcile': False, 'account_type': 'asset_fixed'},
    {'code': '110.003.000.000.000', 'name': 'Activo transitorio', 'reconcile': False, 'account_type': 'asset_current'},

    # Activos corrientes - Transitorias
    {'code': '11122', 'name': 'Transitoria entradas de dinero BAC COL', 'reconcile': True, 'account_type': 'asset_current'},
    {'code': '11123', 'name': 'Transitoria salidas de dinero BAC COL', 'reconcile': True, 'account_type': 'asset_current'},

    # Pasivos corrientes
    {'code': '200.001.000.000.000', 'name': 'Cuentas por pagar', 'reconcile': True, 'account_type': 'liability_payable'},
    {'code': '200.002.001.000.000', 'name': 'Renta', 'reconcile': True, 'account_type': 'liability_payable'},
    {'code': '200.002.002.000.000', 'name': 'Impuesto Ventas por Pagar 13%', 'reconcile': False, 'account_type': 'liability_current'},
    {'code': '200.002.003.000.000', 'name': 'Cruz Roja', 'reconcile': False, 'account_type': 'liability_current'},
    {'code': '200.002.004.000.000', 'name': 'Bomberos 9-1-1', 'reconcile': False, 'account_type': 'liability_current'},
    {'code': '200.002.005.000.000', 'name': 'Fonatel', 'reconcile': True, 'account_type': 'liability_payable'},
    {'code': '200.003.000.000.000', 'name': 'Gastos acumulados', 'reconcile': True, 'account_type': 'liability_current'},

    # Pasivos no circulantes
    {'code': '210.001.001.000.000', 'name': 'OP- 292002881', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.002.000.000', 'name': 'Deuda LP Joaquin Ulate', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.003.000.000', 'name': 'Deuda Fabian MonteneFro', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.004.000.000', 'name': 'Cuenta por paFar Intercompañia', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.005.000.000', 'name': 'OP- 292003107', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.006.000.000', 'name': 'Op. 15-14-36008523', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.007.000.000', 'name': 'Op. 292004231', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.008.000.000', 'name': 'Op. 15-14-26062493', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.009.000.000', 'name': 'Op. Leasing Scotiabank Activo 87146', 'reconcile': False, 'account_type': 'liability_non_current'},
    {'code': '210.001.010.000.000', 'name': 'Op. 15-14-26087805', 'reconcile': False, 'account_type': 'liability_non_current'},

    # Capital
    {'code': '300.001.001.000.000', 'name': 'Capital Social', 'reconcile': False, 'account_type': 'equity'},
    {'code': '300.002.000.000.000', 'name': 'Aporte de socios', 'reconcile': False, 'account_type': 'equity'},
    {'code': '300.003.000.000.000', 'name': 'Utilidades Acumuladas', 'reconcile': False, 'account_type': 'equity'},
    {'code': '300.004.000.000.000', 'name': 'Reserva LeFal', 'reconcile': False, 'account_type': 'equity'},

    # Ingreso
    {'code': '400.001.001.001.000', 'name': 'Servicios Internet', 'reconcile': False, 'account_type': 'income'},
    {'code': '400.001.001.002.000', 'name': 'Servicios Instalacion', 'reconcile': False, 'account_type': 'income'},
    {'code': '400.001.001.003.000', 'name': 'Servicios Alquiler / VPN', 'reconcile': False, 'account_type': 'income'},
    {'code': '400.001.001.004.000', 'name': 'Servicio Reconexión', 'reconcile': False, 'account_type': 'income'},
    {'code': '400.001.001.005.000', 'name': 'Servicios de TVip', 'reconcile': False, 'account_type': 'income'},
    {'code': '400.001.001.006.000', 'name': 'Ingreso por diferencial cambiario', 'reconcile': False, 'account_type': 'income'},

    # Gastos
    {'code': '700.100.001.000.000', 'name': 'Salarios', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.100.002.000.000', 'name': 'Prestaciones', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.100.005.000.000', 'name': 'Beneficio a Empleados', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.100.006.000.000', 'name': 'Aguinaldos', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.200.000.000.000', 'name': 'Equipo de Trabajo', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.300.000.000.000', 'name': 'Mantenim- y Reparacion Edificio / Torres/ Servidores/ Vehiculo', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.315.000.000.000', 'name': 'Honorarios Profesionales', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.321.000.000.000', 'name': 'Parqueos/ Peajes y Encomiendas', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.322.000.000.000', 'name': 'COMBUSTIBLES Y LUBRICANTES', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.325.000.000.000', 'name': 'Viaticos/ Hospedaje', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.326.000.000.000', 'name': 'Comisiones Banco#1', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.330.000.000.000', 'name': 'Servicios Publicos', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.331.000.000.000', 'name': 'Patente Municipal', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.340.000.000.000', 'name': 'Depreciacion activos y Amortizaciones', 'reconcile': False, 'account_type': 'expense_depreciation'},
    {'code': '700.350.000.000.000', 'name': 'Intereses Operaciones', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.351.000.000.000', 'name': 'Gasto por diferencial cambiario', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.352.000.000.000', 'name': 'Pago mensual cuota Op. Scotiabank', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.366.000.000.000', 'name': 'Suscripciones', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.367.000.000', 'name': 'Alquileres', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.378.003.000.000', 'name': 'Publicidad/ Redes', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.379.000.000.000', 'name': 'Ventas Monteverde/ Juntas/ San Juan Grande', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.394.001.000.000', 'name': 'Gastos Legales', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.510.495.001.000', 'name': 'Impuesto a las Sociedades', 'reconcile': False, 'account_type': 'expense'},
    {'code': '700.510.495.002.000', 'name': 'Cobros varios - Ajuste RT 2021-2022', 'reconcile': False, 'account_type': 'expense'},
    {'code': '999.999.999.999', 'name': 'Orden', 'reconcile': False, 'account_type': 'off_balance'},

]

for cuenta in cuentas_data:
    # Comprobar si la cuenta ya existe
    existing = models.execute_kw(db, uid, password, 'account.account', 'search', [[('code', '=', cuenta['code'])]])

    if not existing:
        # Si la cuenta no existe, la creamos
        models.execute_kw(db, uid, password, 'account.account', 'create', [{
            'code': cuenta['code'],
            'name': cuenta['name'],
            'reconcile': cuenta['reconcile'],
            'account_type': cuenta['account_type'],
        }])
        print(f"✅ Cuenta creada: {cuenta['code']} - {cuenta['name']}")
    else:
        # Si la cuenta ya existe, la actualizamos
        models.execute_kw(db, uid, password, 'account.account', 'write', [existing, {
            'name': cuenta['name'],
            'account_type': cuenta['account_type'],
            'reconcile': cuenta['reconcile'],
        }])
        print(f"🔄 Cuenta actualizada: {cuenta['code']} - {cuenta['name']}")
