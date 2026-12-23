import serial, time, sys, datetime
from kospel_sniff import read_packets, hexs

port = sys.argv[1] if len(sys.argv) > 1 else '/dev/cu.usbserial-0001'
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 120
log = open(datetime.datetime.now().strftime('mon_%H%M%S.log'), 'w')

def crc(d):
    c = 0xFFFF
    for b in d:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c

prev = None
t0 = time.time()

def on_packet(t, p):
    global prev
    log.write(f"{t-t0:8.3f} {hexs(p)}\n"); log.flush()
    if len(p) < 5 or crc(p[:-2]).to_bytes(2, 'little') != p[-2:]:
        print(f"{t-t0:7.2f}  (nav derīga pakete) {hexs(p)}", flush=True)
        return
    if p[1] == 3 and len(p) == p[2] + 5:
        regs = [int.from_bytes(p[3+i:5+i], 'big') for i in range(0, p[2], 2)]
        if prev is None:
            print(f"{t-t0:7.2f}  START {regs}", flush=True)
        elif regs != prev:
            ch = ", ".join(f"r{i}: {a}->{b}" for i, (a, b) in enumerate(zip(prev, regs)) if a != b)
            print(f"{t-t0:7.2f}  {ch}", flush=True)
        prev = regs
    else:
        print(f"{t-t0:7.2f}  cits rāmis: {hexs(p)}", flush=True)

s = serial.Serial(port, 9600, timeout=0.002)
s.reset_input_buffer()
read_packets(s, secs, 0.01, on_packet=on_packet)
print("beigas", flush=True)
