# ================================================================
# db.py — Conexión a la base de datos y esquema de tablas
# ================================================================
# Este archivo tiene DOS responsabilidades:
#   1. Abrir y cerrar la conexión con PostgreSQL (Supabase)
#   2. Crear las tablas si aún no existen (solo la primera vez)
#
# CONCEPTO CLAVE — ¿Qué es PostgreSQL?
#   Es un sistema de base de datos relacional. Los datos se guardan
#   en TABLAS (como hojas de cálculo) con filas y columnas definidas.
#   Supabase nos da una base de datos PostgreSQL en la nube gratis.
# ================================================================

import os          # Módulo estándar de Python para leer variables del sistema
import psycopg2    # El driver que conecta Python con PostgreSQL
from dotenv import load_dotenv  # Lee el archivo .env

# ----------------------------------------------------------------
# Cargar las variables de entorno desde el archivo .env
# Esto convierte DATABASE_URL=xxx del archivo .env en una variable
# accesible con os.getenv("DATABASE_URL")
# ----------------------------------------------------------------
load_dotenv()


def get_connection():
    """
    Abre y devuelve una conexión a la base de datos PostgreSQL.

    ¿Qué es una conexión?
    Es como abrir un canal de comunicación entre tu programa Python
    y el servidor de base de datos. Por este canal van y vienen
    las consultas SQL y sus resultados.

    Retorna: Un objeto 'connection' de psycopg2 listo para usar.
    """
    # os.getenv lee el valor de DATABASE_URL desde el archivo .env
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError(
            "No se encontró DATABASE_URL en el archivo .env. "
            "Asegúrate de configurar tus credenciales de Supabase."
        )

    # psycopg2.connect() abre la conexión usando la URL de Supabase
    # La URL tiene este formato:
    #   postgresql://usuario:contraseña@host:puerto/nombre_db
    connection = psycopg2.connect(database_url)
    return connection


def init_db():
    """
    Crea las tablas en la base de datos si todavía no existen.

    Esta función se llama UNA SOLA VEZ al arrancar el servidor.
    Si las tablas ya existen, no hace nada (gracias a IF NOT EXISTS).

    CONCEPTO — ¿Qué es SQL?
    Es el lenguaje para hablar con bases de datos relacionales.
    CREATE TABLE crea una tabla nueva.
    INSERT agrega filas.
    SELECT lee filas.
    UPDATE modifica filas.
    DELETE elimina filas.
    """

    # Abrimos la conexión
    conn = get_connection()

    # Un 'cursor' es el objeto que ejecuta las consultas SQL.
    # Piénsalo como el "lápiz" que escribe en la base de datos.
    cursor = conn.cursor()

    # ----------------------------------------------------------------
    # TABLA: mediciones
    # Guarda cada registro de una cuchilla con todos sus cálculos.
    #
    # Estructura de la tabla:
    #   id          → Número único autoincremental (clave primaria)
    #   molino      → Cuál molino: 'PM2', 'PM3', 'PM4' o 'PM5'
    #   cuchilla_id → El nombre/código que le da el operario (ej: C-001)
    #   fecha       → Fecha de la medición en formato AAAA-MM-DD
    #   punto_a     → Medición en el extremo izquierdo (cm)
    #   punto_b     → Medición en el centro (cm)
    #   punto_c     → Medición en el extremo derecho (cm)
    #   promedio_cm → Promedio de los 3 puntos en cm
    #   promedio_mm → Promedio en mm
    #   desgaste_mm → Desgaste promedio respecto al nominal (mm)
    #   variacion_mm→ Diferencia entre el punto mayor y menor (mm)
    #   desgaste_pct→ Porcentaje de desgaste respecto al nominal
    #   estado      → 'ok', 'warn' o 'danger'
    #   creado_en   → Timestamp automático de cuándo se guardó el registro
    # ----------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mediciones (
            id            SERIAL PRIMARY KEY,
            molino        VARCHAR(10)   NOT NULL,
            cuchilla_id   VARCHAR(50)   NOT NULL,
            fecha         DATE          NOT NULL,
            punto_a       NUMERIC(8,3)  NOT NULL,
            punto_b       NUMERIC(8,3)  NOT NULL,
            punto_c       NUMERIC(8,3)  NOT NULL,
            promedio_cm   NUMERIC(8,4)  NOT NULL,
            promedio_mm   NUMERIC(8,3)  NOT NULL,
            desgaste_mm   NUMERIC(8,3)  NOT NULL,
            variacion_mm  NUMERIC(8,3)  NOT NULL,
            desgaste_pct  NUMERIC(6,2)  NOT NULL,
            estado        VARCHAR(10)   NOT NULL,
            creado_en     TIMESTAMPTZ   DEFAULT NOW()
        );
    """)

    # ----------------------------------------------------------------
    # ÍNDICES — Aceleran las búsquedas en la tabla.
    # Sin índices, buscar todos los registros de PM2 requeriría
    # revisar CADA fila. Con un índice, la búsqueda es instantánea.
    # ----------------------------------------------------------------

    # Índice por molino: acelera consultas como "dame todos los de PM2"
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_mediciones_molino
        ON mediciones(molino);
    """)

    # Índice por fecha: acelera ordenar y filtrar por fecha
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_mediciones_fecha
        ON mediciones(fecha);
    """)

    # ----------------------------------------------------------------
    # commit() confirma y guarda permanentemente los cambios.
    # En bases de datos, los cambios son temporales hasta que
    # llamas a commit(). Si algo falla antes, se revierten solos.
    # ----------------------------------------------------------------
    conn.commit()

    # Cerramos el cursor y la conexión para liberar recursos
    cursor.close()
    conn.close()

    print("✅ Base de datos inicializada correctamente.")
