FROM coolercontrol/coolercontrold:alpine-5.2.1

COPY start.py sensors.py sensors.sh /

ENTRYPOINT ["/sbin/tini", "-s", "--", "python3", "/start.py"]
