import machine
import time

# On power-on or hard reset, wait 5 s before main.py starts so that
# mpremote (flash.sh) can connect. Skipped on soft reset (Ctrl-D) to
# keep the dev loop fast.
# The green LED blinks quickly during the window; holding BOOTSEL for 2 s in it
# asks main.py for the WiFi setup page (setup/portal.py).
if machine.reset_cause() != machine.SOFT_RESET:
    print("Sensor hub — 5 s flash window (Ctrl-C to stay in REPL, hold BOOTSEL 2 s for setup)")
    import rp2
    led = machine.Pin("LED", machine.Pin.OUT)
    held_ms = 0
    for i in range(50):
        led.value(i % 4 == 0)
        time.sleep_ms(100)
        held_ms = held_ms + 100 if rp2.bootsel_button() else 0
        if held_ms >= 2000:
            open("setup.flag", "w").close()
            led.value(1)
            time.sleep_ms(1000)
            break
    led.value(0)
