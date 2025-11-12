import pandas as pd
import unicodedata
import re
import os

# Suponiendo que 'env' está correctamente configurado en tu entorno
PARTNER = env['res.partner']
QUINTIL = env['cc.isp.quintil']  # El modelo para los quintiles

# Función para sanitizar texto
def sanitize_text(value):
    if not isinstance(value, str):
        return ''
    value = value.strip()
    value = unicodedata.normalize('NFKD', value).encode('ASCII', 'ignore').decode('utf-8')
    return re.sub(r'[^\w\s\-.,@]', '', value)


# Función para sanitizar columnas
def sanitize_columns(columns):
    return [sanitize_text(col).lower().replace(' ', '') for col in columns]


# Entrada del usuario para el nombre del archivo Excel
nombre_archivo = input("📄 Ingresa el nombre del archivo Excel (ej. datos.xlsx): ").strip()

# Construir la ruta completa del archivo usando el directorio actual
ruta_actual = os.path.dirname(os.path.abspath(__file__))  # Ruta del script actual
ruta_archivo = os.path.join(ruta_actual, nombre_archivo)  # Ruta completa del archivo Excel

# Nombre de la hoja a leer
nombre_hoja = 'Beneficio Servicio'

# Cargar el archivo Excel con pandas especificando el nombre de la hoja
df = pd.read_excel(ruta_archivo, sheet_name=nombre_hoja, dtype=str)

# Imprimir las columnas y su índice para verificar
print("Índice de las columnas:", df.columns)

# Limpiar las columnas (quitar espacios y poner todo en minúsculas)
df.columns = sanitize_columns(df.columns)

# Verificar si la columna 'identificación' está en el DataFrame después de la sanitización
if 'identificacion' not in df.columns:
    print("La columna 'identificación' no se encuentra en el archivo después de sanitizar.")
    print("Las columnas disponibles son:", df.columns)
else:
    # Seleccionar las columnas por índice (suponiendo que 'identificación' está en la columna 0, 'numerocuota' en la columna 5, etc.)
    df_filtrado = df.iloc[:, [0, 5, 8]]  # Aquí seleccionamos las columnas por su índice

    # Renombrar las columnas para facilitar el uso
    df_filtrado.columns = ['identificacion', 'numerocuota', 'subsidiomensual']

    # Lógica para asignar el quintil según el SubsidioMensual
    def obtener_quintil(subsidio_mensual):
        if subsidio_mensual == '4000':
            return 'QUINTIL 3'
        elif subsidio_mensual == '6000':
            return 'QUINTIL 2'
        elif subsidio_mensual == '8000':
            return 'QUINTIL 1'
        else:
            return 'DESCONOCIDO'

    # Lógica para actualizar los contactos en el sistema
    for _, row in df_filtrado.iterrows():
        print('Esto es el row', row)
        identificacion = row['identificacion']
        numero_cuota = row['numerocuota']
        subsidio_mensual = row['subsidiomensual']

        # Asignar el quintil
        quintil = obtener_quintil(subsidio_mensual)

        # Buscar el quintil_id en el modelo correspondiente
        quintil_obj = QUINTIL.search([('name', '=', quintil)], limit=1)

        if quintil_obj:
            # Buscar al contacto en la base de datos por identificación (supuesto campo 'vat')
            partner = PARTNER.search([('vat', '=', identificacion)], limit=1)
            if partner:
                partner.write({
                    'subsidy_months_old': numero_cuota,  # Número de Cuota
                    'quintil_id': quintil_obj.id  # Quintil encontrado en la base de datos
                })
                print(f"  Contacto actualizado: {identificacion}")
                # Hacer commit después de cada actualización
                env.cr.commit()  # Commit para guardar los cambios en la base de datos
            else:
                print(f"  No se encontró el contacto con Identificación: {identificacion}")
        else:
            print(f"  No se encontró el quintil '{quintil}' en la base de datos.")

    print("Actualización completada.")
