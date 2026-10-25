"""
EC — Atlas Scientific EZO-EC on its electrically isolated carrier board,
I2C0 on the J11 holes (GP4 SDA, GP5 SCL).

The isolated carrier keeps the EC excitation out of the pH input when both
probes sit in the same water. The probe's K value and its calibration are
stored on the EZO itself (firmware/docs/SENSOR_CALIBRATION.md → EC).
Each reading wakes the circuit, passes the water temperature for its
compensation, reads EC in µS/cm and puts it back to sleep so it doesn't
drain the power bank between readings.
"""

import time

_WAKE_MS = 300   # any command wakes the EZO from Sleep


def read(ezo, temp_c=None):
    """Return EC in µS/cm (float) or None on error. temp_c: water temperature, None = no update."""
    try:
        ezo.send("i")                         # wake-up; the reply is not needed
        time.sleep_ms(_WAKE_MS)
        if temp_c is not None:
            ezo.command("T,%.1f" % temp_c, 300)
        reply = ezo.command("R", 600)
        return round(float(reply.split(",")[0]), 1)   # first field = EC if more outputs are enabled
    except Exception:
        return None
    finally:
        try:
            ezo.send("Sleep")
        except Exception:
            pass
