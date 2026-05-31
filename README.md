# enviro-plus-server

Minimal HTTP sensor server for the Pimoroni Enviro+ HAT on a Raspberry Pi Zero W.
Serves live air quality, temperature, humidity, pressure, light, gas, and particulate readings as JSON.

## Hardware

- Raspberry Pi Zero W
- Pimoroni Enviro+ HAT (BME280, LTR559, MICS6814, PMS5003 particulate sensor)

## OS

Raspberry Pi OS Lite (Bookworm).

## Python environment

Uses system Python 3.11 with pip. **Do not use uv** on a Pi Zero W — it cannot download prebuilt
CPython binaries for armv6, and building numpy from source takes hours. Instead:

```bash
sudo apt install python3-pip python3-dev python3-numpy libffi-dev portaudio19-dev
sudo pip3 install enviroplus bme280 ltr559 pms5003 --break-system-packages
```

System numpy (1.24.2) is used directly.

## Interfaces required

Enable via `sudo raspi-config` → Interface Options:
- I2C (BME280, LTR559, MICS6814)
- SPI (display/gas sensor)
- Serial Port — hardware enabled, login shell **disabled** (PMS5003 uses /dev/ttyS0 on Zero W)

Note: the PMS5003 device is `/dev/ttyS0` on the Pi Zero W, not `/dev/ttyAMA0`.

## Configuration

Temperature compensation factor is set to `FACTOR = 1.9` — empirically calibrated against a reference thermometer (a glass of water). The default in Pimoroni examples (2.25) reads high on this hardware.

## API

### `GET /env`

Returns current sensor readings plus a rolling history (last 10 readings, ~2.5 minutes at default
interval) for temperature, pressure, humidity, light, and PM2.5.

```json
{
  "timestamp": "2026-01-01T12:00:00.000000",
  "temperature": 21.4,
  "pressure": 1013.2,
  "humidity": 45.1,
  "light": 38.9,
  "gas": {
    "oxidising": 95000.0,
    "reducing": 230000.0,
    "nh3": 12000.0
  },
  "pm": {
    "pm1": 4.0,
    "pm25": 8.0,
    "pm10": 10.0
  },
  "history": {
    "temperature": [21.1, 21.2, 21.4],
    "pressure": [1013.1, 1013.2, 1013.2],
    "humidity": [45.0, 45.1, 45.1],
    "light": [38.5, 38.8, 38.9],
    "pm25": [7.0, 8.0, 8.0]
  }
}
```

Gas values (oxidising, reducing, nh3) are in Ohms. The MICS6814 requires ~30 minutes warm-up after
power-on before readings stabilise.

PM readings are in µg/m³. WHO 24-hour guideline for PM2.5 is 15 µg/m³.

## Systemd service

```bash
sudo systemctl enable enviro-server
sudo systemctl start enviro-server
sudo systemctl status enviro-server
```

Service file: `/etc/systemd/system/enviro-server.service`

## Noise sensor

The Enviro+ has a mic header but no onboard microphone — it is a bare connector. Noise endpoint is not implemented.
