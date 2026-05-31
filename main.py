#!/usr/bin/env python3
import json
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, HTTPServer

from bme280 import BME280
from ltr559 import LTR559
from pms5003 import PMS5003, ReadTimeoutError
from enviroplus import gas

bme = BME280()
ltr = LTR559()
pms = PMS5003(device="/dev/ttyS0")

# Calibrated against reference thermometer (a glass of water)
FACTOR = 1.9
_cpu_temps = []

_latest_pm = {}
_pm_lock = threading.Lock()

HISTORY_SIZE = 10
history = {
    k: deque(maxlen=HISTORY_SIZE)
    for k in ["temperature", "pressure", "humidity", "light", "pm25", "pm1", "pm10"]
}
_history_lock = threading.Lock()


def get_cpu_temp():
    with open("/sys/class/thermal/thermal_zone0/temp") as f:
        return int(f.read()) / 1000.0


def compensated_temperature():
    global _cpu_temps
    cpu = get_cpu_temp()
    _cpu_temps = (_cpu_temps + [cpu])[-5:]
    avg_cpu = sum(_cpu_temps) / len(_cpu_temps)
    raw = bme.get_temperature()
    return raw - ((avg_cpu - raw) / FACTOR)


def pm_loop():
    while True:
        try:
            data = pms.read()
            with _pm_lock:
                with _history_lock:
                    history["pm1"].append(float(data.pm_ug_per_m3(1.0)))
                    history["pm25"].append(float(data.pm_ug_per_m3(2.5)))
                    history["pm10"].append(float(data.pm_ug_per_m3(10)))
                _latest_pm.update(
                    {
                        "pm1": float(data.pm_ug_per_m3(1.0)),
                        "pm25": float(data.pm_ug_per_m3(2.5)),
                        "pm10": float(data.pm_ug_per_m3(10)),
                    }
                )
        except ReadTimeoutError:
            pass
        time.sleep(5)


def env_loop():
    while True:
        with _history_lock:
            history["temperature"].append(round(compensated_temperature(), 2))
            history["pressure"].append(round(bme.get_pressure(), 2))
            history["humidity"].append(round(bme.get_humidity(), 2))
            history["light"].append(round(ltr.get_lux(), 2))
        time.sleep(15)


threading.Thread(target=pm_loop, daemon=True).start()
threading.Thread(target=env_loop, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # ty: ignore
        pass

    def send_json(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/env":
            gas_data = gas.read_all()
            with _pm_lock:
                pm = dict(_latest_pm)
            with _history_lock:
                hist = {k: list(v) for k, v in history.items()}
            self.send_json(
                {
                    "temperature": round(compensated_temperature(), 2),
                    "pressure": round(bme.get_pressure(), 2),
                    "humidity": round(bme.get_humidity(), 2),
                    "light": round(ltr.get_lux(), 2),
                    "gas": {
                        "oxidising": round(gas_data.oxidising, 2),
                        "reducing": round(gas_data.reducing, 2),
                        "nh3": round(gas_data.nh3, 2),
                    },
                    "pm": pm,
                    "history": hist,
                }
            )
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    print("Listening on :8080")
    server.serve_forever()
