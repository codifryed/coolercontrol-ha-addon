# CoolerControl

## Before you start

Home Assistant must run directly on the machine whose fans you want to control. If it runs in a virtual machine, [install CoolerControl on the host](https://docs.coolercontrol.org/installation/) instead.

Do not run a second CoolerControl on the same machine. Both would write to the same fans.

## Set up the app

1. On the app's **Info** tab, turn on **Watchdog**.
2. Start the app and select **Open web UI**.
3. Accept your browser's security warning. The app uses its own self-signed certificate.
4. When CoolerControl asks for a new password, set one.

**Watchdog** is off by default. Leave it on if CoolerControl controls your fans. If the app crashes while **Watchdog** is off, the fans stay at their last speed, even when the machine gets hotter.

When you stop the app, it hands the fans back to the machine's firmware. When you start it again, it applies your saved settings.

## If no fans appear

At startup, the app looks for the mainboard's fan chip and loads its driver. This works only on `amd64` machines, and only if Home Assistant OS includes a driver for the chip. The **Log** tab shows what the app found.

The log of CoolerControl 5.2.1 may also say that chips "could not be probed because the daemon runs in a container". Ignore that warning. The app does look for the chip.

Some machines have no fan that software can control. See [kernel modules](https://docs.coolercontrol.org/devices/kernel-modules) for more about drivers. When you report a problem, include the log and the name of your machine or mainboard.

## Use a Home Assistant temperature sensor

You can use any Home Assistant temperature sensor in CoolerControl, for example as the source of a fan curve.

1. In Home Assistant, open the sensor's settings and add the label `coolercontrol`.
2. Wait about 10 seconds, then open the app's **Log** tab. It shows a path for the sensor, for example `/run/home-assistant/sensor.living_room`.
3. In CoolerControl, select **Add Custom Sensor**.
4. Choose the metric **Temperature** and the type **File**.
5. Enter the path from the log as the **Sensor File**, and save.

The app reads the sensor every 10 seconds and converts Fahrenheit and Kelvin to Celsius.

- **Lost readings.** If Home Assistant reports no temperature for 10 minutes, CoolerControl uses 100 °C for the sensor. A fan curve that uses the sensor then speeds up the fans.
- **Temperatures below zero.** They show as 0 °C.

### Use the temperature from a weather service

A weather entity's state is a word such as "cloudy", so it needs a helper that returns its temperature.

1. Go to **Settings** > **Devices & services** > **Helpers** > **Create helper** > **Template** > **Sensor**.
2. For **State**, enter this line with your own weather entity:

   ```
   {{ state_attr('weather.forecast_home', 'temperature') }}
   ```

3. For **Unit of measurement**, choose the unit that your weather service uses.
4. For **Device class**, choose **Temperature**.
5. Save the helper, then add the label `coolercontrol` to the new sensor.

This is the outdoor temperature. To compare a water loop with the air around it, use a sensor in the same room.

## Show these sensors on your PC

CoolerControl on your PC can show the sensors of this app, including the custom sensors you made from Home Assistant. Your PC can use them in its own fan curves, but it cannot control this machine's fans.

1. In the app's web UI, open the **Access** menu and create a read-only access token.
2. On your PC, follow [connect to other CoolerControl daemons](https://docs.coolercontrol.org/plugins/plugins#connect-to-other-coolercontrol-daemons). Use the IP address of Home Assistant and port `11987`.
3. After you add a custom sensor in the app, restart CoolerControl on your PC. The new sensor appears only after a restart.

CoolerControl 5.2.1 and earlier cannot tell the custom sensors of two machines apart. If your PC runs one of these versions, connect it to only one machine that has custom sensors.

## Options

### Certificate file and private key file

Leave both blank to use the app's self-signed certificate.

To use the certificate from the Let's Encrypt app, enter `/ssl/fullchain.pem` and `/ssl/privkey.pem`. If one of the files is missing, the app logs a warning and uses the self-signed certificate.

Leave both blank if CoolerControl on another machine connects to this app. That machine remembers the certificate and refuses the connection after each renewal.

### Detect sensor drivers

Looks for the mainboard's fan chip at startup and loads its driver. On by default.

### Log level

Sets how much detail the **Log** tab shows. The default is `info`.

## Access that the app needs

Fan control needs more access to the machine than most apps have, so Home Assistant gives this app a low security rating.

- **`SYS_ADMIN` and no AppArmor profile.** The app makes `/sys` writable, because fan speeds are set there.
- **`SYS_RAWIO` and `/dev/port`.** The app uses them to look for the fan chip.
- **Kernel modules.** The app loads the fan chip's driver.
- **USB and video devices.** The app reaches USB coolers and graphics cards through them.
- **Home Assistant API.** The app reads the temperature sensors that have the label `coolercontrol`.
- **System D-Bus.** CoolerControl uses it to notice when the machine sleeps and wakes.
