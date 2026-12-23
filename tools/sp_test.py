import os, sys, time, json, importlib.util, paho.mqtt.client as mqtt
spec = importlib.util.spec_from_file_location("s", os.path.join(os.path.dirname(os.path.abspath(__file__)), "secrets.py"))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
target = sys.argv[1] if len(sys.argv) > 1 else "55"
t0 = time.time()
last_sp = [None]

def on_msg(c, u, m):
    t = time.time() - t0
    p = m.payload.decode(errors="replace")
    if m.topic == "kospel/state":
        sp = json.loads(p)["setpoint"]
        if sp != last_sp[0]:
            print(f"{t:6.2f} STATE setpoint={sp}", flush=True); last_sp[0] = sp
    else:
        print(f"{t:6.2f} {m.topic.split('/')[-1]}: {p}", flush=True)

try: c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "kospel-test")
except AttributeError: c = mqtt.Client("kospel-test")
c.username_pw_set(S.MQTT_USER, S.MQTT_PASS)
c.on_message = on_msg
c.connect(S.MQTT_HOST, 1883, 30)
c.subscribe([("kospel/state", 0), ("kospel/debug", 0), ("kospel/status", 0)])
c.loop_start()
time.sleep(4)
print(f"{time.time()-t0:6.2f} >>> sūtu setpoint {target}", flush=True)
c.publish("kospel/setpoint/set", target)
time.sleep(20)
c.loop_stop()
