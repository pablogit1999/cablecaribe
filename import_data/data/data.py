# -*- coding: utf-8 -*-
import os
import openpyxl

# Modelos de Odoo
STATE = env['res.country.state']
COUNTY = env['res.country.county']
DISTRICT = env['res.country.district']

# ⚙️ Configura aquí el país al que pertenecen estas provincias
# (opcional, si tu modelo lo requiere)
COUNTRY_ID = env.ref('base.cr').id if False else False  # ejemplo: Ecuador; pon False si no quieres usarlo

# 📄 Nombre del archivo y hoja
nombre_archivo = 'data.xlsx'           # cámbialo si se llama distinto
sheet_name = 'Canton'                  # en tu archivo la hoja se llama "Canton"

# Ruta del archivo (asumiendo que está en el mismo directorio que este script)
ruta_script = os.path.dirname(os.path.abspath(__file__))
ruta_xlsx = os.path.join(ruta_script, nombre_archivo)

if not os.path.exists(ruta_xlsx):
    raise FileNotFoundError("No se encuentra el archivo: %s" % ruta_xlsx)

# Cargar archivo
wb = openpyxl.load_workbook(ruta_xlsx, data_only=True)
sheet = wb[sheet_name]

# Contadores
creados_state = creados_county = creados_district = 0

for row in sheet.iter_rows(min_row=2, values_only=True):
    cod_prov, nombre_prov, cod_canton_full, nombre_canton, cod_distr_full, nombre_distr = row

    if not cod_prov or not nombre_prov:
        continue

    # --- Normalizar códigos como cadenas ---
    prov_code = str(int(cod_prov)).strip()

    canton_full = str(int(cod_canton_full)).strip()      # 101
    distrito_full = str(int(cod_distr_full)).strip()     # 10101

    # Código "propio" del cantón: quitar el prefijo de provincia
    if canton_full.startswith(prov_code):
        canton_code = canton_full[len(prov_code):] or canton_full
    else:
        canton_code = canton_full
    canton_code = canton_code.zfill(2)   # ej: "01"

    # Código "propio" del distrito: quitar prefijo provincia+cantón
    base = prov_code + canton_code       # ej: "1" + "01" = "101"
    if distrito_full.startswith(base):
        distr_code = distrito_full[len(base):] or distrito_full
    else:
        distr_code = distrito_full
    distr_code = distr_code.zfill(2)     # ej: "01"

    # ================== PROVINCIA (res.country.state) ==================
    state_domain = [('code', '=', prov_code)]
    if COUNTRY_ID:
        state_domain.append(('country_id', '=', COUNTRY_ID))

    state = STATE.search(state_domain, limit=1)
    if not state:
        vals = {
            'name': nombre_prov,
            'code': prov_code,
        }
        if COUNTRY_ID:
            vals['country_id'] = COUNTRY_ID
        state = STATE.create(vals)
        creados_state += 1
        print("✅ Provincia creada:", prov_code, nombre_prov)
    else:
        # Si quieres actualizar el nombre cuando ya existe, descomenta:
        # state.write({'name': nombre_prov})
        pass

    # ================== CANTÓN (res.country.county) ====================
    # Asumimos que tiene un campo state_id (Muchos cantones → 1 provincia)
    county = COUNTY.search([
        ('code', '=', canton_code),
        ('state_id', '=', state.id),
    ], limit=1)

    if not county:
        county = COUNTY.create({
            'name': nombre_canton,
            'code': canton_code,
            'state_id': state.id,
        })
        creados_county += 1
        print("✅ Cantón creado:", prov_code, "-", canton_code, nombre_canton)

    # ================== DISTRITO (res.country.district) ================
    # Asumimos que tiene un campo county_id
    district = DISTRICT.search([
        ('code', '=', distr_code),
        ('county_id', '=', county.id),
    ], limit=1)

    if not district:
        district = DISTRICT.create({
            'name': nombre_distr,
            'code': distr_code,
            'county_id': county.id,
        })
        creados_district += 1
        print("✅ Distrito creado:", prov_code, "-", canton_code, "-", distr_code, nombre_distr)

# Commit final (útil si lo corres desde shell/acción de servidor)
env.cr.commit()

print("\nResumen:")
print("Provincias creadas:", creados_state)
print("Cantones creados:  ", creados_county)
print("Distritos creados: ", creados_district)
