# HuskyLens dashboard for the IRIV SmartHub CM5

Control a **DFRobot HuskyLens** (V1, SEN0305) AI camera that is plugged into any SmartHub USB port, from a web page on your phone or PC.

`huskylens.py` is a separate small web page on port **8090**. It is not part of the setup dashboard, and it uses only Python's standard library (nothing to install).

## What it does

| | Function |
|---|---|
| 📊 | **Status:** connected or offline, algorithm, objects detected, learned IDs, frame number, Standard or Pro model |
| 🎯 | **Live view:** boxes and arrows the HuskyLens detects, about 4 updates a second, with ID, position and size. Filter: learned objects only |
| 🧠 | **Algorithm:** face recognition, object tracking, object recognition, line tracking, color recognition, tag recognition, object classification. QR code and barcode need newer HuskyLens firmware |
| ➕ | **Learn** an ID (1-1023) with the current algorithm, **Forget all** |
| 🏷️ | **Name** a learned ID (shown on the HuskyLens screen) |
| 💬 | **Text on the HuskyLens screen** at any position, and clear it |
| 💾 | With a microSD card in the HuskyLens: **save photo**, **save screenshot**, **save / load the learned model** |
| 📜 | **Detection log:** a line each time a learned ID appears or leaves (gone for 1 s), with its name. Last 500, **Download CSV** |
| ⚡ | **Rules:** when an ID (or any learned ID) appears or leaves, **call a webhook** (HTTP POST, the event as JSON), **show text** on the HuskyLens screen, or **clear** it |
| 📡 | **MQTT (Beaver IoT):** every log line is published as JSON to `<topic>/event` (default `huskylens/event`). **Save and test** sends a test message |
| 🎥 | **USB webcam:** real video (640 × 480, 10 fps) from any UVC webcam plugged into the SmartHub. Needs `ffmpeg` |

The HuskyLens picture itself stays on the HuskyLens screen: its USB port only carries the results (boxes, arrows, IDs), not video. For video on the page, add a USB webcam.

The log, rules and MQTT work with the page closed: the SmartHub reads the HuskyLens all the time.

### MQTT message

```json
{"time": "2026-12-10 10:42:05", "event": "appear", "id": 1, "name": "Operator", "x": 160, "y": 120, "w": 80, "h": 90}
```

`event` is `appear` or `gone` (`gone` has no position). Arrows (line tracking) carry `x1 y1 x2 y2` instead of `x y w h`. `name` is the one set on this page (the HuskyLens can't report names). For the Beaver IoT on this SmartHub, the broker is `127.0.0.1`, port `1883`, with the user and password of the MQTT integration you set up in Beaver IoT.

## Install and run

On the SmartHub:

```bash
mkdir -p ~/huskylens
curl -fsSL https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/beta/huskylens/huskylens.py -o ~/huskylens/huskylens.py
python3 ~/huskylens/huskylens.py
```

Then open **http://\<SmartHub LAN IP\>:8090** on a phone or PC on the same network.

Start it at every boot:

```bash
(crontab -l 2>/dev/null; echo "@reboot python3 $HOME/huskylens/huskylens.py") | crontab -
```

For the USB webcam: `sudo apt install ffmpeg`.

Settings (environment variables): `HUSKYLENS_WEB_PORT` (default `8090`), `HUSKYLENS_DEV` (default: the HuskyLens USB serial port, found automatically), `HUSKYLENS_CONF` (default `huskylens.json` next to the script: MQTT, rules and ID names; readable by its owner only, it holds the MQTT password).

Self-test (no HuskyLens needed): `python3 huskylens.py test`

## How the USB link works

The HuskyLens USB port is a **CP2102N USB-to-serial** chip (`/dev/ttyUSB0`). Found on a real unit:

- It speaks the normal HuskyLens protocol at **3,000,000 baud**.
- The chip's **DTR and RTS lines must stay low.** Linux raises them when the port opens, which holds the HuskyLens in reset, so it never answers. The dashboard lowers them and waits 3 s for the HuskyLens to boot.
- The user running it needs the `dialout` group (`pi` has it).

## Safety

- Anyone who can open the page on your network can control the camera (learn, forget, switch algorithm), watch the webcam, and add webhook rules (which make the SmartHub call any http address). Use it on trusted networks.
- The MQTT password is never sent back to the page.
- It is blocked on the SmartHub hotspot (`192.168.4.1`), like every app other than the setup dashboard.
- Other websites can't send it commands (JSON only, no cross-site requests).

## Troubleshooting

| Problem | Fix |
|---|---|
| **Offline · No answer from the HuskyLens** | Check the USB cable; wait 5 s after plugging in (the HuskyLens boots). Is another program using `/dev/ttyUSB0`? |
| **Offline · HuskyLens not connected** | The SmartHub sees no USB serial device: try another USB port or cable (some cables are power-only). |
| **Permission denied** | Add the user to `dialout`: `sudo usermod -aG dialout $USER`, then log in again. |
| **"This HuskyLens firmware has no QR code / Barcode"** | Update the HuskyLens firmware with DFRobot's uploader. |
| **MQTT test failed: wrong MQTT user or password** | Use the user and password of the Beaver IoT MQTT integration. "Connection refused": Beaver IoT isn't running, or the broker/port is wrong. |
| **Webcam: "No USB webcam found"** | Only UVC webcams work (most do). Check `ls /dev/v4l/by-id/`. |
| **Webcam video stops at once** | The page shows ffmpeg's last error. Another program may be using the webcam. |
| **Page doesn't open** | Use the SmartHub's LAN IP, not `192.168.4.1`. Check it runs: `pgrep -af huskylens`. |

## Tested

10 Dec 2026 on a real HuskyLens V1 (standard model) on an IRIV-SH5-W216 SmartHub with Raspberry Pi OS trixie: every function above worked (algorithm switch, live boxes and arrows, learn, name, forget, screen text, photo, screenshot, save model). QR code and barcode: not in that unit's firmware.

Detection log, rules, MQTT and the USB webcam were added after that test. So far they're checked without hardware only: self-test, a fake MQTT broker and webhook, and a fake camera stream. They are not yet tested with a real webcam or the real Beaver IoT broker.
