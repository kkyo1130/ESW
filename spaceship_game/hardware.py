import sys
from pathlib import Path

from PIL import Image

BUTTONS = ("UP", "DOWN", "LEFT", "RIGHT", "CENTER", "A", "B")
ATTRIBUTES = ("button_U", "button_D", "button_L", "button_R", "button_C", "button_A", "button_B")


def _joystick_class():
    folder = Path(__file__).resolve().parents[1] / "TA-ESW/1.Basic/py_code"
    folder = str(folder)
    sys.path.insert(0, folder)
    try:
        from Joystick import Joystick
    finally:
        sys.path.remove(folder)
    return Joystick


class Hardware:

    width = height = 240

    def __init__(self, rotation=180, y_offset=80, cs_enabled=True,
                 swap_vertical=False, swap_horizontal=False):
        self._owner = None
        self._closed = False
        self._blank_frame = None
        try:
            Joystick = _joystick_class()
            self._owner = Joystick.__new__(Joystick)
            Joystick.__init__(self._owner)

            if (rotation, y_offset, cs_enabled) != (180, 80, True):
                self._configure_display(rotation, y_offset, cs_enabled)
            self.joystick = self._owner
            if swap_vertical:
                self.joystick.button_U, self.joystick.button_D = (
                    self.joystick.button_D, self.joystick.button_U)
            if swap_horizontal:
                self.joystick.button_L, self.joystick.button_R = (
                    self.joystick.button_R, self.joystick.button_L)
            if (self.joystick.disp.width, self.joystick.disp.height) != (240, 240):
                raise ValueError("Expected a 240x240 LCD")
            blank = Image.new("RGB", (self.width, self.height))
            self._owner.disp.image(blank)
            self._blank_frame = blank
        except BaseException:
            self.close()
            raise

    def _configure_display(self, rotation, y_offset, cs_enabled):
        from adafruit_rgb_display import st7789

        owner = self._owner
        if not cs_enabled:
            owner.cs_pin.deinit()
            owner.cs_pin = None

        owner.disp = st7789.ST7789(
            owner.spi,
            width=240,
            height=240,
            rotation=rotation,
            y_offset=y_offset,
            cs=owner.cs_pin,
            dc=owner.dc_pin,
            rst=owner.reset_pin,
            baudrate=owner.BAUDRATE,
        )

    def show(self, image):
        if self._closed:
            raise RuntimeError("Hardware is closed")
        if image.mode != "RGB" or image.size != (240, 240):
            raise ValueError("Image must be RGB and 240x240")
        self._owner.disp.image(image)

    def close(self):
        if self._closed:
            return
        self._closed = True
        owner = self._owner
        errors = []
        backlight = getattr(owner, "backlight", None)
        if backlight is not None:
            try:
                backlight.value = False
            except Exception as exc:
                errors.append(exc)
        if self._blank_frame is not None:
            try:
                owner.disp.image(self._blank_frame)
            except Exception as exc:
                errors.append(exc)
        for attr in list(ATTRIBUTES) + ["backlight", "cs_pin", "dc_pin", "reset_pin", "spi"]:
            resource = getattr(owner, attr, None)
            if resource is not None:
                try:
                    resource.deinit()
                except Exception as exc:
                    errors.append(exc)
        if errors:
            import warnings
            warnings.warn("Hardware cleanup errors: " + "; ".join(map(str, errors)))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
