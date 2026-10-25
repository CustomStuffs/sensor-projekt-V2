"""Atlas Scientific EZO circuit over I2C (EZO-EC default address 0x64 = 100).

Protocol: write an ASCII command, wait its processing time, then read back up
to 32 bytes: byte 0 = status (1 ok, 2 syntax error, 254 still processing,
255 no data), then the ASCII reply, NUL-terminated.
The circuit ships in UART mode; switch it to I2C first
(firmware/docs/SENSOR_CALIBRATION.md → EC).
"""

from micropython import const
import time

_ADDR    = const(0x64)
_OK      = const(1)
_PENDING = const(254)


class EZO:
    def __init__(self, i2c, addr=_ADDR):
        self._i2c = i2c
        self._addr = addr

    def send(self, cmd):
        """Write cmd without reading a reply (Sleep, wake-up)."""
        self._i2c.writeto(self._addr, cmd.encode())

    def command(self, cmd, delay_ms=300):
        """
        Send cmd, wait delay_ms, return the reply text ("" when there is none).
        Raises OSError on a bus error, ValueError on an error status.
        """
        self.send(cmd)
        time.sleep_ms(delay_ms)
        for _ in range(3):
            data = self._i2c.readfrom(self._addr, 32)
            if data[0] != _PENDING:
                break
            time.sleep_ms(100)
        if data[0] != _OK:
            raise ValueError("EZO %s -> status %d" % (cmd, data[0]))
        return bytes(data[1:]).split(b"\x00", 1)[0].decode().strip()
