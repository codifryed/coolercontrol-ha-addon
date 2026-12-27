import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "coolercontrol"))

from start import daemon_settings

CERT = "/ssl/fullchain.pem"
KEY = "/ssl/privkey.pem"


def settings(options, files=(CERT, KEY)):
    return daemon_settings(options, lambda path: path in files)


class CertificateTest(unittest.TestCase):
    def assert_self_signed(self, env):
        self.assertNotIn("CC_CERT_PATH", env)
        self.assertNotIn("CC_KEY_PATH", env)

    def test_existing_pair_is_used(self):
        env, warnings = settings({"cert_path": CERT, "key_path": KEY})
        self.assertEqual(env["CC_CERT_PATH"], CERT)
        self.assertEqual(env["CC_KEY_PATH"], KEY)
        self.assertEqual(warnings, [])

    def test_blank_or_absent_is_self_signed_without_warning(self):
        for options in ({}, {"cert_path": "", "key_path": ""}):
            with self.subTest(options):
                env, warnings = settings(options)
                self.assert_self_signed(env)
                self.assertEqual(warnings, [])

    def test_half_a_pair_is_self_signed_with_warning(self):
        for options in (
            {"cert_path": CERT},
            {"key_path": KEY},
            {"cert_path": CERT, "key_path": ""},
            {"cert_path": "", "key_path": KEY},
        ):
            with self.subTest(options):
                env, warnings = settings(options)
                self.assert_self_signed(env)
                self.assertTrue(warnings)

    def test_missing_file_is_self_signed_with_warning(self):
        for files in ((), (CERT,), (KEY,)):
            with self.subTest(files):
                env, warnings = settings({"cert_path": CERT, "key_path": KEY}, files)
                self.assert_self_signed(env)
                self.assertTrue(warnings)


class DaemonOptionsTest(unittest.TestCase):
    def test_log_level(self):
        self.assertEqual(settings({"log_level": "debug"})[0]["CC_LOG"], "DEBUG")

    def test_absent_log_level_keeps_daemon_default(self):
        self.assertNotIn("CC_LOG", settings({})[0])

    def test_sensors_detect(self):
        for options, expected in (
            ({}, "ON"),
            ({"sensors_detect": True}, "ON"),
            ({"sensors_detect": False}, "OFF"),
        ):
            with self.subTest(options):
                self.assertEqual(settings(options)[0]["CC_SENSORS_DETECT"], expected)


if __name__ == "__main__":
    unittest.main()
