# Kospel PPE2 <-> Home Assistant tilts (Pico 2 W, MicroPython)
# Kodols 1: UART pārsūtīšana displejs->PIC, PIC atbilžu parsēšana, setpoint ierakstīšana.
# Kodols 0: WiFi + MQTT (HA auto-discovery) + watchdog.
import time, _thread, network, json, os, binascii
from machine import UART, Pin, WDT
import secrets
from umqtt.simple import MQTTClient

VERSION = "0.9"
FLOW_K = 0.092      # r4 -> L/min (r4/10, korekcija -8% pēc spaiņa testa)
RATED_W = 15000     # 100% jauda = 15 kW (DIP iestatījums)
MUTE_MS = 6000   # pēc mūsu ieraksta tik ilgi nepārsūtam displeja ziņas -> displejs pārsinhronizējas
ADDR = 3
SP_MIN, SP_MAX = 30, 60
# True, ja arī NAST2 pin 3 (PIC TX) iet caur Pico: GP1 <- PIC, GP4 -> displejs.
# False: pin 3 paliek tieši savienots ar displeju, Pico tikai klausās.
PIC_TO_DISPLAY_THROUGH_PICO = False

u_pic = UART(0, 9600, tx=Pin(0), rx=Pin(1), rxbuf=1024)
u_disp = UART(1, 9600, tx=Pin(4), rx=Pin(5), rxbuf=1024)
led = Pin("LED", Pin.OUT)
buz = Pin(15, Pin.OUT, value=0)    # aktīvais pīkstulis uz GP15 (pin 20) + GND


def beep_on():
    return "beep_off" not in os.listdir()


def beep(pattern=(80, 80, 80)):
    # pattern: ieslēgts, izslēgts, ieslēgts ... ms
    if not beep_on():
        return
    for i, ms in enumerate(pattern):
        buz.value(1 if i % 2 == 0 else 0)
        time.sleep_ms(ms)
    buz.value(0)


def blog(msg):
    try:
        if "boot_log.txt" in os.listdir() and os.stat("boot_log.txt")[6] > 3000:
            os.rename("boot_log.txt", "boot_log_old.txt")
        with open("boot_log.txt", "a") as f:
            f.write("%d %s %s\n" % (time.ticks_ms(), VERSION, msg))
    except Exception:
        pass


blog("start")


def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c


def frame(b):
    c = crc16(b)
    return bytes(b) + bytes((c & 0xFF, c >> 8))


ACK = frame([ADDR, 0x10, 0, 0x0B, 0, 1])

lock = _thread.allocate_lock()
shared = {"regs": None, "rx_ms": 0, "beat": 0, "pending": None, "result": None,
          "frames": 0, "bad": 0}


events = []


def log_evt(kind, data):
    with lock:
        events.append((time.ticks_ms(), kind, " ".join("%02X" % x for x in data)))
        if len(events) > 30:
            events.pop(0)


def core1():
    buf = bytearray()
    last_rx = time.ticks_us()
    disp_last = time.ticks_us()
    reply_end = None          # kad beidzās pēdējā derīgā PIC atbilde
    waiting_ack = None        # ticks_ms termiņš, ja gaidām mūsu ack
    tries = 0
    cur = None
    dbuf = bytearray()
    mute_until = None
    while True:
        now = time.ticks_us()
        shared["beat"] = time.ticks_ms()

        n = u_disp.any()
        if n:
            d = u_disp.read(n)
            if mute_until is not None and time.ticks_diff(time.ticks_ms(), mute_until) > 0:
                mute_until = None
                log_evt("mute_end", b"")
            if mute_until is None:
                u_pic.write(d)
            dbuf.extend(d)
            disp_last = now
        if dbuf and time.ticks_diff(now, disp_last) > 4000:
            df = bytes(dbuf)
            dbuf = bytearray()
            if len(df) > 1 and df[1] == 0x10:      # displeja ieraksts
                log_evt("disp_write_muted" if mute_until is not None else "disp_write", df)

        n = u_pic.any()
        if n:
            buf.extend(u_pic.read(n))
            last_rx = now

        if buf and time.ticks_diff(now, last_rx) > 4000:   # 4 ms klusums = rāmja beigas
            f = bytes(buf)
            buf = bytearray()
            is_ours = waiting_ack is not None and f == ACK
            if is_ours:
                mute_until = time.ticks_add(time.ticks_ms(), MUTE_MS)
                log_evt("mute_start", b"")
            if PIC_TO_DISPLAY_THROUGH_PICO and not is_ours:
                u_disp.write(f)
            if is_ours:
                waiting_ack = None
                with lock:
                    shared["pending"] = None
                    shared["result"] = ("ok", cur)
                cur = None
                tries = 0
            elif len(f) >= 5 and crc16(f[:-2]) == f[-2] | (f[-1] << 8):
                if f[1] == 3 and f[2] == 26 and len(f) == 31:
                    regs = [f[3 + i] << 8 | f[4 + i] for i in range(0, 26, 2)]
                    with lock:
                        shared["regs"] = regs
                        shared["rx_ms"] = time.ticks_ms()
                        shared["frames"] += 1
                    reply_end = now
            else:
                shared["bad"] += 1

        # mūsu ack neatnāca laikā
        if waiting_ack is not None and time.ticks_diff(time.ticks_ms(), waiting_ack) > 0:
            waiting_ack = None
            tries += 1
            if tries >= 3:
                with lock:
                    shared["pending"] = None
                    shared["result"] = ("fail", cur)
                cur = None
                tries = 0

        # ieraksts klusajā brīdī: 20 ms pēc PIC atbildes, displeja līnija klusa
        if (waiting_ack is None and reply_end is not None
                and shared["pending"] is not None
                and time.ticks_diff(now, reply_end) > 20000
                and time.ticks_diff(now, disp_last) > 20000
                and not buf and not u_disp.any()):
            cur = shared["pending"]
            u_pic.write(frame([ADDR, 0x10, 0, 0x0B, 0, 1, cur >> 8, cur & 0xFF]))
            log_evt("pico_write", bytes([cur]))
            waiting_ack = time.ticks_add(time.ticks_ms(), 150)
            reply_end = None


# ---------------- kodols 0: tīkls ----------------
wdt = WDT(timeout=8000)


def feed():
    # barojam watchdog tikai tad, ja kodols 1 vēl dzīvs
    if time.ticks_diff(time.ticks_ms(), shared["beat"]) < 3000:
        wdt.feed()


wlan = network.WLAN(network.STA_IF)


def clean_reset(client=None):
    blog("clean reset")
    try:
        if client:
            client.disconnect()
    except Exception:
        pass
    try:
        wlan.disconnect()
        wlan.active(False)
    except Exception:
        pass
    time.sleep(1)
    import machine
    machine.reset()


def wifi():
    if wlan.isconnected():
        return True
    # ja iepriekšējais mēģinājums neizdevās, restartējam WiFi čipu
    wlan.active(False)
    time.sleep(0.5)
    feed()
    wlan.active(True)
    wlan.connect(secrets.WIFI_SSID, secrets.WIFI_PASS)
    for _ in range(30):
        feed()
        if wlan.isconnected():
            return True
        time.sleep(0.5)
    return False


DEV = {"identifiers": ["kospel_ppe2"], "name": "Kospel PPE2", "manufacturer": "Kospel",
       "model": "PPE2 09/12/15 kW", "sw_version": VERSION}
AV = "kospel/status"
ST = "kospel/state"
CMD = "kospel/setpoint/set"
RST = "kospel/restart"
DBG = "kospel/debug"
BEEP_CMD = "kospel/beep/set"
BEEP_ST = "kospel/beep/state"
OTA = "kospel/ota/"          # begin / chunk / end
OTAS = "kospel/ota_status"
ota = {"f": None, "size": 0, "crc": 0, "got": 0, "seq": 0}
ota_msgs = []


def discovery(c):
    base = {"availability_topic": AV, "state_topic": ST, "device": DEV}

    def pub(comp, obj, extra):
        cfg = dict(base)
        cfg.update(extra)
        cfg["unique_id"] = "kospel_" + obj
        cfg["object_id"] = "kospel_" + obj
        c.publish("homeassistant/%s/kospel_ppe2/%s/config" % (comp, obj), json.dumps(cfg).encode("utf-8"), retain=True)
        feed()

    pub("number", "setpoint", {"name": "Iestatītā temperatūra", "command_topic": CMD,
        "value_template": "{{ value_json.setpoint }}", "min": SP_MIN, "max": SP_MAX, "step": 1,
        "unit_of_measurement": "°C", "mode": "box", "icon": "mdi:thermometer-water"})
    pub("sensor", "tin", {"name": "Ieejas temperatūra", "value_template": "{{ value_json.tin }}",
        "unit_of_measurement": "°C", "device_class": "temperature", "state_class": "measurement"})
    pub("sensor", "tout", {"name": "Izejas temperatūra", "value_template": "{{ value_json.tout }}",
        "unit_of_measurement": "°C", "device_class": "temperature", "state_class": "measurement"})
    pub("sensor", "flow", {"name": "Plūsma", "value_template": "{{ value_json.flow }}",
        "unit_of_measurement": "L/min", "state_class": "measurement", "icon": "mdi:water-pump"})
    pub("sensor", "power", {"name": "Sildīšanas jauda", "value_template": "{{ value_json.power }}",
        "unit_of_measurement": "%", "state_class": "measurement", "icon": "mdi:flash"})
    pub("sensor", "power_w", {"name": "Sildīšanas jauda W", "value_template": "{{ value_json.power_w }}",
        "unit_of_measurement": "W", "device_class": "power", "state_class": "measurement"})
    pub("binary_sensor", "running", {"name": "Karstais ūdens tek",
        "value_template": "{{ 'ON' if value_json.flow > 0 or value_json.power > 0 else 'OFF' }}",
        "device_class": "running"})
    pub("button", "restart", {"name": "Restartēt Pico", "command_topic": RST,
        "payload_press": "1", "entity_category": "config", "icon": "mdi:restart"})
    pub("switch", "beep", {"name": "Pīkstiens pie HA izmaiņām", "command_topic": BEEP_CMD,
        "state_topic": BEEP_ST, "payload_on": "ON", "payload_off": "OFF",
        "entity_category": "config", "icon": "mdi:volume-high"})
    pub("sensor", "regs", {"name": "Reģistri (diagnostika)", "value_template": "{{ value_json.regs | join(',') }}",
        "entity_category": "diagnostic", "icon": "mdi:code-array"})


def ota_msg(kind, msg):
    try:
        if kind == b"begin":
            size, crc = msg.decode().split()
            if ota["f"]:
                ota["f"].close()
            ota.update(f=open("kospel_new.py", "wb"), size=int(size), crc=int(crc, 16), got=0, seq=0)
            ota_msgs.append("begin %s" % size)
        elif kind == b"chunk":
            n, data = msg.split(b":", 1)
            if ota["f"] is None or int(n) != ota["seq"]:
                ota_msgs.append("ERR seq %s" % n)
                return
            raw = binascii.a2b_base64(data)
            ota["f"].write(raw)
            ota["got"] += len(raw)
            ota["seq"] += 1
        elif kind == b"end":
            ota["f"].close()
            ota["f"] = None
            data = open("kospel_new.py", "rb").read()
            c = binascii.crc32(data) & 0xFFFFFFFF
            if len(data) != ota["size"] or c != ota["crc"]:
                ota_msgs.append("ERR size/crc %d %08x" % (len(data), c))
                return
            compile(data.decode(), "kospel_new.py", "exec")
            del data
            fs = os.listdir()
            if "kospel_old.py" in fs:
                os.remove("kospel_old.py")
            os.rename("kospel.py", "kospel_old.py")
            os.rename("kospel_new.py", "kospel.py")
            with open("trying", "w") as tf:
                tf.write("0")
            ota_msgs.append("OK installed, restarting")
            blog("ota installed")
            ota["reboot"] = True
    except Exception as e:
        ota_msgs.append("ERR %s" % e)


def on_msg(topic, msg):
    if topic.startswith(OTA.encode()):
        ota_msg(topic[len(OTA):], msg)
        return
    if topic == BEEP_CMD.encode():
        if msg == b"ON":
            try:
                os.remove("beep_off")
            except OSError:
                pass
        elif msg == b"OFF":
            with open("beep_off", "w") as bf:
                bf.write("1")
        ota["beep_st"] = True
        return
    if topic == RST.encode():
        ota["restart"] = True
        return
    try:
        v = int(float(msg))
    except Exception:
        return
    if SP_MIN <= v <= SP_MAX:
        with lock:
            shared["pending"] = v


def mqtt():
    c = MQTTClient("kospel-pico", secrets.MQTT_HOST, port=secrets.MQTT_PORT,
                   user=secrets.MQTT_USER, password=secrets.MQTT_PASS, keepalive=60)
    c.set_last_will(AV, "offline", retain=True)
    c.set_callback(on_msg)
    blog("mqtt connecting")
    c.connect()
    blog("mqtt connected")
    feed()
    discovery(c)
    c.subscribe(CMD)
    c.subscribe(RST)
    c.subscribe(BEEP_CMD)
    c.publish(BEEP_ST, b"ON" if beep_on() else b"OFF", retain=True)
    c.subscribe(OTA + "#")
    if "trying" in os.listdir():          # jaunā versija veiksmīgi pieslēdzās
        os.remove("trying")
        c.publish(OTAS, ("OK running " + VERSION).encode(), retain=True)
    return c


def main():
    _thread.start_new_thread(core1, ())
    time.sleep(0.2)
    client = None
    last_pub = 0
    last_sent = None
    avail = None
    next_try = 0
    last_ping = 0
    while True:
        feed()
        led.toggle()
        now = time.ticks_ms()
        if client is None and time.ticks_diff(now, next_try) >= 0:
            try:
                ok = wifi()
                blog("wifi %s" % ok)
                if ok:
                    client = mqtt()
                    avail = None
                    last_sent = None
            except Exception as e:
                print("mqtt kļūda", e)
                blog("mqtt err %r" % e)
                client = None
            next_try = time.ticks_add(time.ticks_ms(), 15000)
        if client:
            try:
                client.check_msg()
                if time.ticks_diff(now, last_ping) > 30000:
                    client.ping()
                    client.publish(AV, avail or "offline", retain=True)
                    last_ping = now
                with lock:
                    ev = events[:]
                    events.clear()
                for t, k, h in ev:
                    client.publish(DBG, ("%d %s %s" % (t, k, h)).encode())
                while ota_msgs:
                    client.publish(OTAS, ota_msgs.pop(0).encode(), retain=True)
                if ota.get("reboot") or ota.get("restart"):
                    time.sleep(0.5)
                    clean_reset(client)
                with lock:
                    regs = shared["regs"]
                    age = time.ticks_diff(now, shared["rx_ms"])
                    res = shared["result"]
                    shared["result"] = None
                link = regs is not None and age < 5000
                a = "online" if link else "offline"
                if a != avail:
                    client.publish(AV, a, retain=True)
                    avail = a
                if res:
                    print("ieraksts", res)
                    if res[0] == "ok":
                        beep()                 # dubults pīkstiens: mainīts no HA
                if ota.get("beep_st"):
                    ota["beep_st"] = False
                    client.publish(BEEP_ST, b"ON" if beep_on() else b"OFF", retain=True)
                if link:
                    st = {"setpoint": regs[6], "tin": regs[2], "tout": regs[3],
                          "flow": round(regs[4] * FLOW_K, 2), "power": regs[5],
                          "power_w": regs[5] * RATED_W // 100, "regs": regs}
                    s = json.dumps(st)
                    if s != last_sent or time.ticks_diff(now, last_pub) > 60000:
                        if time.ticks_diff(now, last_pub) > 2000 or res:
                            client.publish(ST, s.encode("utf-8"), retain=True)
                            last_sent = s
                            last_pub = now
            except Exception as e:
                print("mqtt zuda", e)
                client = None
        time.sleep(0.1)


main()
