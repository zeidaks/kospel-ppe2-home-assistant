#!/usr/bin/env python3
"""Kospel Pico OTA: nosūta jaunu kospel.py uz Pico caur MQTT.
Lietošana:  python3 ota_send.py ../firmware/kospel.py
MQTT pieejas dati tiek ņemti no secrets.py šajā pašā mapē."""
import sys, os, time, zlib, base64, importlib.util
import paho.mqtt.client as mqtt

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("secrets", os.path.join(here, "secrets.py"))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "firmware", "kospel.py")
data = open(path, "rb").read()
compile(data.decode(), path, "exec")          # pārbaude jau datorā
crc = zlib.crc32(data) & 0xFFFFFFFF
status = []

def on_msg(c, u, m):
    t = m.payload.decode(errors="replace")
    status.append(t)
    print("Pico:", t, flush=True)

try:
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "kospel-ota")
except AttributeError:
    c = mqtt.Client("kospel-ota")
c.username_pw_set(S.MQTT_USER, S.MQTT_PASS)
c.on_message = on_msg
c.connect(S.MQTT_HOST, S.MQTT_PORT, 30)
c.loop_start()
c.subscribe("kospel/ota_status")
time.sleep(1); status.clear()

print(f"Sūta {path}: {len(data)} B, crc {crc:08x}")
c.publish("kospel/ota/begin", f"{len(data)} {crc:08x}", qos=1).wait_for_publish()
CH = 768
for i in range(0, len(data), CH):
    part = base64.b64encode(data[i:i + CH])
    c.publish("kospel/ota/chunk", b"%d:" % (i // CH) + part, qos=1).wait_for_publish()
    time.sleep(0.15)
c.publish("kospel/ota/end", "1", qos=1).wait_for_publish()

t0 = time.time()
while time.time() - t0 < 60:
    if any(s.startswith("OK running") for s in status):
        print("Atjaunināts un darbojas ✅"); break
    if any(s.startswith("ERR") for s in status):
        print("Kļūda ❌ — vecā versija paliek"); break
    time.sleep(0.5)
else:
    print("Nav apstiprinājuma 60 s laikā — pārbaudi kospel/ota_status")
c.loop_stop(); c.disconnect()
