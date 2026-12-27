FROM coolercontrol/coolercontrold:alpine-5.2.1

COPY start.py /start.py

ENTRYPOINT ["/sbin/tini", "-s", "--", "python3", "/start.py"]
