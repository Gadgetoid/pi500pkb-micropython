import time
import machine
from micropython import const

PWM_CHANNELS = const(143)

REG_PWM = const(0x01)
REG_SCALING = const(0x90)
REG_CONFIG = const(0xA0)
REG_GLOBAL_CURRENT = const(0xA1)
REG_PULL_DOWN_UP = const(0xB0)
REG_SPREAD_SPECTRUM = const(0xB1)
REG_PWM_FREQUENCY = const(0xB2)
REG_RESET = const(0xCF)


class FL3729:
    def __init__(self, i2c, address):
        self._i2c = i2c
        self._address = address
        self._shutdown = machine.Pin.board.RGB_SD
        self._shutdown.init(machine.Pin.OUT)
        self._shutdown.value(0)

        self.write8(REG_RESET, 0xAE) # reset

        self.write8(REG_PULL_DOWN_UP, 0b00011011) # 2K Ohm, SW Off
        self.write8(REG_SPREAD_SPECTRUM, 0b00000000)
        self.write8(REG_GLOBAL_CURRENT, 0x40)
        self.write8(REG_CONFIG, 0b00000001)

        # Values eyeballed to correct white balance
        self.scaling(180, 180, 255)
        machine.Pin.board.RGB_SD.value(1)

    def _hsv_to_rgb(self, h, s, v):
        if s == 0.0:
            return v, v, v
        i = int(h * 6.0)
        f = (h * 6.0) - i
        p = v * (1.0 - s)
        q = v * (1.0 - s * f)
        t = v * (1.0 - s * (1.0 - f))
        i = i % 6
        if i == 0:
            r = v, t, p
        if i == 1:
            r = q, v, p
        if i == 2:
            r = p, v, t
        if i == 3:
            r = p, q, v
        if i == 4:
            r = t, p, v
        if i == 5:
            r = v, p, q
        return [int(c * 255) for c in r]

    def read8(self, register):
        return self._i2c.readfrom_mem(self._address, register, 1)[0]

    def write8(self, register, value):
        self._i2c.writeto_mem(self._address, register, bytearray([value]))

    def scaling(self, r, g, b):
        values = bytearray(16)
        for i in range(0, len(values) - 1, 3):
            values[i] = b
            values[i + 1] = g
            values[i + 2] = r
        for i in range(len(values)):
            self._i2c.writeto_mem(self._address, REG_SCALING + i, values[i:i + 1])

    def fill(self, r, g=None, b=None):
        if g is None and b is None:
            r, g, b = self._hsv_to_rgb(r, 1.0, 1.0)

        values = bytearray(
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5 + [0] +
            [b, g, r] * 5)
        chunk_size = 9
        for i in range(0, len(values), chunk_size):
            self._i2c.writeto_mem(self._address, REG_PWM + i, values[i:i + chunk_size])

    def set(self, i, r, g, b):
        offset = i // 5
        self._i2c.writeto_mem(self._address, REG_PWM + (i * 3) + offset, bytearray([b, g, r]))

    def single(self, i, value):
        if i >= 45:
            raise ValueError("LED out of range!")
        self._i2c.writeto_mem(self._address, REG_PWM + i, bytearray([value]))


if __name__ == "__main__":
    mr = FL3729(machine.I2C(freq=1_000_000), 0x35)
    ml = FL3729(machine.I2C(freq=1_000_000), 0x34)
    mr.fill(0, 0, 0)
    ml.fill(0, 0, 0)


def test_cycles(ledmap):
    for i in ledmap:
        if i < 45:
            ml.set(i, 255, 0, 0)
        else:
            mr.set(i - 45, 255, 0, 0)
        time.sleep(1)

    time.sleep(1.0)

    for i in range(360):
        mr.fill(i / 360)
        ml.fill(i / 360)
        time.sleep(0.01)

    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (128, 128, 128)]
    while True:
        for (r, g, b) in colors:
            mr.fill(r, g, b)
            ml.fill(r, g, b)

            time.sleep(0.6)

