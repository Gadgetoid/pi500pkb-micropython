import machine
import usb.device
from nkro_keyboard import KeyboardInterface, KeyCode as KC
from matrix import Matrix, ledmap

pins = machine.Pin.board.__dict__

generator = type((lambda: (yield))())

rows = [v for k, v in pins.items() if k.startswith("ROW")]
cols = [v for k, v in pins.items() if k.startswith("COL")]

for col in cols:
    col.init(machine.Pin.IN, machine.Pin.PULL_DOWN)

for row in rows:
    row.init(machine.Pin.OUT)
    row.value(0)

matrix = Matrix()

rowmap = [
    48, 49, 50, 51, 52, 53, 63, 54, 55, 56, 62, 61, 60, 59, 58,
    32, 33, 34, 35, 36, 37, 47, 38, 39, 40, 46, 45, 44, 42,     41,
    16,  18, 19, 20, 21, 31, 22, 23, 24, 30, 29, 28, 27, 26,     25,
    0,    2,  3,  4,  5,  15, 6,  7,  8,  14, 13, 12, 11, 9,
    64, 65, 66, 67, 68, 69, 79, 70, 71, 72, 78, 77, 75, 74, 73,
    80, 81, 82, 95, 94, 93, 92, 91, 90, 89,
]

debug_map = [
    "Esc", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12", "PrtScn", "Delete",
    "Backtick", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace", "PgUp",
    "Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "Return", "PgDn",
    "Caps Lock", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "#", "Home",
    "Shift", "\\", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift", "Up", "End",
    "Ctrl", "Cmd", "Alt", "Space", "Alt Gr", "Fn", "Ctrl", "Left", "Down", "Right"
]

keymap = [[
    KC.ESCAPE, KC.F1, KC.F2, KC.F3, KC.F4, KC.F5, KC.F6, KC.F7, KC.F8, KC.F9, KC.F10, KC.F11, KC.F12, KC.PRINTSCREEN, KC.INSERT,
    KC.GRAVE, KC.N1, KC.N2, KC.N3, KC.N4, KC.N5, KC.N6, KC.N7, KC.N8, KC.N9, KC.N0, KC.MINUS, KC.EQUAL, KC.BACKSPACE, KC.PAGEUP,
    KC.TAB, KC.Q, KC.W, KC.E, KC.R, KC.T, KC.Y, KC.U, KC.I, KC.O, KC.P, KC.OPEN_BRACKET, KC.CLOSE_BRACKET, KC.ENTER, KC.PAGEDOWN,
    KC.CAPS_LOCK, KC.A, KC.S, KC.D, KC.F, KC.G, KC.H, KC.J, KC.K, KC.L, KC.SEMICOLON, KC.QUOTE, KC.HASH, KC.HOME,
    KC.LEFT_SHIFT, KC.BACKSLASH, KC.Z, KC.X, KC.C, KC.V, KC.B, KC.N, KC.M, KC.COMMA, KC.DOT, KC.SLASH, KC.RIGHT_SHIFT, KC.UP, KC.END,
    KC.LEFT_CTRL, KC.LEFT_UI, KC.LEFT_ALT, KC.SPACE, KC.RIGHT_ALT, 0, KC.RIGHT_CTRL, KC.LEFT, KC.DOWN, KC.RIGHT
]]

# Build ourselves a lookup table of keycode labels
CODE_TO_KEY = {v: k for k, v in KC.__dict__.items()}

def scan_keys():
    matrix = 0

    for row_i, row in enumerate(rows):
        row.value(1)
        shift = 16 * row_i
        for i, col in enumerate(cols):
            matrix |= col.value() << (i + shift)
        row.value(0)

    return matrix


def main():
    active_macros = []
    last_matrix = 0
    led_duty = 0

    # Disable USB if Q (second-most key from the top left) is pressed
    usb_enabled = False # scan_keys() & (1 << 18)

    if usb_enabled:
        k = KeyboardInterface()
        usb.device.get().init(k, builtin_driver=True)

    try:
        while True:
            result = scan_keys()

            # Slowly make the LED brighter if any key is pressed/held
            # and fade it out if none are pressed/held
            led_duty += 5 if result > 0 else -2
            led_duty = min(255, max(0, led_duty))

            keys = []
            matrix_changed = result ^ last_matrix

            if matrix_changed:
                last_matrix = result
                print(f"{result:098b}")

                for i, n in enumerate(rowmap):
                    mask = 0b1 << n

                    key_changed = matrix_changed & mask
                    if not key_changed:
                        continue
                    key_pressed = result & mask

                    # This is a very crude layer setup
                    #layer = 1 if matrix & LAYER_SELECT else 0
                    layer = 0
                    code = keymap[layer][i]
                    led = ledmap[i]

                    matrix.set_rgb(led, 255, 0, 0)

                    if key_pressed:
                        if callable(code):  # Fn wrapped generator, multi-shot
                            active_macros.append(code())
                        elif isinstance(code, generator):  # Single shot generator
                            active_macros.append(code)
                        else:  # normal keypress
                            keys.append(code)

                    # Handy debug stuff, hold Q on startup to disable USB
                    # and see this in Thonny!
                    if not usb_enabled and key_changed:
                        col = n % 12
                        row = n // 12
                        if callable(code):
                            key = f"macro: {code}"
                        else:
                            key = CODE_TO_KEY.get(code, "N/A")
                        state = "pressed" if key_pressed else "released"
                        print(f"{key} {col, row} {state}!")

            if active_macros:
                macro = active_macros[0]

                try:
                    n = next(macro)
                except StopIteration:
                    active_macros.pop(0)
                    keys.append(0)
                    n = None

                if n is not None:
                    # So long as we keep getting generators, insert them into our macro stack
                    while True:
                        try:
                            # If the macro uses "yield wait()" instead of "yield from wait()"
                            # then insert the new generator onto the top of the queue
                            # so it Just Works.
                            _n = next(n)
                            active_macros.insert(0, n)
                            n = _n
                        except TypeError:
                            break
                        except StopIteration:
                            n = -1
                            break

                    if isinstance(n, (list, tuple)):
                        keys.extend(n)
                    elif isinstance(n, generator):
                        active_macros.insert(0, n)
                    elif callable(n):
                        active_macros.insert(0, n())
                    elif n > -1:
                        keys.append(n)

            if keys or matrix_changed:
                if usb_enabled:
                    k.send_keys(keys)
                else:
                    print(keys)

    except KeyboardInterrupt:
        pass


main()
