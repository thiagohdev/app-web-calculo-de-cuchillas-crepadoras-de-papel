# ================================================================
# app.py — Servidor Flask: el corazón del backend
# ================================================================
# Este archivo crea un servidor web con Python que:
#   - Recibe peticiones HTTP desde el navegador (tu HTML)
#   - Procesa los datos (guarda, lee, elimina registros)
#   - Responde con JSON (un formato de datos que JavaScript entiende)
#
# CONCEPTO CLAVE — ¿Qué es una API REST?
#   Es un conjunto de "rutas" (URLs) que tu frontend puede llamar
#   para hacer operaciones. Cada ruta responde a un método HTTP:
#     GET    → Leer/consultar datos
#     POST   → Crear un nuevo registro
#     DELETE → Eliminar un registro
#
#   Ejemplo:
#     GET  /api/mediciones/PM2  →  Dame todos los registros de PM2
#     POST /api/mediciones      →  Guarda esta nueva medición
#     DELETE /api/mediciones/5  →  Elimina el registro con id=5
# ================================================================

import os
from flask import Flask, request, jsonify   # Las herramientas principales de Flask
from flask_cors import CORS                 # Para permitir peticiones desde el navegador
from dotenv import load_dotenv              # Para leer el archivo .env
from db import get_connection, init_db     # Nuestras funciones de base de datos

# Cargamos las variables de entorno al inicio
load_dotenv()

# ----------------------------------------------------------------
# Crear la aplicación Flask
# __name__ le dice a Flask el nombre del módulo actual (app.py).
# Flask lo usa internamente para encontrar archivos estáticos, etc.
# ----------------------------------------------------------------
app = Flask(__name__, static_folder="static", static_url_path="")

# ----------------------------------------------------------------
# Configuración de seguridad
# La SECRET_KEY la usa Flask para cosas criptográficas internas.
# Viene del archivo .env para no hardcodearla en el código.
# ----------------------------------------------------------------
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-key-insegura")

# ----------------------------------------------------------------
# CORS — Cross-Origin Resource Sharing
# Por seguridad, los navegadores bloquean peticiones JavaScript
# a servidores de dominios diferentes. CORS(app) lo permite.
# En producción deberías restringir esto a tu dominio específico.
# ----------------------------------------------------------------
CORS(app)


# ================================================================
# RUTA RAÍZ — Sirve el archivo HTML principal
# ================================================================
@app.route("/")
def index():
    """
    Cuando el usuario abre la app en el navegador, Flask le sirve
    el archivo index.html que está en la carpeta 'static/'.
    
    El decorador @app.route("/") le dice a Flask:
    "cuando alguien visite la URL raíz (/), ejecuta esta función".
    """
    return app.send_static_file("index.html")


# ================================================================
# ENDPOINT 1 — Guardar una nueva medición
# Método: POST
# URL: /api/mediciones
#
# El frontend envía los datos en formato JSON en el cuerpo
# de la petición. Flask los lee, valida, calcula y guarda en DB.
# ================================================================
@app.route("/api/mediciones", methods=["POST"])
def crear_medicion():
    """
    Recibe los datos de una cuchilla desde el formulario HTML,
    realiza los cálculos de desgaste y guarda el resultado en
    la base de datos PostgreSQL.

    Datos esperados en el body JSON:
    {
        "molino":      "PM2",
        "cuchilla_id": "C-001",
        "fecha":       "2026-04-11",
        "punto_a":     12.50,
        "punto_b":     12.45,
        "punto_c":     12.55
    }
    """

    # request.get_json() lee el cuerpo JSON de la petición HTTP
    datos = request.get_json()

    # ---- Validación de campos obligatorios ----
    # Verificamos que todos los campos necesarios estén presentes
    campos_requeridos = ["molino", "cuchilla_id", "fecha", "punto_a", "punto_b", "punto_c"]
    for campo in campos_requeridos:
        if campo not in datos:
            # jsonify convierte un diccionario Python a respuesta JSON
            # El segundo argumento (400) es el código HTTP de error
            # 400 = Bad Request (petición mal formada)
            return jsonify({"error": f"Falta el campo: {campo}"}), 400

    # ---- Extraer y convertir los valores ----
    molino      = str(datos["molino"]).strip().upper()
    cuchilla_id = str(datos["cuchilla_id"]).strip()
    fecha       = str(datos["fecha"])
    punto_a     = float(datos["punto_a"])
    punto_b     = float(datos["punto_b"])
    punto_c     = float(datos["punto_c"])

    # ---- Validar que el molino sea uno de los 4 válidos ----
    molinos_validos = ["PM2", "PM3", "PM4", "PM5"]
    if molino not in molinos_validos:
        return jsonify({"error": f"Molino inválido. Debe ser uno de: {molinos_validos}"}), 400

    # ---- Configuración de anchos nominales por molino ----
    # El ancho nominal es el ancho de fábrica (sin desgaste)
    anchos_nominales = {
        "PM2": 12.70,
        "PM3": 12.70,
        "PM4": 12.00,
        "PM5": 12.00
    }
    ancho_nominal = anchos_nominales[molino]

    # ---- Validar rango de valores ----
    max_permitido = ancho_nominal + 2  # Tolerancia de 2cm sobre el nominal
    for nombre, valor in [("punto_a", punto_a), ("punto_b", punto_b), ("punto_c", punto_c)]:
        if valor <= 0 or valor > max_permitido:
            return jsonify({
                "error": f"{nombre} fuera de rango. Ancho nominal para {molino}: {ancho_nominal} cm"
            }), 400

    # ================================================================
    # CÁLCULOS DE DESGASTE
    # Toda la lógica de cálculo vive aquí en el backend.
    # El frontend solo muestra los resultados.
    # ================================================================

    # Promedio de los 3 puntos en cm
    promedio_cm = round((punto_a + punto_b + punto_c) / 3, 4)

    # Promedio en mm (multiplicamos por 10)
    promedio_mm = round(promedio_cm * 10, 3)

    # Desgaste por punto: diferencia entre el nominal y lo medido (en mm)
    desgaste_a = round((ancho_nominal - punto_a) * 10, 3)
    desgaste_b = round((ancho_nominal - punto_b) * 10, 3)
    desgaste_c = round((ancho_nominal - punto_c) * 10, 3)

    # Desgaste promedio total en mm
    desgaste_mm = round((desgaste_a + desgaste_b + desgaste_c) / 3, 3)

    # Variación: diferencia entre el punto mayor y el menor (en mm)
    # Indica si el desgaste es uniforme o irregular a lo largo de la cuchilla
    variacion_mm = round((max(punto_a, punto_b, punto_c) - min(punto_a, punto_b, punto_c)) * 10, 3)

    # Porcentaje de desgaste respecto al ancho nominal
    desgaste_pct = round((desgaste_mm / (ancho_nominal * 10)) * 100, 2)

    # ---- Determinar el estado de la cuchilla ----
    # Umbrales: variación máxima = 1mm, desgaste máximo = 15%
    if desgaste_pct >= 15:
        estado = "danger"   # Descarte: desgaste excesivo
    elif variacion_mm > 1.0:
        estado = "warn"     # Advertencia: desgaste irregular
    else:
        estado = "ok"       # Dentro de parámetros aceptables

    # ================================================================
    # GUARDAR EN LA BASE DE DATOS
    # ================================================================
    try:
        conn   = get_connection()   # Abrir conexión
        cursor = conn.cursor()

        # INSERT INTO agrega una nueva fila a la tabla 'mediciones'
        # Los %s son placeholders que psycopg2 reemplaza de forma segura
        # (esto previene ataques de SQL Injection)
        cursor.execute("""
            INSERT INTO mediciones (
                molino, cuchilla_id, fecha,
                punto_a, punto_b, punto_c,
                promedio_cm, promedio_mm,
                desgaste_mm, variacion_mm, desgaste_pct, estado
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, creado_en
        """, (
            molino, cuchilla_id, fecha,
            punto_a, punto_b, punto_c,
            promedio_cm, promedio_mm,
            desgaste_mm, variacion_mm, desgaste_pct, estado
        ))

        # fetchone() obtiene la primera (y única) fila del resultado
        # RETURNING nos devuelve el id asignado y el timestamp
        fila = cursor.fetchone()
        nuevo_id   = fila[0]
        creado_en  = fila[1]

        conn.commit()   # Confirmar y guardar permanentemente
        cursor.close()
        conn.close()

        # Responder con los datos completos del registro creado
        # 201 = Created (código HTTP para "recurso creado exitosamente")
        return jsonify({
            "success": True,
            "data": {
                "id":           nuevo_id,
                "molino":       molino,
                "cuchilla_id":  cuchilla_id,
                "fecha":        fecha,
                "punto_a":      punto_a,
                "punto_b":      punto_b,
                "punto_c":      punto_c,
                "promedio_cm":  promedio_cm,
                "promedio_mm":  promedio_mm,
                "desgaste_mm":  desgaste_mm,
                "variacion_mm": variacion_mm,
                "desgaste_pct": desgaste_pct,
                "estado":       estado,
                "creado_en":    str(creado_en)
            }
        }), 201

    except Exception as error:
        # Si algo falla, revertimos la transacción y respondemos con error
        # 500 = Internal Server Error
        return jsonify({"error": f"Error al guardar en la base de datos: {str(error)}"}), 500


# ================================================================
# ENDPOINT 2 — Obtener todas las mediciones de un molino
# Método: GET
# URL: /api/mediciones/<molino>   ej: /api/mediciones/PM2
#
# El <molino> entre ángulos es una variable de ruta.
# Flask la captura automáticamente y la pasa como argumento.
# ================================================================
@app.route("/api/mediciones/<molino>", methods=["GET"])
def obtener_mediciones(molino):
    """
    Devuelve todos los registros de un molino específico,
    ordenados cronológicamente (del más antiguo al más reciente).
    """
    molino = molino.strip().upper()

    if molino not in ["PM2", "PM3", "PM4", "PM5"]:
        return jsonify({"error": "Molino inválido"}), 400

    try:
        conn   = get_connection()
        cursor = conn.cursor()

        # SELECT lee filas de la tabla
        # WHERE filtra solo las del molino solicitado
        # ORDER BY fecha ASC ordena del más antiguo al más reciente
        cursor.execute("""
            SELECT
                id, molino, cuchilla_id, fecha,
                punto_a, punto_b, punto_c,
                promedio_cm, promedio_mm,
                desgaste_mm, variacion_mm, desgaste_pct, estado,
                creado_en
            FROM mediciones
            WHERE molino = %s
            ORDER BY fecha ASC, creado_en ASC
        """, (molino,))

        # fetchall() trae TODAS las filas del resultado como lista de tuplas
        filas = cursor.fetchall()

        cursor.close()
        conn.close()

        # Convertir cada tupla en un diccionario legible para el frontend
        # Las columnas deben estar en el mismo orden que el SELECT de arriba
        columnas = [
            "id", "molino", "cuchilla_id", "fecha",
            "punto_a", "punto_b", "punto_c",
            "promedio_cm", "promedio_mm",
            "desgaste_mm", "variacion_mm", "desgaste_pct", "estado",
            "creado_en"
        ]

        # zip() combina columnas con valores para crear diccionarios
        registros = []
        for fila in filas:
            registro = {}
            for i, columna in enumerate(columnas):
                valor = fila[i]
                # Convertir tipos especiales a string para JSON
                # (las fechas y Decimals no son directamente serializables)
                if hasattr(valor, 'isoformat'):
                    valor = valor.isoformat()
                elif hasattr(valor, '__float__'):
                    valor = float(valor)
                registro[columna] = valor
            registros.append(registro)

        # 200 = OK (código HTTP por defecto cuando todo va bien)
        return jsonify({
            "success": True,
            "molino": molino,
            "total": len(registros),
            "data": registros
        }), 200

    except Exception as error:
        return jsonify({"error": f"Error al consultar la base de datos: {str(error)}"}), 500


# ================================================================
# ENDPOINT 3 — Eliminar una medición por su ID
# Método: DELETE
# URL: /api/mediciones/<id>   ej: /api/mediciones/7
# ================================================================
@app.route("/api/mediciones/<int:medicion_id>", methods=["DELETE"])
def eliminar_medicion(medicion_id):
    """
    Elimina un registro específico usando su ID único.
    El <int:medicion_id> indica que Flask debe convertir
    el valor de la URL a un número entero automáticamente.
    """
    try:
        conn   = get_connection()
        cursor = conn.cursor()

        # Primero verificamos que el registro exista
        cursor.execute("SELECT id FROM mediciones WHERE id = %s", (medicion_id,))
        if cursor.fetchone() is None:
            cursor.close()
            conn.close()
            return jsonify({"error": f"No se encontró ninguna medición con id={medicion_id}"}), 404

        # DELETE elimina la fila con ese id
        cursor.execute("DELETE FROM mediciones WHERE id = %s", (medicion_id,))
        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({
            "success": True,
            "message": f"Medición {medicion_id} eliminada correctamente."
        }), 200

    except Exception as error:
        return jsonify({"error": f"Error al eliminar: {str(error)}"}), 500


# ================================================================
# ENDPOINT 4 — Resumen estadístico de un molino
# Método: GET
# URL: /api/resumen/<molino>   ej: /api/resumen/PM3
#
# Usa funciones de agregación de SQL para calcular estadísticas
# directamente en la base de datos (más eficiente que hacerlo en Python)
# ================================================================
@app.route("/api/resumen/<molino>", methods=["GET"])
def resumen_molino(molino):
    """
    Devuelve estadísticas resumidas de todos los registros de un molino:
    total de mediciones, desgaste promedio, máximo desgaste,
    conteo de cuchillas en cada estado, etc.
    """
    molino = molino.strip().upper()

    if molino not in ["PM2", "PM3", "PM4", "PM5"]:
        return jsonify({"error": "Molino inválido"}), 400

    try:
        conn   = get_connection()
        cursor = conn.cursor()

        # AVG() calcula el promedio de una columna
        # MAX() obtiene el valor máximo
        # COUNT() cuenta filas, opcionalmente con filtro (FILTER WHERE)
        cursor.execute("""
            SELECT
                COUNT(*)                                          AS total,
                ROUND(AVG(desgaste_mm)::numeric, 3)              AS desgaste_promedio,
                ROUND(MAX(desgaste_mm)::numeric, 3)              AS desgaste_maximo,
                ROUND(MIN(desgaste_mm)::numeric, 3)              AS desgaste_minimo,
                COUNT(*) FILTER (WHERE estado = 'ok')            AS total_ok,
                COUNT(*) FILTER (WHERE estado = 'warn')          AS total_warn,
                COUNT(*) FILTER (WHERE estado = 'danger')        AS total_danger,
                MIN(fecha)                                        AS primera_fecha,
                MAX(fecha)                                        AS ultima_fecha
            FROM mediciones
            WHERE molino = %s
        """, (molino,))

        fila = cursor.fetchone()
        cursor.close()
        conn.close()

        # Si no hay datos, devolvemos ceros
        if fila is None or fila[0] == 0:
            return jsonify({
                "success": True,
                "molino": molino,
                "data": {
                    "total": 0,
                    "desgaste_promedio": 0,
                    "desgaste_maximo": 0,
                    "desgaste_minimo": 0,
                    "total_ok": 0,
                    "total_warn": 0,
                    "total_danger": 0,
                    "primera_fecha": None,
                    "ultima_fecha": None
                }
            }), 200

        return jsonify({
            "success": True,
            "molino": molino,
            "data": {
                "total":               int(fila[0]),
                "desgaste_promedio":   float(fila[1]) if fila[1] else 0,
                "desgaste_maximo":     float(fila[2]) if fila[2] else 0,
                "desgaste_minimo":     float(fila[3]) if fila[3] else 0,
                "total_ok":            int(fila[4]),
                "total_warn":          int(fila[5]),
                "total_danger":        int(fila[6]),
                "primera_fecha":       fila[7].isoformat() if fila[7] else None,
                "ultima_fecha":        fila[8].isoformat() if fila[8] else None
            }
        }), 200

    except Exception as error:
        return jsonify({"error": f"Error al calcular resumen: {str(error)}"}), 500


# ================================================================
# PUNTO DE ENTRADA DE LA APLICACIÓN
# ================================================================
# Este bloque solo se ejecuta cuando corres directamente:
#   python app.py
# NO se ejecuta cuando gunicorn importa el módulo en producción.
# ================================================================
if __name__ == "__main__":
    print("🔧 Inicializando base de datos...")
    init_db()   # Crear tablas si no existen

    print("🚀 Iniciando servidor Flask...")
    # debug=True activa recarga automática al guardar cambios
    # y muestra errores detallados en el navegador
    # NUNCA usar debug=True en producción
    app.run(
        host="0.0.0.0",   # Escucha en todas las interfaces de red
        port=5000,         # Puerto donde correrá el servidor
        debug=os.getenv("FLASK_ENV") == "development"
    )
