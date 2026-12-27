#!/bin/sh
# Keeps sensors.py running. A File custom sensor does not notice an old file, so the files
# must not outlive the script that updates them.
directory=/run/home-assistant
while true; do
	rm -rf "$directory"
	python3 /sensors.py "$directory"
	echo "WARNING: The Home Assistant sensors stopped. Restarting them." >&2
	sleep 1
done
