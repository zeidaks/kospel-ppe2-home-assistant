#!/usr/bin/env python3
"""
Kospel PPE2 UART sniferis (CP2102 / jebkurš USB-UART adapteris).

Pieslēgums:  adaptera GND -> NAST2 pin 4,  adaptera RXI -> NAST2 pin 3 (vai pin 2)
             adaptera TXO un VCC NEPIESLĒGT.

Lietošana:
  python3 kospel_sniff.py ports
  python3 kospel_sniff.py scan /dev/cu.usbserial-0001
  python3 kospel_sniff.py log /dev/cu.usbserial-0001 9600
        (raksti piezīmi + Enter, lai ieliktu marķieri; Ctrl+C beidz)

Opcijas: --parity N|E|O  --gap 20 (ms)  --secs 4
"""
import argparse
import collections
import datetime
import sys
import threading
import time

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    sys.exit("Nav pyserial. Uzstādi:  pip3 install pyserial")

BAUDS = [9600, 19200, 4800, 38400, 57600, 115200, 2400, 1200, 14400, 28800, 76800, 250000]
PARITY = {"N": serial.PARITY_NONE, "E": serial.PARITY_EVEN, "O": serial.PARITY_ODD}


def read_packets(ser, seconds, gap_s, on_packet=None, stop=None):
    packets, buf, last, first_t = [], bytearray(), None, None
    t_end = time.time() + seconds if seconds else None

    def flush():
        nonlocal buf
        if buf:
            packets.append((first_t, bytes(buf)))
            if on_packet:
                on_packet(first_t, bytes(buf))
            buf = bytearray()

    while True:
        if t_end and time.time() > t_end:
            break
        if stop and stop.is_set():
            break
        chunk = ser.read(ser.in_waiting or 1)
        now = time.time()
        if chunk:
            if buf and last and now - last > gap_s:
                flush()
            if not buf:
                first_t = now
            buf += chunk
            last = now
        elif buf and last and now - last > gap_s:
            flush()
    flush()
    return packets


def score(packets):
    if not packets:
        return 0.0, "nekas nav saņemts"
    data = b"".join(p for _, p in packets)
    n = len(data)
    if n < 4:
        return 0.0, f"{n} baiti"
    lens = collections.Counter(len(p) for _, p in packets)
    len_consistency = lens.most_common(1)[0][1] / len(packets)
    repeats = collections.Counter(p for _, p in packets)
    repeat_ratio = sum(c for c in repeats.values() if c > 1) / len(packets)
    junk = (data.count(0x00) + data.count(0xFF)) / n
    s = 0.45 * len_consistency + 0.35 * repeat_ratio + 0.20 * (1 - junk)
    info = (f"{n} B, {len(packets)} paketes, biežākais garums {lens.most_common(1)[0][0]} "
            f"({len_consistency:.0%}), atkārtojas {repeat_ratio:.0%}, 00/FF {junk:.0%}")
    return s, info


def hexs(b):
    return " ".join(f"{x:02X}" for x in b)


def cmd_ports(_):
    for p in serial.tools.list_ports.comports():
        print(f"{p.device:30s} {p.description}")


def cmd_scan(a):
    results = []
    for baud in BAUDS:
        try:
            with serial.Serial(a.port, baud, parity=PARITY[a.parity], timeout=0.002) as ser:
                ser.reset_input_buffer()
                pk = read_packets(ser, a.secs, a.gap / 1000)
        except serial.SerialException as e:
            sys.exit(f"Neizdevās atvērt {a.port}: {e}")
        s, info = score(pk)
        results.append((s, baud, info, pk))
        print(f"{baud:>7} bod: punkti {s:.2f}  | {info}", flush=True)
    results.sort(key=lambda r: r[0], reverse=True)
    best = results[0]
    print("\n=== Labākais kandidāts:", best[1], "bod ===")
    for t, p in best[3][:15]:
        print(f"  [{len(p):3d}] {hexs(p)}")
    print(f"\nTālāk:  python3 kospel_sniff.py log {a.port} {best[1]}")


def cmd_log(a):
    fname = a.out or datetime.datetime.now().strftime("kospel_%Y%m%d_%H%M%S.log")
    stop = threading.Event()
    lock = threading.Lock()
    f = open(fname, "w", encoding="utf-8")
    t0 = time.time()
    f.write(f"# port={a.port} baud={a.baud} parity={a.parity} gap={a.gap}ms start={datetime.datetime.now()}\n")
    last_seen = {}

    def on_packet(t, p):
        line = f"{t - t0:9.3f} [{len(p):3d}] {hexs(p)}"
        with lock:
            f.write(line + "\n")
            f.flush()
        if last_seen.get(len(p)) != p:
            last_seen[len(p)] = p
            print(line, flush=True)

    def notes():
        print("Raksti piezīmi un spied Enter (piem. '40 -> 41'). Ctrl+C beidz.\n", flush=True)
        while not stop.is_set():
            try:
                txt = input()
            except EOFError:
                break
            with lock:
                f.write(f"{time.time() - t0:9.3f} ### {txt}\n")
                f.flush()
            print(f"--- marķieris: {txt}", flush=True)

    threading.Thread(target=notes, daemon=True).start()
    try:
        with serial.Serial(a.port, a.baud, parity=PARITY[a.parity], timeout=0.002) as ser:
            ser.reset_input_buffer()
            read_packets(ser, None, a.gap / 1000, on_packet=on_packet, stop=stop)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        f.close()
        print(f"\nSaglabāts: {fname}")


def main():
    ap = argparse.ArgumentParser(description="Kospel PPE2 UART sniferis")
    sub = ap.add_subparsers(dest="cmd")
    sub.required = True
    sub.add_parser("ports")
    s = sub.add_parser("scan")
    s.add_argument("port")
    s.add_argument("--secs", type=float, default=4)
    l = sub.add_parser("log")
    l.add_argument("port")
    l.add_argument("baud", type=int)
    l.add_argument("--out")
    for p in (s, l):
        p.add_argument("--parity", choices="NEO", default="N")
        p.add_argument("--gap", type=float, default=20)
    a = ap.parse_args()
    {"ports": cmd_ports, "scan": cmd_scan, "log": cmd_log}[a.cmd](a)


if __name__ == "__main__":
    main()
