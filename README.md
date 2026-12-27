# CoolerControl app for Home Assistant

This repository contains the [CoolerControl](https://docs.coolercontrol.org) app (formerly called an add-on) for Home Assistant.

## Install

You need Home Assistant Operating System on an `amd64` or `aarch64` machine.

[![Add this repository to your Home Assistant instance.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fcodifryed%2Fcoolercontrol-ha-addon)

1. Select the button above to add this repository to Home Assistant.
2. Go to **Settings** > **Apps** > **Install app**, and install **CoolerControl**.
3. Follow the [app documentation](./coolercontrol/DOCS.md) to set it up.

If the button does not work, open the menu on the **Install app** page, select **Repositories**, and add `https://github.com/codifryed/coolercontrol-ha-addon`.

## Apps

- [CoolerControl](./coolercontrol) monitors and controls the fans and pumps of the machine that runs Home Assistant.

## Get help

Report problems with the app in this repository's issues. For CoolerControl itself, use the [CoolerControl project](https://gitlab.com/coolercontrol/coolercontrol).

## Development

Run the unit tests:

```bash
python3 tests/test_start.py
python3 tests/test_sensors.py
```

Build the image, then check it against a fake Home Assistant:

```bash
docker build -t coolercontrol-ha coolercontrol
python3 tests/check_image.py coolercontrol-ha
```

Home Assistant offers an update only when `version` in `coolercontrol/config.yaml` changes. Raise it with every change to the app, and add the change to `coolercontrol/CHANGELOG.md`.
