import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from senswear.modules.led import LedColor, LedModule
from senswear.uuids import LED_COLOR_UUID


class FakeGattClient:
    def __init__(self):
        self.writes = []

    async def read_gatt_char(self, uuid):
        self.read_uuid = uuid
        return bytes([0x33, 0x22, 0x11, 0x00])

    async def write_gatt_char(self, uuid, data, *, response=True):
        self.writes.append((uuid, data, response))


class LedTests(unittest.IsolatedAsyncioTestCase):
    def test_channels_reject_non_integer_values(self) -> None:
        for index in range(3):
            for value in (True, False, 1.0, "1", None):
                channels = [0, 0, 0]
                channels[index] = value
                with self.subTest(channel=index, value=value):
                    with self.assertRaises(TypeError):
                        LedColor(*channels)

    def test_integer_color_rejects_non_integer_values(self) -> None:
        for value in (True, False, 1.0, "1", None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    LedColor.from_int(value)

    def test_color_rejects_out_of_range_integers(self) -> None:
        for index in range(3):
            for value in (-1, 256):
                channels = [0, 0, 0]
                channels[index] = value
                with self.subTest(channel=index, value=value):
                    with self.assertRaises(ValueError):
                        LedColor(*channels)
        for value in (-1, 0x1000000):
            with self.subTest(color=value):
                with self.assertRaises(ValueError):
                    LedColor.from_int(value)

    def test_color_boundary_values_round_trip(self) -> None:
        for value in (0, 0xFFFFFF, 0xFF0000, 0x00FF00, 0x0000FF):
            with self.subTest(value=value):
                color = LedColor.from_int(value)
                self.assertEqual(color.to_int(), value)
                self.assertEqual(LedColor.from_bytes(color.to_bytes()), color)

    async def test_invalid_color_inputs_do_not_write(self) -> None:
        client = FakeGattClient()
        module = LedModule(client)
        for value in (True, False, (True, 0, 0), (0, False, 0), (0, 0, True)):
            with self.subTest(color=value):
                with self.assertRaises(TypeError):
                    await module.set(value)
                self.assertEqual(client.writes, [])
        for index in range(3):
            for value, error in (
                (True, TypeError),
                (False, TypeError),
                (1.0, TypeError),
                ("1", TypeError),
                (None, TypeError),
                (-1, ValueError),
                (256, ValueError),
            ):
                channels = [0, 0, 0]
                channels[index] = value
                with self.subTest(channel=index, value=value):
                    with self.assertRaises(error):
                        await module.set_rgb(*channels)
                    self.assertEqual(client.writes, [])

    def test_wire_layout_is_little_endian_00rrggbb(self) -> None:
        color = LedColor(0x11, 0x22, 0x33)
        self.assertEqual(color.to_int(), 0x112233)
        self.assertEqual(color.to_bytes(), bytes([0x33, 0x22, 0x11, 0]))
        self.assertEqual(LedColor.from_bytes(color.to_bytes()), color)

    async def test_module_reads_and_writes_correct_layout(self) -> None:
        client = FakeGattClient()
        module = LedModule(client)
        self.assertEqual(await module.read(), LedColor(0x11, 0x22, 0x33))
        await module.set_rgb(1, 2, 3, response=False)
        self.assertEqual(client.writes, [(LED_COLOR_UUID, bytes([3, 2, 1, 0]), False)])


if __name__ == "__main__":
    unittest.main()
