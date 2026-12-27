"""Run a built image against a fake Home Assistant.

Usage: python3 tests/check_image.py IMAGE [PLATFORM]

A stub replaces /entrypoint.sh, so the CoolerControl daemon never starts.
"""

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

IMAGE = sys.argv[1]
PLATFORM = sys.argv[2] if len(sys.argv) > 2 else "linux/amd64"
NAME = f"cc-ha-check-{int(time.time())}"
TOKEN = "check-token"
POLL_SECONDS = 10

STUB = """#!/bin/sh
exec sleep infinity
"""

FAKE_HOME_ASSISTANT = """
import http.server, pathlib
class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        allowed = self.headers["Authorization"] == "Bearer %s"
        found = self.path == "/core/api/template"
        self.send_response(200 if allowed and found else 401)
        self.end_headers()
        self.wfile.write(pathlib.Path("/shared/reply").read_bytes())
http.server.ThreadingHTTPServer(("", 80), Handler).serve_forever()
""" % TOKEN


def docker(*args, check=True):
    result = subprocess.run(["docker", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"docker {args[0]}: {result.stderr}")
    return result.stdout + (result.stderr if args[0] == "logs" else "")


def sensor(id, state, unit="°C"):
    return {"id": id, "state": state, "unit": unit}


class ImageTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(docker, "network", "rm", NAME, check=False)
        docker("network", "create", "--internal", NAME)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.shared = Path(directory.name)
        self.shared.chmod(0o755)
        (self.shared / "stub").write_text(STUB)
        (self.shared / "stub").chmod(0o755)
        (self.shared / "options.json").write_text("{}")
        self.app = f"{NAME}-app"
        self.home_assistant = f"{NAME}-ha"
        self.addCleanup(docker, "rm", "-fv", self.app, self.home_assistant, check=False)

    def start_home_assistant(self, *sensors):
        self.reply(*sensors)
        docker("run", "-d", "--name", self.home_assistant, "--platform", PLATFORM,
               "--network", NAME, "--network-alias", "supervisor",
               "-v", f"{self.shared}:/shared:ro",
               "--entrypoint", "python3", IMAGE, "-c", FAKE_HOME_ASSISTANT)

    def reply(self, *sensors):
        (self.shared / "reply").write_text(json.dumps(sensors))

    def start_app(self):
        docker("run", "-d", "--name", self.app, "--platform", PLATFORM, "--network", NAME,
               "-e", f"SUPERVISOR_TOKEN={TOKEN}",
               "-v", f"{self.shared}/stub:/entrypoint.sh:ro",
               "-v", f"{self.shared}/options.json:/data/options.json:ro",
               IMAGE)

    def files(self):
        # /dev/null makes grep name the file even if there is only one.
        lines = docker("exec", self.app, "sh", "-c",
                       "cd /run/home-assistant && grep . * /dev/null", check=False)
        return sorted(lines.split())

    def wait_for(self, wanted, seconds=40):
        deadline = time.monotonic() + seconds
        while (files := self.files()) != wanted:
            if time.monotonic() > deadline:
                self.fail(f"files are {files}, not {wanted}\n{docker('logs', self.app)}")
            time.sleep(0.2)

    def test_sensors_outage_crash_and_restart(self):
        self.start_home_assistant(
            sensor("sensor.air", "68", "°F"),
            sensor("sensor.water", "300.15", "K"),
            sensor("sensor.off", "unavailable"),
            sensor("sensor.power", "300", "W"),
        )
        self.start_app()
        self.wait_for(["sensor.air:20000", "sensor.water:27000"])

        self.reply(sensor("sensor.air", "25"), sensor("sensor.water", "28"))
        self.wait_for(["sensor.air:25000", "sensor.water:28000"])

        # Outage: the last readings hold.
        docker("stop", "-t", "0", self.home_assistant)
        time.sleep(POLL_SECONDS + 5)
        self.assertEqual(self.files(), ["sensor.air:25000", "sensor.water:28000"])

        # Crash during the outage: the old readings go.
        docker("exec", self.app, "pkill", "-KILL", "-f", "/sensors.py")
        self.wait_for([], seconds=5)

        docker("start", self.home_assistant)
        self.wait_for(["sensor.air:25000", "sensor.water:28000"])

        # Restart of the app: only what Home Assistant labels then.
        self.reply(sensor("sensor.water", "29"), sensor("sensor.new", "30"))
        docker("restart", "-t", "1", self.app)
        self.wait_for(["sensor.new:30000", "sensor.water:29000"])
        print(docker("logs", self.app))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
