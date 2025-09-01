# ========= Utilidad de normalización =========
import re, unicodedata

def norm(code):
    if code is None:
        return ''
    s = unicodedata.normalize('NFKC', str(code)).strip()
    s = re.sub(r'\s+', '', s)  # sin espacios
    return s

# ========= Parte 1: Eliminar cuentas existentes (excepto las permitidas) =========
codigos_permitidos = [
    '0.111101', '0.111201', '0.11121', '0.11122',
    '0.112001', '0.211001', '0.212101', '0.410001', '0.511301',
    '100.004.001.000.000','200.001.000.000.000','100.001.001.000.000',
    '200.002.002.000.000',
]
permitidos_norm = {norm(c) for c in codigos_permitidos}

# Solo cuentas de la compañía actual (más seguro)
all_accounts = env['account.account'].search([('company_id', '=', env.company.id)])

kept, deleted, deprecated = 0, 0, 0
for account in all_accounts:
    if norm(account.code) in permitidos_norm:
        print(f"✅ Conservando cuenta: {account.code} - {account.name}")
        kept += 1
        continue
    try:
        print(f"🗑️ Eliminando cuenta: {account.code} - {account.name}")
        account.unlink()
        env.cr.commit()
        deleted += 1
    except Exception as e:
        env.cr.rollback()
        # Si no se puede borrar (en uso, propiedades, etc.), deshabilitar
        account.deprecated = True
        env.cr.commit()
        print(f"⚠️ No se pudo eliminar {account.code}: {e}\n   → Marcada como 'Deprecated'.")
        deprecated += 1

print(f"\nResumen eliminación → Conservadas: {kept} | Eliminadas: {deleted} | Deprecated: {deprecated}\n")

# ========= Parte 2: Actualizar cuentas clave =========
cuenta_cobrar_actual  = env['account.account'].search([('code', '=', '0.112001'), ('company_id','=',env.company.id)], limit=1)
cuenta_pagar_actual   = env['account.account'].search([('code', '=', '0.211001'), ('company_id','=',env.company.id)], limit=1)
cuenta_efectivo_actual= env['account.account'].search([('code', '=', '0.111101'), ('company_id','=',env.company.id)], limit=1)
cuenta_impuesto       = env['account.account'].search([('code', '=', '0.212101'), ('company_id','=',env.company.id)], limit=1)

def safe_update_code(acc, new_code, new_name):
    """Evita choque de códigos: si ya existe otro con ese code, solo renombra."""
    if not acc:
        return
    conflict = env['account.account'].search([
        ('code', '=', new_code),
        ('company_id', '=', env.company.id),
        ('id', '!=', acc.id),
    ], limit=1)
    vals = {'name': new_name}
    if not conflict:
        vals['code'] = new_code
    acc.write(vals)
    env.cr.commit()
    print(f"🔄 Actualizada {acc.code} → name='{new_name}'" + ("" if conflict else f", code='{new_code}'"))

if cuenta_impuesto:
    safe_update_code(cuenta_impuesto, '200.002.002.000.000', 'Impuesto Ventas por Pagar 13%')

if cuenta_cobrar_actual:
    safe_update_code(cuenta_cobrar_actual, '100.004.001.000.000', 'Cuentas por cobrar')

if cuenta_efectivo_actual:
    safe_update_code(cuenta_efectivo_actual, '100.001.001.000.000', 'Caja Chica Colones Cuadrilla')

if cuenta_pagar_actual:
    safe_update_code(cuenta_pagar_actual, '200.001.000.000.000', 'Cuentas por pagar')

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

# Crear cuentas
for cuenta in cuentas_data:
    Account = env['account.account'].with_company(env.company.id)
    existing = Account.search([('code', '=', cuenta['code']), ('company_id','=',env.company.id)], limit=1)
    if not existing:
        Account.create(cuenta)
        print(f"✅ Cuenta creada: {cuenta['code']} - {cuenta['name']}")
    else:
        existing.write({
            'name': cuenta['name'],
            'account_type': cuenta['account_type'],
            'reconcile': cuenta.get('reconcile', False),
        })
        print(f"🔄 Cuenta actualizada: {cuenta['code']} - {cuenta['name']}")
    env.cr.commit()

