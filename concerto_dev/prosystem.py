"""An Atari 7800 on ProSystem's libretro core, without a window or sound."""

import ctypes as C
from pathlib import Path

import numpy as np

PIXEL_FORMAT, SYSTEM_DIRECTORY, SAVE_DIRECTORY = 10, 9, 31
SYSTEM_RAM = 2
FORMATS = {0: np.dtype("<u2"), 1: np.dtype("<u4"), 2: np.dtype("<u2")}

ENVIRONMENT = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
SAMPLE = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
BATCH = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL = C.CFUNCTYPE(None)
STATE = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)


class GameInfo(C.Structure):  # pylint: disable=too-few-public-methods
    """``struct retro_game_info``."""

    _fields_ = [
        ("path", C.c_char_p),
        ("data", C.c_void_p),
        ("size", C.c_size_t),
        ("meta", C.c_char_p),
    ]


class Console:
    """The console with ``cart``, the bytes of an A78 file. One at a time per process."""

    def __init__(self, core, cart):
        self.core = C.CDLL(str(Path(core).resolve()))
        self.pixels, self.format = None, 0
        self.pressed = set()  # RETRO_DEVICE_ID_JOYPAD numbers
        self._callbacks = (
            ("environment", ENVIRONMENT(self._environment)),
            ("video_refresh", VIDEO(self._video)),
            ("audio_sample", SAMPLE(lambda left, right: None)),
            ("audio_sample_batch", BATCH(lambda data, frames: frames)),
            ("input_poll", POLL(lambda: None)),
            (
                "input_state",
                STATE(lambda port, device, index, button: button in self.pressed),
            ),
        )
        for name, callback in self._callbacks:
            getattr(self.core, f"retro_set_{name}")(callback)
        self.core.retro_init()
        self._cart = C.create_string_buffer(cart, len(cart))
        info = GameInfo(b"cart.a78", C.addressof(self._cart), len(cart), None)
        self.core.retro_load_game.restype = C.c_bool
        if not self.core.retro_load_game(C.byref(info)):
            raise ValueError("the core refused the cartridge")
        self.core.retro_get_memory_data.restype = C.c_void_p
        self.core.retro_get_memory_size.restype = C.c_size_t
        size = self.core.retro_get_memory_size(SYSTEM_RAM)
        data = self.core.retro_get_memory_data(SYSTEM_RAM)
        self.memory = np.ctypeslib.as_array((C.c_uint8 * size).from_address(data))

    def _environment(self, command, data):
        if command == PIXEL_FORMAT:
            self.format = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        if command in (SYSTEM_DIRECTORY, SAVE_DIRECTORY):
            C.cast(data, C.POINTER(C.c_char_p))[0] = b"/nonexistent"
            return True
        return False

    def _video(self, data, width, height, pitch):
        if data:
            raw = C.string_at(data, pitch * height)
            rows = np.frombuffer(raw, FORMATS[self.format]).reshape(height, -1)
            self.pixels = rows[:, :width].copy()

    def run(self, frames):
        """Run ``frames`` frames."""
        for _ in range(frames):
            self.core.retro_run()

    def close(self):
        """Unload the cartridge and stop the core."""
        self.core.retro_unload_game()
        self.core.retro_deinit()
