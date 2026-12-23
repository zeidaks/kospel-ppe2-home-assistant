import os, serial, sys, time
from kospel_sniff import hexs

def crc(d):
    c = 0xFFFF
    for b in d:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return bytes(d) + c.to_bytes(2, 'little')

PORT = os.environ.get('KOSPEL_PORT', '/dev/cu.usbserial-0001')   # USB-UART adapter port
s = serial.Serial(PORT, 9600, timeout=0.3)

def tx(frame, label):
    s.reset_input_buffer()
    s.write(frame); s.flush()
    r = s.read(64)
    print(f"{label}: TX {hexs(frame)}\n   RX {hexs(r) if r else '(nav atbildes)'}", flush=True)
    return r

def read_regs():
    r = tx(crc([3, 3, 0, 0x0F, 0, 0x0D]), "lasa")
    if len(r) == 31 and crc(r[:-2]) == r:
        regs = [int.from_bytes(r[3+i:5+i], 'big') for i in range(0, 26, 2)]
        print("   regs:", regs, " setpoint =", regs[6], flush=True)

read_regs()
if len(sys.argv) > 1:
    v = int(sys.argv[1])
    tx(crc([3, 0x10, 0, 0x0B, 0, 1, v >> 8, v & 0xFF]), f"raksta {v}")
    time.sleep(0.3)
    read_regs()
