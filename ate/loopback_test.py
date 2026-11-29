"""Week 1 Pi-side loopback test. Run on the Raspberry Pi, not the PC."""
from gpiozero import DigitalOutputDevice, DigitalInputDevice
from time import sleep

drv = DigitalOutputDevice(17)
rcv = DigitalInputDevice(27, pull_up=False)

errors = 0
for i in range(100):
    v = i & 1
    drv.value = v
    sleep(0.001)
    got = rcv.value
    if got != (1 - v):
        errors += 1
        print(f"vector {i}: drove {v}, expected {1-v}, got {got}")
print("PASS" if errors == 0 else f"FAIL ({errors} mismatches)")
