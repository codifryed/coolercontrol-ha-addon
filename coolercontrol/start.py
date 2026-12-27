import json
import os
import subprocess
import sys


def daemon_settings(options, is_file):
    """Return the environment to add and the warnings to log."""
    env = {"CC_SENSORS_DETECT": "ON" if options.get("sensors_detect", True) else "OFF"}
    if log_level := options.get("log_level"):
        env["CC_LOG"] = log_level.upper()

    paths = {name: options.get(name) for name in ("cert_path", "key_path")}
    if not any(paths.values()):
        return env, []

    problems = []
    for name, path in paths.items():
        if not path:
            problems.append(f"{name} is not set")
        elif not is_file(path):
            problems.append(f"{name} {path} does not exist")
    if problems:
        # Given a path that does not exist, the daemon would serve plain HTTP.
        return env, [f"{', '.join(problems)}. Using the self-signed certificate."]

    env["CC_CERT_PATH"] = paths["cert_path"]
    env["CC_KEY_PATH"] = paths["key_path"]
    return env, []


def main():
    with open("/data/options.json", encoding="utf-8") as file:
        env, warnings = daemon_settings(json.load(file), os.path.isfile)

    # Supervisor mounts /sys read-only, and fan speeds are set by writing to it.
    # Without "sysfs", BusyBox looks /sys up in /proc/mounts. That fails when an image with
    # many layers makes a line there longer than about 1 KB.
    if subprocess.run(["mount", "-o", "remount,rw", "sysfs", "/sys"]).returncode != 0:
        warnings.append("Could not make /sys writable. Fans cannot be controlled.")

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    subprocess.Popen(["sh", "/sensors.sh"])

    os.environ.update(env)
    os.execv("/entrypoint.sh", ["/entrypoint.sh"])


if __name__ == "__main__":
    main()
