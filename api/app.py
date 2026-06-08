"""
API de Sensores Climáticos
Consulta temperatura desde Open-Meteo y persiste en PostgreSQL.
La variable INSTANCE_NAME identifica cuál instancia atendió cada request.
"""

import os
import time
import requests
import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request
from datetime import datetime, timezone

app = Flask(__name__)

# ── Configuración ──────────────────────────────────────────────
INSTANCE  = os.getenv("INSTANCE_NAME", "API-?")
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "db"),
    "port":     int(os.getenv("DB_PORT", 5432)),
    "dbname":   os.getenv("DB_NAME", "clima"),
    "user":     os.getenv("DB_USER", "clima_user"),
    "password": os.getenv("DB_PASS", "clima_pass"),
}

# Coordenadas de las ciudades soportadas
CIUDADES = {
    "tegucigalpa": {"lat": 14.0818, "lon": -87.2068, "nombre": "Tegucigalpa"},
    "san pedro sula": {"lat": 15.5000, "lon": -88.0333, "nombre": "San Pedro Sula"},
    "sps":          {"lat": 15.5000, "lon": -88.0333, "nombre": "San Pedro Sula"},
}


def get_db():
    """Retorna una conexión a PostgreSQL con reintentos."""
    for intento in range(5):
        try:
            return psycopg2.connect(**DB_CONFIG)
        except psycopg2.OperationalError:
            time.sleep(2 ** intento)
    raise RuntimeError("No se pudo conectar a la base de datos.")


def fetch_temperatura(lat: float, lon: float) -> float:
    """Consulta Open-Meteo y devuelve la temperatura actual en °C."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current_weather=true"
        "&temperature_unit=celsius"
        "&timezone=America%2FTegucigalpa"
    )
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return float(data["current_weather"]["temperature"])


def guardar_lectura(ciudad: str, temp: float, lat: float, lon: float):
    """Inserta la lectura en la base de datos."""
    sql = """
        INSERT INTO temperatura_lecturas
            (ciudad, temperatura, unidad, latitud, longitud, instancia, leida_en)
        VALUES (%s, %s, '°C', %s, %s, %s, %s)
    """
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (ciudad, temp, lat, lon, INSTANCE, datetime.now(timezone.utc)))
        conn.commit()
    finally:
        conn.close()


# ── Endpoints ──────────────────────────────────────────────────

@app.route("/temperatura", methods=["GET"])
def temperatura():
    """
    GET /temperatura?ciudad=tegucigalpa
    Consulta Open-Meteo, persiste y devuelve JSON con la lectura.
    """
    ciudad_param = request.args.get("ciudad", "tegucigalpa").lower().strip()
    meta = CIUDADES.get(ciudad_param)
    if not meta:
        return jsonify({
            "error": f"Ciudad '{ciudad_param}' no soportada.",
            "ciudades_validas": list(CIUDADES.keys())
        }), 400

    try:
        temp = fetch_temperatura(meta["lat"], meta["lon"])
        guardar_lectura(meta["nombre"], temp, meta["lat"], meta["lon"])
        return jsonify({
            "ciudad":      meta["nombre"],
            "temperatura": temp,
            "unidad":      "°C",
            "latitud":     meta["lat"],
            "longitud":    meta["lon"],
            "instancia":   INSTANCE,
            "timestamp":   datetime.now(timezone.utc).isoformat(),
        })
    except requests.RequestException as e:
        return jsonify({"error": "Fallo al consultar Open-Meteo", "detalle": str(e)}), 502
    except Exception as e:
        return jsonify({"error": "Error interno", "detalle": str(e)}), 500


@app.route("/historial", methods=["GET"])
def historial():
    """
    GET /historial?ciudad=tegucigalpa&limit=50
    Devuelve las últimas lecturas almacenadas.
    """
    ciudad = request.args.get("ciudad", "").strip()
    limit  = min(int(request.args.get("limit", 50)), 500)

    conn = get_db()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if ciudad:
                cur.execute(
                    "SELECT * FROM temperatura_lecturas WHERE lower(ciudad) = %s "
                    "ORDER BY leida_en DESC LIMIT %s",
                    (ciudad.lower(), limit)
                )
            else:
                cur.execute(
                    "SELECT * FROM temperatura_lecturas ORDER BY leida_en DESC LIMIT %s",
                    (limit,)
                )
            rows = cur.fetchall()
        return jsonify({"instancia": INSTANCE, "total": len(rows), "lecturas": rows})
    finally:
        conn.close()


@app.route("/resumen", methods=["GET"])
def resumen():
    """GET /resumen — Min, max y promedio por ciudad (usa la vista SQL)."""
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM resumen_temperatura LIMIT 30")
            rows = cur.fetchall()
        return jsonify({"instancia": INSTANCE, "resumen": rows})
    finally:
        conn.close()


@app.route("/health", methods=["GET"])
def health():
    """Health check para Nginx / monitoreo."""
    return jsonify({"status": "ok", "instancia": INSTANCE})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
