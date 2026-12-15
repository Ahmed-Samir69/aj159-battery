# Mouse Battery

A small Windows tray app that shows the battery level of your wireless mouse.

## Supported mice

| Mouse | Connection | Status |
|---|---|---|
| Ajazz AJ159 | 2.4 GHz receiver and cable | Tested |
| Attack Shark R1 and others on receiver `1D57:FA60` | 2.4 GHz receiver | **Experimental, not tried on real hardware** |
| Bluetooth Low Energy mice that report a battery to Windows | Bluetooth | **Experimental, not tried on real hardware** |

No app can read every mouse, because each brand reports its battery in its own way. If yours is experimental or missing, please open an issue with the model and what you see.

![Battery window](docs/popup.png)

## Features

- Percentage right on the tray icon, coloured by level
- Window with a history chart for 24 hours, 7 days or all time
- Estimate of the time left, based on your own use
- Low battery warning at 10, 15, 20 or 30%, or off
- Charging shown in purple, on the icon and in the chart
- Can start with Windows

![Tray icons](docs/tray-icons.png)

| Low battery |
|---|
| ![Low battery window](docs/popup-low.png) |

The pictures use sample data.

## Download

Get **AJ159Battery.exe** from the [latest release](https://github.com/Ahmed-Samir69/aj159-battery/releases/latest) and double-click it. No Python needed. Its history and settings are kept in `%LOCALAPPDATA%\AJ159Battery`.

The exe is not code-signed, so Windows may warn you the first time. If you trust it, choose **More info**, then **Run anyway**.

## Run from source

You need Windows and Python 3.

```powershell
pip install -r requirements.txt
pythonw mouse_battery.pyw
```

Left-click the tray icon to open the window. Right-click it for the settings.

## Not working?

Right-click the tray icon and pick **Check my mouse**. It says what to try and makes a report you can paste into a [new issue](https://github.com/Ahmed-Samir69/aj159-battery/issues/new). The report lists your USB input devices and the messages the mouse maker's channels send. It does not record typing, clicks or movement.

## Good to know

- Tested with one AJ159 on its 2.4 GHz receiver (USB `249A:5C2F`) and on its cable (`248A:5C2E`). The other USB IDs in the code come from the AJAZZ Driver's device list and are untested.
- On the cable the mouse reports 100% even when it is not full, so no number is shown while charging. The line in the chart joins the readings before and after.
- With the mouse switched off, the receiver keeps answering with the last level.
- The time left is a rough figure. It appears after a few percent of use.

## How it reads the AJ159

I found no public documentation, so this was worked out from the replies the mouse sends the AJAZZ Driver.

The app writes a 33-byte report to interface `MI_02`, starting `00 10 00 01` (report ID, "device info", then two fixed bytes). In the reply, counting from the report ID:

| Byte | Meaning |
|---|---|
| 1 | `0x10`, echo of the command |
| 2 | status, `0` is success |
| 4 | payload length |
| 13 | `1` while charging |
| 14 | battery percentage |
| 32 | sum of the payload bytes |

It only reads. Nothing on the mouse is changed.

This is an unofficial project, not connected to Ajazz.

## Other mice

- **Attack Shark:** the app only listens to what the receiver sends. The format comes from [mouse-battery-tray](https://github.com/incconutwo/mouse-battery-tray), [attack-shark-r1](https://github.com/jlucaso1/attack-shark-r1) and [Attack-Shark-Battery-KDE](https://github.com/Kxinha/Attack-Shark-Battery-KDE). They disagree on the level scale and the charging flag, so check the number against your mouse. On the cable alone, no level is shown.
- **Bluetooth:** the app shows the value Windows already holds. Windows does not say whether the mouse is charging.

## License

[MIT](LICENSE)
