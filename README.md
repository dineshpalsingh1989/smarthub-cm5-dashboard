<p align="center">
  <img src="docs/banner.svg" alt="SmartHub Network Dashboard" width="800">
</p>

<p align="center">
  <a href="https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/latest"><img src="https://img.shields.io/github/v/release/dineshpalsingh1989/smarthub-cm5-dashboard?label=download&color=1E9AD6" alt="Latest release"></a>
  <a href="https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/actions/workflows/test.yml"><img src="https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/device-IRIV%20SmartHub%20CM5-2b2f36" alt="IRIV SmartHub CM5">
  <img src="https://img.shields.io/badge/OS-Raspberry%20Pi%20OS%20Bookworm-c51a4a" alt="Raspberry Pi OS Bookworm">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2e9e5b" alt="MIT License"></a>
</p>

## 🆕 What's new in V2.0

> 👀 **[Try the V2.0 dashboard online](https://dineshpalsingh1989.github.io/smarthub-cm5-dashboard/)**: a demo with sample data, nothing is saved.
>
> 📘 **User manual and test report:** [PDF](docs/SmartHub-V2.0-User-Manual.pdf) · [Word](docs/SmartHub-V2.0-User-Manual.docx)

**V2.0 at a glance**

| | Feature | Where |
|---|---|---|
| 🧭 | New dashboard: overview tiles, Network / Devices / System tabs, dark mode | Whole page |
| 🔌 | USB ports and what's plugged in | Devices tab |
| 🩺 | Hardware check from the SmartHub datasheet | System tab |
| 🧾 | OS version, kernel, uptime, installed software | System tab |
| 🚪 | Port closed and freed while the hotspot is off | Automatic |
| ⏲️ | Hotspot turns itself off when nobody is connected (15 min) | Safety options |
| 🛟 | Network reset: hold USER 15 s | USER button |
| 🌐 | Internet sharing for hotspot devices, off by default | Safety options |
| 🔒 | No terminal (SSH) for hotspot devices, other websites blocked | Automatic |
| 🧱 | Beaver IoT / MQTT never on the hotspot IP: only on your Ethernet/WiFi IP | Automatic |
| 🔀 | Beaver IoT on port **80**; dashboard on 8080, still opened as plain `http://192.168.4.1` on the hotspot | Automatic |
| 🔴 | Stopped Docker containers, and a stopped Beaver IoT, show a red dot | Devices tab |
| 👆 | Tap a tile to jump to its card; Hardware tile names the problem | Whole page |
| 👁 | Show/Hide button on password boxes | Network tab |
| 🦫 | Beaver IoT card shows running (green) or stopped (red), its web address and MQTT broker on your LAN IP | Devices tab |
| 📦 | Installer shows the CYTRON SMARTHUB V2.0 banner, checks Docker and Beaver IoT first, and asks "Install Beaver IoT now? [y/n]" if it's missing, waiting for y or n | Install |
| 🔑 | Dashboard password (optional): people on the hotspot must log in | Network tab |
| 🏷️ | Serial number of each SmartHub (unique, from the CM5 chip) | System tab |
| 🆘 | Report a problem: ready-made report with serial, versions and log, to copy and send to Cytron support | System tab |
| 📜 | Log, Restart and Shut down buttons | System tab |
| 🕒 | Date, time zone and RTC clock; set them from your phone | System tab |
| ✅ | Automatic tests on every GitHub update | GitHub Actions |

### 1 · A new dashboard: overview tiles and three tabs

<p align="center"><img src="docs/v2-tabs.svg" alt="New dashboard with overview tiles and Network, Devices and System tabs" width="760"></p>

- **Overview tiles** at the top show Ethernet IP, WiFi, USB devices, Docker, CPU temperature and hardware issues. A green, amber or red dot on each makes problems easy to spot.
- **Three tabs** mean less scrolling on a phone:
  - **Network:** connections, Ethernet, WiFi and hotspot
  - **Devices:** USB ports and Docker
  - **System:** hardware check, OS and software
- A **DHCP / Static switch** replaces the dropdown. Messages pop up at the bottom, and dark mode follows your phone's setting.

### 2 · USB ports, hardware check, OS and software

<p align="center"><img src="docs/v2-usb-hw.svg" alt="USB ports list and hardware checklist" width="760"></p>

| Section | What it shows |
|---|---|
| **USB ports** | Each port and what's plugged in (name, maker, speed), for example `USB 3.0 port 1: SanDisk · 5000 Mb/s`. Empty ports say **empty**. The black USB 2.0 ports and the mini PCIe slot are listed by their position on the onboard USB hub. |
| **Hardware check** (from the SmartHub datasheet) | CM5 model, RAM, eMMC and M.2 NVMe SSD (optional) with size, used and free space (an SSD that is not mounted shows *not mounted*), WiFi, Bluetooth, Ethernet link speed, USB 2.0 hub, HDMI0/1 monitor, RTC + CR2032 battery, CPU temperature, power under-voltage, and the button/LED/buzzer pins. Press **Check again** to refresh. |
| **System** | OS version, kernel, OS image date, hostname, uptime, number of packages installed |
| **Software** | Versions of Python, Docker, Docker Compose, NetworkManager, Node.js, Node-RED, Mosquitto, Nginx, Git and Beaver IoT (running or stopped, and its image date), or *not installed* |

### 3 · The port is freed when the hotspot is off

<p align="center"><img src="docs/v2-port.svg" alt="Hotspot on: port open for dashboard. Hotspot off: port closed and free" width="760"></p>

- The dashboard's web server **only runs while the hotspot is on**, and only on the hotspot address (`192.168.4.1`).
- When you turn the hotspot off, the server **stops and the port closes**, so other software can use it.
- The USER button keeps listening in the background with ~0% CPU, ready to turn the hotspot on again.

### 4 · Safety options: auto-off and network reset

<p align="center"><img src="docs/v2-safety.svg" alt="Auto-off after 15 minutes with nobody connected; hold USER 15 seconds to reset the network" width="760"></p>

Find them in the **Network** tab, card **Safety options**. They are saved on the SmartHub and kept when you update.

| Option | Default | What it does |
|---|---|---|
| **Turn the hotspot off automatically** | After 15 min with no one connected | When no phone or laptop has been on the hotspot for that long, the SmartHub turns it off by itself (2 short beeps, LED0 off) and the dashboard port is freed. Choose 5, 10, 15, 30 or 60 min, or *Never*. |
| **Network reset button** | On | Keep holding **USER for 15 seconds** (past the 5 s beep) to rescue a SmartHub you can't reach: Ethernet and WiFi go back to **DHCP**, and the hotspot goes back to **`smarthub` / `smarthub1`** and turns on. The dashboard password is removed. You hear **3 beeps**. Saved WiFi networks are kept. Untick it if nobody should be able to reset the network from the button. Then a forgotten dashboard password can only be cleared over SSH: `sudo systemctl stop smarthub-ap`, set `"pw_hash": ""` in `settings.json` next to `smarthub_ap.py`, `sudo systemctl start smarthub-ap`. |
| **Share internet with hotspot devices** | Off | Off: phones on the hotspot can open the dashboard but get no internet through the SmartHub. Turn it on only if hotspot devices need internet. Changing it restarts the hotspot, so rejoin it. |
| **Report a problem (Cytron support)** | On | Shows the **Report a problem** card in the System tab, which makes a report to copy and send to Cytron support. Off: the card is hidden and no report can be made. |

How the button works now:

| Hold USER | You hear | What happens |
|---|---|---|
| 5 s, then let go | 1 long beep / 2 short beeps | Hotspot on / off (same as before) |
| 15 s | the 5 s beep, then **3 beeps** | Network reset (if switched on) |

### 5 · Locked down for safety

<p align="center"><img src="docs/v2-lock.svg" alt="Hotspot devices get the dashboard only: SSH blocked, other websites blocked, internet sharing off" width="760"></p>

- **No terminal for hotspot devices.** The installer blocks SSH logins from the hotspot (`192.168.4.x`). Hotspot devices can only use the dashboard. SSH from your normal network keeps working.
- **Hotspot devices only see the dashboard.** While the hotspot is on, `192.168.4.1` answers only on the dashboard port. Beaver IoT, its MQTT broker (1883) and any other app or Docker container on the SmartHub are blocked for hotspot devices, so nothing connects to them through `192.168.4.1`. They keep working on the Ethernet/WiFi address you set (DHCP or fixed IP).
- **Other websites can't use the dashboard.** A web page open on the phone, even one loaded over mobile data, can't send settings to the SmartHub. The dashboard only accepts its own page (checks the address, `Origin` and JSON-only requests).
- **No stuck connections.** Requests are limited to 4 KB, and a device that goes silent for 10 seconds is disconnected.
- **Safer network changes.** A new Ethernet/WiFi profile is saved before the old one is removed, so if NetworkManager rejects it, your old settings stay.
- The dashboard has no terminal or command box. Docker buttons only start, stop or restart existing containers. The only thing it can install is Beaver IoT (the official `milesight/beaver-iot` image).

### 6 · Still very light

- The whole page is **about 14 KB**: no frameworks, no web fonts, nothing loaded from the internet.
- The page **stops refreshing while the browser tab is in the background,** so a forgotten phone doesn't keep the SmartHub busy.
- With the hotspot off, only the same tiny button watcher runs as in V1.2+ (measured at about 0.03% of one core).
- The new safety features add almost nothing: the "is anyone connected?" check runs every 30 s, and only while the hotspot is on.

### 7 · Internet check and Beaver IoT install

- An **Internet** tile shows whether the SmartHub can reach the internet, and through which port (*yes · LAN port* when the Ethernet cable has internet). It really connects to Docker Hub, so *yes* means a download will work.
- **Devices · Beaver IoT:** if Beaver IoT is not installed, the dashboard asks *"Download and install Beaver IoT now?"*, but only when there is internet.
- **No internet? Use a USB pendrive.**
  1. On any PC, download **[beaver-iot.tar.gz](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/download/beaver-iot-usb/beaver-iot.tar.gz)** (about 550 MB, from the [Beaver IoT offline file release](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/tag/beaver-iot-usb)). Don't unzip it.
  2. Drag it to the top folder of a USB pendrive (FAT32, exFAT or NTFS).
  3. Plug the pendrive into any SmartHub USB port, then press **Devices → Beaver IoT → Install from USB pendrive**. The pendrive is mounted read-only and unmounted afterwards.

  The file is the official `milesight/beaver-iot` arm64 image, unchanged ([MIT licensed](https://github.com/Milesight-IoT/beaver-iot)), rebuilt by a GitHub Action. To make it yourself instead: `docker pull --platform linux/arm64 milesight/beaver-iot` then `docker save milesight/beaver-iot -o beaver-iot.tar`.
- Beaver IoT runs with `--restart unless-stopped`, data in `/var/lib/beaver-iot`, MQTT on 1883. Its web page is on port **80**: the dashboard itself listens on 8080, and while the hotspot is on, `http://192.168.4.1` (port 80) on the hotspot is passed to the dashboard, never to Beaver. Open it from your LAN at the SmartHub's Ethernet/WiFi IP (DHCP or fixed). It is never reachable on the hotspot IP `192.168.4.1`, so Beaver and its MQTT broker only ever use your network IP.

### 8 · Design updates

- **Tap a tile to go to it.** Tapping a tile at the top opens the right tab and scrolls to its card: Ethernet → Ethernet settings, WiFi → Connect to WiFi, USB / Docker → Devices, CPU temperature / Hardware → Hardware check, Internet → Beaver IoT.
- **The Hardware tile says what's wrong.** With one problem it shows its name (for example *RTC battery*) instead of just *1 issue*.
- **Show / Hide on passwords.** WiFi and hotspot password boxes have a **Show** button, so you can check what you typed before you save. A typo in the hotspot password is the easiest way to lock yourself out.
- **Safer "Turn off hotspot".** It is now a red outline button with more space above it, so it isn't mistaken for **Save**. It still asks before turning the hotspot off.
- **Beaver IoT card shows where to find it.** *Status* (green running, red stopped), *Web page* `http://<LAN IP>` and *MQTT broker* `<LAN IP>:1883`, using the SmartHub's Ethernet IP, with a note that both are blocked on the hotspot address `192.168.4.1`.
- After you save a setting the message now says **Saved ✓**.
- **Default password warning.** While the hotspot still uses `smarthub1`, the Hotspot card shows an amber note asking you to change it.
- **Product code in the Hardware check.** The SmartHub reads its RAM and eMMC size and shows its Cytron variant, for example **IRIV-SH5-W432** (Wireless, 4GB RAM, 32GB eMMC), also under the title. Variants: W216, W432, W864, W1664.
- **Beaver IoT install that can't start is reported.** If port 80 or 1883 is already used (for example by Mosquitto), the dashboard and installer now say so and offer the install again, instead of showing Beaver as installed when it never started.

### 9 · Password, serial number, problem report, log, time

<p align="center"><img src="docs/v2-support.svg" alt="Log in card, System card with serial number and Restart / Shut down, Report a problem card" width="760"></p>

- **Dashboard password** (Network tab, off by default). Once set, anyone who joins the hotspot must log in before they can see or change anything. Forgot it? Hold USER for **15 s** (network reset): this also removes the dashboard password. The password is stored hashed (PBKDF2), never in plain text, and wrong guesses are slowed to one per second. Logins end when the hotspot turns off or the password changes.
- **Serial number** (System tab). Every CM5 has a unique serial burned into the chip at the factory, for example `1000000012345678`. It can't be changed and no two SmartHubs share it, so a problem report always traces back to one unit.
- **Report a problem** (System tab). Press **Make report**, write what went wrong at the top, then **Copy report** and paste it into your message to Cytron support. The report has the serial, product code, dashboard and OS version, uptime, hardware problems, network and Docker state, and the last 25 log lines. It never includes passwords or IP addresses. You can turn this card off in **Network → Safety options**.
- **Log** (System tab). **Show** lists the dashboard's last 200 log lines (`journalctl -u smarthub-ap`).
- **Restart / Shut down** (System tab), each asks first. After a restart the hotspot is off: hold USER 5 s to turn it on. After a shut down, unplug the power and plug it back in to start.
- **Date and time** (System tab). Shows the SmartHub time, time zone, whether it gets internet time, and the RTC clock. **Use this phone's time and time zone** sets the time zone, and also sets the clock (and the RTC) when the SmartHub has no internet time.

### See it

<p align="center"><img src="docs/v2-screens.png" alt="V2.0 dashboard: Network, Devices and System tabs" width="800"><br><sub>Network, Devices and System tabs (sample data)</sub></p>

<details>
<summary><b>See the whole Network tab, with Safety options</b></summary>
<p align="center"><img src="docs/v2-network.png" alt="Network tab: connections, Ethernet, WiFi, hotspot and safety options" width="360"></p>
</details>

### V1.4.1 vs V2.0

| | V1.4.1 | V2.0 |
|---|---|---|
| Network setup (Ethernet / WiFi / hotspot) | ✅ | ✅ |
| Docker start / stop / restart | ✅ | ✅ |
| Overview tiles + tabs + dark mode | ❌ | ✅ |
| USB ports: what's plugged in | ❌ | ✅ |
| Hardware check from the datasheet | ❌ | ✅ |
| OS + software versions | ❌ | ✅ |
| Port closed and freed while hotspot is off | ❌ (always open) | ✅ |
| Hotspot turns off by itself when nobody is connected | ❌ | ✅ |
| Network reset: hold USER 15 s | ❌ | ✅ |
| SSH blocked for hotspot devices, other websites blocked | ❌ | ✅ |
| Beaver IoT / MQTT / Docker apps blocked on the hotspot IP `192.168.4.1` | ❌ | ✅ |
| Internet sharing for hotspot devices | Always on | Switch, off by default |
| Internet check + Beaver IoT install (internet or USB pendrive) | ❌ | ✅ |
| Tappable tiles, Show/Hide passwords, Beaver web + MQTT address | ❌ | ✅ |
| Dashboard password, serial number, problem report, log, restart, date/time | ❌ | ✅ |
| Open through an SSH tunnel while hotspot is off | ✅ | ❌ (port is closed) |

### Tested on real hardware (9 Dec 2026)

IRIV SmartHub CM5 **IRIV-SH5-W216** (Compute Module 5 Rev 1.0, 2 GB RAM, 16 GB eMMC), Raspberry Pi OS **trixie** (Debian 13), kernel 6.18:

| Test | Result |
|---|---|
| One-line installer: banner, board checks, buzzer + LED0 pulse | ✅ |
| Installer asks *"Install Docker + Beaver IoT now?"*, answered yes | ✅ Docker 29.1 installed, Beaver IoT running |
| Beaver IoT web page (`http://<LAN IP>:9080`) and MQTT 1883 on the LAN | ✅ |
| Hold USER 5 s: hotspot on, beep, LED0 blinks | ✅ |
| Phone joins `smarthub` and opens the dashboard at `http://192.168.4.1` | ✅ |
| Hotspot off: dashboard port closed, WiFi goes back to the saved network | ✅ |
| Auto-off: hotspot turns itself off after 15 min with nobody connected | ✅ |
| Hotspot firewall loaded (Beaver, MQTT and other apps dropped on the hotspot); put back within 30 s if removed | ✅ |
| SSH blocked for hotspot devices (`DenyUsers *@192.168.4.0/24`) | ✅ rule in place |
| Internet switch off: hotspot DHCP gives phones no gateway | ✅ |
| 15 s network reset: Ethernet + WiFi to DHCP, hotspot back to `smarthub` / `smarthub1` | ✅ (reset run from software) |
| Hardware check: product code, RAM, eMMC, RTC battery (3.31 V), HDMI0/1, temperature, power | ✅ |
| Serial number matches `grep Serial /proc/cpuinfo` | ✅ |
| Date and time shown: time zone, internet time, RTC | ✅ |
| Dashboard password: set, locked without login, wrong password slowed, log in, remove | ✅ |
| Default hotspot password note: shown with `smarthub1`, hidden after a change | ✅ |
| Log viewer and *Report a problem* (no passwords, no IP addresses) | ✅ |

Found and fixed during this test: the USER button did nothing on trixie (newer GPIO library); Beaver IoT / MQTT stayed reachable from the hotspot when Docker was installed while the hotspot was on; *Report a problem* included IP addresses from the log lines.

### Stress test (10 Dec 2026)

Same board (IRIV-SH5-W216, 2 GB RAM, trixie), dashboard V2.0, Beaver IoT running the whole time. About 20 minutes and ~4,000 dashboard requests: **no crash, no failed request, no memory leak, no thermal throttling.**

| Test | Result |
|---|---|
| Dashboard, 10 busy users for 2 min | ✅ 1,511 requests, 0 errors · status 0.2 s typical, 0.7 s worst |
| Dashboard, 30 busy users for 2 min | ✅ 2,187 requests, 0 errors · status 1.4 s typical, 2.9 s worst |
| Memory leak | ✅ none: 32 → 36 MB under load, then steady |
| All 4 CPU cores at 100 % for 10 min | ✅ max **56.5 °C**, stayed at **2.4 GHz**, no throttling or under-voltage |
| Dashboard while the CPU is maxed | ✅ status 0.23–0.26 s, same as idle |
| Hotspot auto-off | ✅ off after 15 min with no phone connected |

A *busy user* sends a request every 0.2–1 s; the page itself refreshes every 10 s, so 30 busy users is about 6× heavier than 30 real phones.

**Memory is the limit on 2 GB units with Beaver IoT:** Beaver's Java uses about 816 MB, leaving 70–250 MB free. CPU and heat have plenty of headroom. For Beaver IoT plus other containers, choose a 4 GB or 8 GB SmartHub. Full results: [issue #2](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/issues/2#issuecomment-7574269036).

### Hotspot test (11 Dec 2026)

Same board, Beaver IoT running. A Windows laptop joined `smarthub` like a user after each USER button press (the 5 s hold simulated on GPIO4).

| Test | Result |
|---|---|
| USER button, 10 rounds: `http://192.168.4.1` opens the **SmartHub Dashboard, never Beaver IoT** | ✅ 10 / 10 |
| Same, again with the WPA2 fix below | ✅ 6 / 6 rounds where the laptop joined |
| Beaver IoT 9080, MQTT 1883, other apps, SSH 22 from the hotspot | ✅ blocked in every round |
| Wrong address (Host header) on 192.168.4.1 | ✅ refused (403) |
| Dashboard listens only on `192.168.4.1:80`, nothing on the LAN while the hotspot is on | ✅ |
| Hotspot off: port 80 freed, firewall removed, WiFi back on the office network, Beaver IoT on the LAN | ✅ every round, under 12 s |
| Hotspot device gets no internet (sharing off) | ✅ no gateway |
| Auto-off with nobody connected | ✅ |
| Laptop stays on the hotspot 6 min while Beaver IoT is restarted from the dashboard | ✅ with WPA2: 1 failed check of 125 (before: 102 of 134) |

**Found and fixed: hotspot devices kept dropping off** (seen after pressing *Restart* on a Docker container). The cause was not Docker: NetworkManager also offered **WPA3**, and devices on WPA3 kept dropping off the CM5's hotspot. The hotspot is now **WPA2 only**. SmartHubs with an older hotspot profile are switched to WPA2 the next time the hotspot turns on.

### Port change test (11 Dec 2026)

The dashboard now listens on 8080 and Beaver IoT has port 80. Same board, updated with the one-line installer, which moved the existing Beaver IoT from 9080 to 80 (data kept). 5 rounds with the USER button and a laptop on `smarthub`:

| Test | Result |
|---|---|
| `http://192.168.4.1` on the hotspot opens the **SmartHub Dashboard** (port 80 passed to 8080) | ✅ 5 / 5 |
| `http://192.168.4.1:8080` also opens the dashboard; wrong Host refused (403) | ✅ 5 / 5 |
| Port 80 rule in place within 2-3 s of the hotspot turning on, ahead of Docker's rules | ✅ 5 / 5 |
| Beaver IoT at `http://<LAN IP>` (port 80) on the LAN, hotspot on and off | ✅ 5 / 5 |
| 9080, MQTT 1883, SSH 22, other apps from the hotspot | ✅ blocked |
| Docker restarted while the hotspot is on: rule stays first, dashboard still opens, Beaver back on the LAN | ✅ |
| Hotspot off: rule removed, port 8080 closed, Beaver IoT still on port 80 | ✅ 5 / 5 |

### Bookworm with kernel 6.12 (11 Dec 2026)

A second SmartHub (Raspberry Pi OS **bookworm**, kernel 6.12) installed fine, but **the USER button did nothing**. On this kernel the GPIO chip with the button, LED0 and buzzer is `gpiochip15`, not `gpiochip0`. The dashboard now finds the chip by its name (`pinctrl-rp1`), so it works whatever number the kernel gives it. Every SmartHub has the same hardware (USER = GPIO4, LED0 = GPIO20, buzzer = GPIO19); only the OS and kernel differ.

| Test (bookworm, kernel 6.12) | Result |
|---|---|
| Hold USER 5 s: hotspot on (`192.168.4.1`), dashboard open on 8080, LED0 flashing | ✅ |
| Hold USER 5 s again: hotspot off, port 8080 closed, LED0 off | ✅ |

### Not yet confirmed on real hardware


- **Holding USER a full 15 s** (3 beeps, network reset).
- **Port labels.** That "USB 3.0 port 1/2" and "hub port N" match the physical ports. Plug a device into each port, one at a time, to check.
- **Date and time** set from a phone with no internet, and the RTC keeping it after a power cut.
- **Report a problem:** *Copy report* works on iPhone and Android browsers.
- **Beaver port busy:** with Mosquitto on 1883, *Install Beaver IoT* says the port is in use.

Please report anything odd on [GitHub Issues](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/issues).

---

Set up your **IRIV SmartHub CM5** network with just a phone. Hold one button and the SmartHub makes its own WiFi hotspot. Open a web page and choose Ethernet or WiFi settings. No keyboard, screen or app needed.

**You need:** an IRIV SmartHub CM5 running Raspberry Pi OS Bookworm or newer, and a phone or laptop with WiFi.

### 🪶 Very light: safe to leave running

It runs in the background all the time, so it is built to use almost nothing. Measured on an IRIV SmartHub CM5 (4 cores) over 60 seconds:

| | CPU | RAM |
|---|---|---|
| Idle, hotspot **off** | **~0.03 %** of one core (17 ms per minute) | ~27 MB |
| Idle, hotspot **on** (LED0 flashing) | **~0.04 %** of one core (23 ms per minute) | ~27 MB |
| Dashboard open in a browser | Small, short bursts every 10 s while the page is open | ~27 MB |

**Why it is so light:**
- The USER button uses kernel GPIO events, so it sleeps until the button is actually pressed. Nothing keeps checking the pin.
- The LED0 check reads wlan0's address directly and starts no other program.
- The web page does no work until someone opens it. It uses only Python's standard library, so there is no extra framework.

Check it yourself:

```bash
ps -o %cpu,rss,etime -p $(systemctl show smarthub-ap -p MainPID --value)   # CPU %, RAM in KB, uptime
```

---

## Ready image (Raspberry Pi OS trixie + dashboard)

No terminal needed: the [V2.0 release](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/tag/v2.0) has the ready image **`smarthub-cm5-v2.0.img.xz`**, the official Raspberry Pi OS trixie (64-bit, with desktop) with this dashboard already installed. Nothing else of Raspberry Pi OS is changed.

1. Put the SmartHub's CM5 eMMC in USB boot mode and connect it to your PC (`rpiboot`, as for any CM5).
2. In **Raspberry Pi Imager**: *Choose OS → Use custom* → pick the `.img.xz`. You may set user, WiFi and SSH in Imager's settings.
3. Boot the SmartHub. Without Imager settings, the desktop asks you to create a user on the first boot (keyboard + screen).
4. The dashboard already runs: go on with [Step 2](#step-2--hold-the-user-button-for-5-seconds). Beaver IoT is not in the image: install it from the dashboard (**Devices** tab).

Check the download with the `.sha256` file next to it. `cat /etc/smarthub-image` on the SmartHub shows which dashboard and Raspberry Pi OS it was built from. The image is rebuilt from the newest Raspberry Pi OS by the [image workflow](.github/workflows/image.yml).

## Step 1 · Install

<p align="center"><img src="docs/step1-install.svg" alt="Run the install command; every check shows OK, including the OS (bookworm or trixie)" width="760"></p>

Open a terminal on the SmartHub (keyboard + screen, or SSH) and paste **one** line:

```bash
curl -fsSL https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/main/install.sh | sudo bash
```

The installer **checks your SmartHub before changing anything**. Each check prints `[OK]`:

| Check | What it means |
|---|---|
| Compute Module 5 | Right compute module |
| Raspberry Pi OS bookworm or trixie | Shows which OS and kernel it found. Both get the same dashboard: it picks the right GPIO library itself, and on trixie the installer adds `iptables`. Any other OS: asks before going on |
| GPIO chip | Which chip has the USER button, LED0 and buzzer (`gpiochip0`, or `gpiochip15` on bookworm with kernel 6.12) |
| SmartHub onboard USB hub (`1a86:8091`) | It is an IRIV SmartHub CM5 carrier board, not another CM5 board |
| NetworkManager, gpiozero, libgpiod | Right OS (Raspberry Pi OS Bookworm or newer) |
| USER button (GPIO4) | Button wired and not pressed |
| Buzzer (GPIO19) + LED0 (GPIO20) | **You hear a beep and see LED0 blink** |
| WiFi supports AP mode | The hotspot can start |
| Docker and Beaver IoT *(optional)* | Shows whether Docker and Beaver IoT are installed. If not, you are asked at step 4; the dashboard installs either way |

**If a check fails**, the installer asks before going further:

```
  [FAIL] SmartHub USB hub not found - not an IRIV SmartHub CM5? ...
         Skip this check and install anyway? [y/N]
```

- Press **Enter** (or `n`) to stop. Nothing is changed.
- Press **`y`** to skip it and install anyway. The buzzer/LED test is then skipped too, and at the end it warns that some features may not work.
- To skip failed checks without being asked, for example in a script:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/main/install.sh | sudo bash -s -- --force
  ```
- Missing **software** (NetworkManager, gpiozero, libgpiod) can't be skipped, because the dashboard can't run without it. The installer tells you the `apt install` command to fix it. At the end it prints the address to open: `http://192.168.4.1`.

**Beaver IoT.** The installer starts with the `/////////////// CYTRON SMARTHUB V2.0 ///////////////` banner and already shows in step 1 whether Docker and Beaver IoT are installed. After the dashboard is installed (step 4), it asks about anything missing and **waits for your answer**: type **`y`** (yes) or **`n`** (no). Pressing Enter alone asks again.

- Already installed: `[OK] Beaver IoT already installed`. Nothing changes.
- Not installed: it asks
  ```
  Beaver IoT is not installed. Install it now? [y/n]
  ```
  Type **`y`** to download and start it (about 550 MB, a few minutes). It tries Docker Hub first, then the copy on this GitHub page. Type **`n`** to skip; you can still install it later from the dashboard (**Devices → Beaver IoT**, internet or USB pendrive).
- Docker not installed: it asks *"Beaver IoT needs Docker, which is not installed. Install Docker + Beaver IoT now? [y/n]"*. **`y`** installs Docker first (a few minutes), then Beaver IoT.
- With no keyboard (for example in a script) the answer is no, so the installer never hangs. To install without being asked, add `--beaver` (install it) or `--no-beaver` (skip it):
  ```bash
  curl -fsSL https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/main/install.sh | sudo bash -s -- --beaver
  ```
- Beaver uses the same settings as the dashboard's Install button: web page on port **80**, MQTT on **1883**, data in `/var/lib/beaver-iot`. Open it at the SmartHub's LAN IP, never `192.168.4.1`.

**Cytron staff: record the serial number.** Add `--register` to keep a record of this SmartHub in the private repo [Cytron-Industry/smarthub-units](https://github.com/Cytron-Industry/smarthub-units). It needs a Cytron GitHub login, so customers can't see or use it.

```bash
curl -fsSL https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/main/install.sh | sudo bash -s -- --register
```

At the end it asks for a **GitHub token** (typing is hidden) and uses it once, without saving it on the SmartHub. Make a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with resource owner **Cytron-Industry**, access to **smarthub-units** only, and **Contents: Read and write**. It saves `units/<serial>.json` with serial, product code, Ethernet MAC, OS, kernel, dashboard version and date; nothing about the customer's network. Registering the same unit again updates its file, so the file history shows every re-install. You can combine options, for example `--beaver --register`.

<details>
<summary><b>No internet on the SmartHub? Install from the download package</b></summary>

1. On your PC, download **`smarthub-cm5-dashboard.zip`** from [Releases](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/latest).
2. Copy it to the SmartHub with a USB stick, or with:
   ```bash
   scp smarthub-cm5-dashboard.zip pi@<smarthub-ip>:~
   ```
3. On the SmartHub:
   ```bash
   unzip smarthub-cm5-dashboard.zip
   sudo bash smarthub-cm5-dashboard/install.sh
   ```
</details>

---

## Step 2 · Hold the USER button for 5 seconds

<p align="center"><img src="docs/step2-button.svg" alt="Hold USER 5 seconds: beep, LED0 flashes" width="760"></p>

The **USER** button is on the right side, next to the USB 3.0 ports. Keep holding until you hear **one long beep**, then let go. **LED0 starts flashing** while the hotspot is on.

> 🛟 **Locked out?** Keep holding **USER for 15 seconds** until you hear **3 beeps**: Ethernet and WiFi go back to DHCP, and the hotspot goes back to `smarthub` / `smarthub1`, with no dashboard password. See [Safety options](#4--safety-options-auto-off-and-network-reset).

---

## Step 3 · Join the SmartHub WiFi

<p align="center"><img src="docs/step3-wifi.svg" alt="On your phone, join WiFi smarthub with password smarthub1" width="760"></p>

On your phone or laptop, open the WiFi settings and join:

| WiFi name | Password |
|---|---|
| **`smarthub`** | **`smarthub1`** |

> Your phone may say *"No internet"*. That is normal: internet sharing is off by default. Tap **Stay connected**.

---

## Step 4 · Open the dashboard

<p align="center"><img src="docs/step4-browser.svg" alt="Open a browser and type 192.168.4.1" width="760"></p>

Open any browser and type **`http://192.168.4.1`**.

The dashboard listens on port 8080 (`http://192.168.4.1:8080` works too). While the hotspot is on, the SmartHub passes the hotspot's port 80 to it, so the plain address opens the dashboard and port 80 stays free for Beaver IoT on your network.

> 🔒 **The dashboard only opens through the SmartHub hotspot.** In V2.0 it only runs while the hotspot is on, and only on the hotspot address `192.168.4.1`. From your normal office or factory network the page doesn't open at all, and with the hotspot off the port is closed. This is on purpose. The dashboard can change network settings and stop Docker containers (and has no login unless you set a [dashboard password](#passwords)), so a person must be at the device and hold the USER button to use it.
>
> | Opened from | Works? |
> |---|---|
> | Phone/laptop joined to the `smarthub` WiFi | ✅ |
> | Any other device on your normal network | ❌ |
> | Anything, while the hotspot is off | ❌ (port closed) |

### Passwords

There are two passwords. You can change both in the dashboard.

| Password | Default | What it protects | Change it in |
|---|---|---|---|
| **Hotspot WiFi** | `smarthub1` (WiFi name `smarthub`) | Joining the SmartHub hotspot | **Network** tab → **Hotspot** card: new name and/or password (8-63 characters), then **Save** |
| **Dashboard** | **None.** The dashboard opens without a login. | Seeing or changing anything in the dashboard | **Network** tab → **Dashboard password** card |

**Set, change or remove the dashboard password** (Network tab → **Dashboard password**):

- **Set:** type a new password (8-64 characters) and press **Save password**. From then on, everyone who opens the dashboard sees **Log in** first.
- **Change:** type the **current password** and the new one, then **Save password**. Everyone has to log in again.
- **Remove:** type the current password, leave the new one **blank**, then **Save password**.
- **Forgot it?** Hold **USER for 15 s** until you hear 3 beeps. This removes the dashboard password and sets the hotspot back to `smarthub` / `smarthub1`.

> 🔒 For devices in the field, change the hotspot password and set a dashboard password. `smarthub1` is published in this README.

---

## Step 5 · Set up your network

<p align="center"><img src="docs/step5-network.svg" alt="See eth0 IP, set Ethernet DHCP or static, connect the SmartHub to your WiFi" width="760"></p>

The dashboard is mainly for **seeing and setting up the SmartHub's network** without a keyboard or screen:

1. **See the IP address.** The **Ethernet** and **WiFi** tiles and the **Connections** card show the IP of **eth0** (Ethernet) and **wlan0** (WiFi), so you know where to find the SmartHub on your network.
2. **Set up Ethernet.** Choose **Dynamic (DHCP)**, or **Static** and enter the IP address, subnet mask, gateway and DNS. Then press **Apply**.
3. **Connect the SmartHub to your WiFi.** Press **Search WiFi**, pick your network, enter its password, choose DHCP or Static, then press **Connect**. The SmartHub leaves the hotspot and joins your WiFi. Your phone disconnects because the board has one WiFi radio. Check the new IP in your router, or turn the hotspot on again and look at **Connections**.

<details>
<summary><b>See a real screenshot and every section</b></summary>

<table>
<tr>
<td width="330"><img src="docs/v2-network.png" alt="Network tab screenshot" width="320"></td>
<td>

| Section | What you can do |
|---|---|
| **Tiles** (top) | Ethernet IP, Internet, WiFi, USB devices, Docker, CPU temperature, hardware issues |
| **Network · Connections** | eth0 / wlan0 state and IP address |
| **Network · Ethernet** | Choose **Dynamic (DHCP)** or **Static** (IP address, subnet mask, gateway, DNS), then **Apply** |
| **Network · Connect to WiFi** | **Search WiFi**, pick a network, enter its password, choose DHCP or Static, then **Connect** |
| **Network · Hotspot** | Change the hotspot name and password, or **Turn off hotspot** |
| **Network · Safety options** | Auto-off time, network reset button, internet sharing |
| **Devices** | USB ports, and Docker containers: 🟢 running, ⚪ stopped, 🔴 error. **Start**, **Stop** or **Restart** them. **Beaver IoT:** install from the internet or a USB pendrive |
| **Network · Dashboard password** | Set, change or remove the login password |
| **System** | Hardware check, serial number, OS and software versions, **Restart** / **Shut down**, date and time, **Report a problem**, log |

**Good to know**

- Connecting to WiFi **turns the hotspot off**, because the board has one WiFi radio, so your phone disconnects. If the connection fails, the hotspot comes back on.
- Changing Ethernet can change the SmartHub's IP address on your wired network.
- The page refreshes itself every 10 seconds.

</td>
</tr>
</table>
</details>

---

## Step 6 · Turn the hotspot off

<p align="center"><img src="docs/step6-off.svg" alt="Hold USER 5 seconds again or press Turn off hotspot: two beeps, LED0 off" width="760"></p>

When you're done, hold **USER** for 5 seconds again: you hear **two short beeps** and **LED0 turns off**. You can also press **Turn off hotspot** on the dashboard. If you forget, it turns itself off after 15 minutes with nobody connected. The SmartHub stays on your network with the settings you made. The dashboard closes and its port is freed until you turn the hotspot on again.

| Sound | Meaning |
|---|---|
| 1 long beep | Hotspot on |
| 2 short beeps | Hotspot off (button, dashboard or auto-off), or WiFi connected |
| 3 beeps (holding USER 15 s) | Network reset: DHCP + default hotspot |
| 5 fast beeps | Something failed (see Troubleshooting) |

> 🔒 **Security:** change the default password `smarthub1` in the **Hotspot** card for devices in the field. It is published in this README.

---

## Update

Run the same install line again, or download the newest package from [Releases](https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/latest). Your settings are kept. The version is shown at the bottom of the dashboard.

## Troubleshooting

| Problem | Try |
|---|---|
| No beep when holding USER | `sudo systemctl status smarthub-ap`. Is it *active (running)*? |
| 5 fast beeps | `sudo journalctl -u smarthub-ap -n 30` shows the error |
| Can't see `smarthub` WiFi | Wait 10 s after the beep. Check LED0 is flashing |
| Page doesn't open | Try `http://192.168.4.1:8080` |
| Phone or laptop keeps dropping off the hotspot | Update the dashboard: V2.0 uses WPA2 only. Forget the `smarthub` WiFi on the phone and join again |
| Page still doesn't open | You are not on the `smarthub` WiFi, or the hotspot is off. Hold USER 5 s, wait for the beep, join `smarthub`, then open the address again |
| Hotspot turned off by itself | Auto-off: nobody was connected for 15 min. Hold USER 5 s to turn it on again, or change it in **Safety options** |
| "Beaver IoT install failed: it could not start" | Another app uses port 80 or 1883 (MQTT), often Mosquitto or a web server: `sudo ss -ltnp \| grep -E ':(80\|1883) '`. Stop it, then press Install again |
| Forgot the hotspot password, or a wrong static IP | Hold USER for **15 s** until you hear 3 beeps: network back to DHCP, hotspot back to `smarthub` / `smarthub1` |

Live log: `sudo journalctl -u smarthub-ap -f`

## Uninstall

```bash
sudo systemctl disable --now smarthub-ap
sudo rm -rf /opt/smarthub /etc/systemd/system/smarthub-ap.service \
  /etc/ssh/sshd_config.d/smarthub-ap.conf /etc/NetworkManager/dnsmasq-shared.d/smarthub-no-internet.conf
sudo systemctl reload ssh
```

## License

[MIT](LICENSE) © 2026 Dineshpal Singh. Free to use, change and share. Keep the copyright notice. No warranty.

---

<p align="center"><sub>Built for the IRIV SmartHub CM5 (Cytron Technologies)</sub></p>
