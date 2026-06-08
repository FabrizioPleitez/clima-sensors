"""
Simulador de Sensores Climáticos
Envía peticiones periódicas al Load Balancer simulando sensores físicos
que miden temperatura en Tegucigalpa y San Pedro Sula.
"""

import os
import time
import requests
from datetime import datetime

API_URL = os.getenv("API_URL", "http://nginx/temperatura")
INTERVAL = int(os.getenv("INTERVAL_SECONDS", 30))

CIUDADES = ["tegucigalpa", "san pedro sula"]

print(f"[SENSOR] Iniciando simulador — intervalo: {INTERVAL}s — endpoint: {API_URL}")

# Espera inicial para que el stack levante completamente
time.sleep(15)

ciclo = 0
while True:
    ciclo += 1
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{timestamp}] ── Ciclo #{ciclo} ──────────────────────")

    for ciudad in CIUDADES:
        try:
            resp = requests.get(
                API_URL,
                params={"ciudad": ciudad},
                timeout=15
            )

            if resp.status_code == 200:
                data = resp.json()
                print(
                    f"  ✓ {data['ciudad']:20s} | "
                    f"{data['temperatura']:5.1f} {data['unidad']} | "
                    f"atendida por {data['instancia']}"
                )
            else:
                print(f"  ✗ {ciudad} — HTTP {resp.status_code}: {resp.text[:80]}")

        except requests.exceptions.ConnectionError:
            print(f"  ✗ {ciudad} — No se pudo conectar al Load Balancer (esperando...)")
        except requests.exceptions.Timeout:
            print(f"  ✗ {ciudad} — Timeout al consultar la API")
        except Exception as e:
            print(f"  ✗ {ciudad} — Error inesperado: {e}")

        # Pequeña pausa entre ciudades del mismo ciclo
        time.sleep(2)

    print(f"  Próximo ciclo en {INTERVAL}s...")
    time.sleep(INTERVAL)
