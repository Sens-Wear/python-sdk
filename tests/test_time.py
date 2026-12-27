import pathlib
import struct
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from senswear.modules.time import (
    CurrentTime,
    LocalTimeInformation,
    ReferenceTimeInformation,
    TimeModule,
)
from senswear.uuids import CURRENT_TIME_UUID


class FakeGattClient:
    def __init__(self):
        self.writes = []

    async def read_gatt_char(self, uuid):
        return struct.pack("<HBBBBBBBB", 2026, 7, 24, 10, 11, 12, 5, 0, 0)

    async def write_gatt_char(self, uuid, data, *, response=True):
        self.writes.append((uuid, data, response))


class TimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_adjust_reason_rejects_wrong_types_before_writing(self) -> None:
        client = FakeGattClient()
        module = TimeModule(client)
        value = datetime(2026, 7, 24, tzinfo=timezone.utc)
        for reason in (True, False, 1.0, "1", None):
            with self.subTest(reason=reason):
                with self.assertRaises(TypeError):
                    await module.set(value, adjust_reason=reason)
                self.assertEqual(client.writes, [])

    async def test_adjust_reason_rejects_out_of_range_values_before_writing(self) -> None:
        client = FakeGattClient()
        module = TimeModule(client)
        value = datetime(2026, 7, 24, tzinfo=timezone.utc)
        for reason in (-1, 256):
            with self.subTest(reason=reason):
                with self.assertRaises(ValueError):
                    await module.set(value, adjust_reason=reason)
                self.assertEqual(client.writes, [])

    async def test_adjust_reason_accepts_integer_boundaries(self) -> None:
        client = FakeGattClient()
        module = TimeModule(client)
        value = datetime(2026, 7, 24, tzinfo=timezone.utc)
        for reason in (0, 255):
            await module.set(value, adjust_reason=reason)
        self.assertEqual(
            client.writes,
            [
                (
                    CURRENT_TIME_UUID,
                    struct.pack("<HBBBBBBBB", 2026, 7, 24, 0, 0, 0, 5, 0, reason),
                    True,
                )
                for reason in (0, 255)
            ],
        )

    def test_decodes_all_standard_time_payloads(self) -> None:
        payload = struct.pack("<HBBBBBBBB", 2026, 7, 24, 10, 11, 12, 5, 128, 1)
        current = CurrentTime.from_bytes(payload)
        self.assertEqual(
            current.value, datetime(2026, 7, 24, 10, 11, 12, tzinfo=timezone.utc)
        )
        self.assertEqual(current.fractions256, 128)
        self.assertEqual(
            LocalTimeInformation.from_bytes(struct.pack("<bB", -8, 0)),
            LocalTimeInformation(-8, 0),
        )
        self.assertEqual(
            ReferenceTimeInformation.from_bytes(bytes([0, 255, 255, 255])),
            ReferenceTimeInformation(0, 255, 255, 255),
        )

    async def test_set_converts_to_utc_wire_value(self) -> None:
        client = FakeGattClient()
        module = TimeModule(client)
        local = datetime(2026, 7, 24, 13, 0, tzinfo=timezone(timedelta(hours=3)))
        await module.set(local, adjust_reason=1)
        self.assertEqual(
            client.writes,
            [
                (
                    CURRENT_TIME_UUID,
                    struct.pack("<HBBBBBBBB", 2026, 7, 24, 10, 0, 0, 5, 0, 1),
                    True,
                )
            ],
        )


if __name__ == "__main__":
    unittest.main()
