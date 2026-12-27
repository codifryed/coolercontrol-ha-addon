import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "coolercontrol"))

from sensors import HOLD_SECONDS, SensorFiles, parse_reply

AIR = "sensor.air"
WATER = "sensor.water"


def row(id=AIR, state="21.5", unit="°C"):
    return {"id": id, "state": state, "unit": unit}


class ReplyTest(unittest.TestCase):
    def test_no_labelled_entities(self):
        self.assertEqual(parse_reply("[]"), [])

    def test_unexpected_replies_are_value_errors(self):
        for text in ("", "Internal error", "null", "3", "[1]", '["ab"]', "[{}]"):
            with self.subTest(text), self.assertRaises(ValueError):
                parse_reply(text)


class SensorFilesTest(unittest.TestCase):
    def setUp(self):
        self.start()

    def start(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.files = SensorFiles(self.directory)

    def reply(self, *rows, now=0):
        added = self.files.update(parse_reply(json.dumps(rows)), now)
        self.files.expire(now)
        return added

    def written(self):
        return {path.name: path.read_text().strip() for path in self.directory.iterdir()}

    def test_units_are_converted_to_millidegrees_celsius(self):
        for state, unit, millidegrees in (
            ("21.5", "°C", "21500"),
            ("21.5678", "°C", "21568"),
            ("212", "°F", "100000"),
            ("32", "°F", "0"),
            ("300.15", "K", "27000"),
        ):
            with self.subTest(f"{state} {unit}"):
                self.reply(row(state=state, unit=unit))
                self.assertEqual(self.written(), {AIR: millidegrees})

    def test_below_zero_is_written_as_zero(self):
        for state in ("-4", "-0.0001"):
            with self.subTest(state):
                self.reply(row(state=state))
                self.assertEqual(self.written(), {AIR: "0"})

    def test_entities_without_a_temperature_get_no_file(self):
        for reply in (
            row(state="unavailable"),
            row(state="unavailable", unit=None),
            row(state="unknown"),
            row(state=""),
            row(state="nan"),
            row(state="inf"),
            row(state="300", unit="W"),
            row(state="on", unit=None),
        ):
            with self.subTest(reply):
                self.assertEqual(self.reply(reply), [])
                self.assertEqual(self.written(), {})

    def test_a_sensor_is_added_once(self):
        self.assertEqual(self.reply(row()), [AIR])
        self.assertEqual(self.reply(row(state="22"), row(id=WATER), now=10), [WATER])

    def test_reading_is_held_and_then_removed(self):
        for case, reply in (
            ("unavailable", [row(state="unavailable")]),
            ("not a number", [row(state="nan")]),
            ("unit lost", [row(state="unavailable", unit=None)]),
            ("label removed", []),
        ):
            with self.subTest(case):
                self.start()
                self.reply(row())
                self.reply(*reply, now=HOLD_SECONDS - 1)
                self.assertEqual(self.written(), {AIR: "21500"})
                self.reply(*reply, now=HOLD_SECONDS)
                self.assertEqual(self.written(), {})

    def test_outage_expires_without_further_replies(self):
        self.reply(row())
        self.assertEqual(self.files.expire(HOLD_SECONDS - 1), [])
        self.assertEqual(self.files.expire(HOLD_SECONDS), [AIR])
        self.assertEqual(self.written(), {})

    def test_expired_sensor_recovers(self):
        self.reply(row())
        self.files.expire(HOLD_SECONDS)
        self.assertEqual(self.reply(row(state="30"), now=HOLD_SECONDS + 5), [AIR])
        self.assertEqual(self.written(), {AIR: "30000"})

    def test_sensors_expire_separately(self):
        self.reply(row(), row(id=WATER, state="35"))
        self.reply(row(state="unavailable"), row(id=WATER, state="36"), now=300)
        self.reply(now=HOLD_SECONDS)
        self.assertEqual(self.written(), {WATER: "36000"})


if __name__ == "__main__":
    unittest.main()
