"""Write the labelled Home Assistant temperatures to files for File custom sensors."""

import json
import logging
import math
import os
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

POLL_SECONDS = 10
HOLD_SECONDS = 600

TEMPLATE_URL = "http://supervisor/core/api/template"
TEMPLATE = """
{%- set ns = namespace(rows=[]) -%}
{%- for id in label_entities('coolercontrol') -%}
{%- set ns.rows = ns.rows + [{
  'id': id,
  'state': states(id),
  'unit': state_attr(id, 'unit_of_measurement'),
}] -%}
{%- endfor -%}
{{ ns.rows | to_json }}
"""

TO_CELSIUS = {
    "°C": lambda value: value,
    "°F": lambda value: (value - 32) / 1.8,
    "K": lambda value: value - 273.15,
}

log = logging.getLogger("home-assistant")


@dataclass(frozen=True)
class Entity:
    id: str
    state: str
    unit: str | None

    def celsius(self):
        """Return the temperature, or None without a usable one."""
        if self.unit not in TO_CELSIUS:
            return None
        try:
            value = float(self.state)
        except ValueError:
            return None
        return TO_CELSIUS[self.unit](value) if math.isfinite(value) else None


def parse_reply(text):
    try:
        return [Entity(**row) for row in json.loads(text)]
    except TypeError as err:
        raise ValueError(f"unexpected reply from Home Assistant: {err}") from err


def fetch_entities(token):
    request = urllib.request.Request(
        TEMPLATE_URL,
        data=json.dumps({"template": TEMPLATE}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=POLL_SECONDS) as reply:
        return parse_reply(reply.read())


class SensorFiles:
    """One file for each sensor, named after its entity id.

    A file is removed when its reading gets too old. The daemon then reports its failsafe.
    """

    def __init__(self, directory):
        self._directory = directory
        self._read_at = {}

    def update(self, entities, now):
        """Write the new readings and return the ids that got a file."""
        added = []
        for entity in entities:
            celsius = entity.celsius()
            if celsius is None:
                continue
            # Millidegrees. The daemon rejects values below zero.
            value = max(0, round(celsius * 1000))
            # Renamed into place, so the daemon never reads a partly written file.
            partial = self._directory / ".partial"
            partial.write_text(f"{value}\n", encoding="utf-8")
            partial.replace(self._directory / entity.id)
            if entity.id not in self._read_at:
                added.append(entity.id)
            self._read_at[entity.id] = now
        return added

    def expire(self, now):
        """Remove the files with old readings and return their ids."""
        expired = [id for id, read_at in self._read_at.items() if now - read_at >= HOLD_SECONDS]
        for id in expired:
            (self._directory / id).unlink(missing_ok=True)
            del self._read_at[id]
        return expired


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(name)s: %(message)s")
    directory = Path(sys.argv[1])
    directory.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("SUPERVISOR_TOKEN", "")

    files = SensorFiles(directory)
    unusable = set()
    reachable = True
    while True:
        # Broad, because one bad reply must not end all readings.
        try:
            entities = fetch_entities(token)
            for id in files.update(entities, time.monotonic()):
                log.info("%s is available as %s", id, directory / id)
            for entity in entities:
                if entity.celsius() is None and entity.id not in unusable:
                    log.info(
                        "%s has no temperature: state %r, unit %r",
                        entity.id, entity.state, entity.unit,
                    )
            unusable = {entity.id for entity in entities if entity.celsius() is None}
            if not reachable:
                log.info("Home Assistant answers again")
            reachable = True
        except Exception as err:
            if reachable:
                log.warning("Could not read from Home Assistant: %s", err)
            reachable = False
        for id in files.expire(time.monotonic()):
            log.warning("%s had no reading for %d minutes", id, HOLD_SECONDS // 60)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
