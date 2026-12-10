"""Build the online demo: the real dashboard page with sample data instead of a SmartHub.
Usage: python3 .github/demo.py <out_dir>   (GitHub Pages workflow; run from the repo root)"""
import json, os, shutil, sys

sys.path.insert(0, os.getcwd())
import smarthub_ap as s  # noqa: E402

out = sys.argv[1]
eth = {"device": "eth0", "state": "connected", "connection": "smarthub-eth", "ip": "192.168.1.50/24"}
DATA = {
    "status": {"ap": True, "ap_ssid": "smarthub", "ap_default_pw": True, "docker_error": "",
               "devices": [eth, {"device": "wlan0", "state": "connected", "connection": "smarthub-ap", "ip": "192.168.4.1/24"}],
               "containers": [{"name": "beaver-iot", "state": "running", "status": "Up 3 hours", "image": "milesight/beaver-iot"},
                              {"name": "node-red", "state": "exited", "status": "Exited (0) 2 days ago", "image": "nodered/node-red"}],
               "usb": [{"port": "USB 3.0 port 1", "name": "Ultra USB 3.0", "maker": "SanDisk", "id": "0781:5581", "speed": "5000 Mb/s"},
                       {"port": "USB 2.0 / mini PCIe (hub port 2)", "name": "USB-Serial", "maker": "FTDI", "id": "0403:6001", "speed": "12 Mb/s"}],
               "options": dict(s.DEFAULTS), "beaver": {"installed": True, "busy": False, "msg": "", "port": 9080},
               "reports": {"waiting": 0, "sent": [{"id": "0", "when": "2026-12-08 14:05", "number": 3, "url": "https://github.com/Cytron-Industry/smarthub-units/issues"}]}},
    "scan": [{"ssid": "Factory-WiFi", "signal": 82, "security": "WPA2"}, {"ssid": "Office", "signal": 64, "security": "WPA2 WPA3"},
             {"ssid": "Guest", "signal": 40, "security": ""}],
    "internet": {"via": "eth0"},
    "logs": {"log": "2026-12-09T09:12:03+08:00 smarthub python3[812]: SmartHub AP dashboard running - hold USER button 5 s to toggle AP\n"
                    "2026-12-09T09:40:11+08:00 smarthub python3[812]: Dashboard open on http://192.168.4.1:80"},
    "report": {"title": "SmartHub problem: 1000000012345678", "url": "https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/issues/new",
               "body": "**What went wrong?** (write here)\n\n\n| | |\n|---|---|\n| Serial | `1000000012345678` |\n"
                       "| Product | IRIV-SH5-W432 |\n| Dashboard | %s |" % s.VERSION},
    "system": {"serial": "1000000012345678", "time": {"now": "2026-12-09 09:41:27", "tz": "Asia/Kuala_Lumpur", "ntp": True, "rtc": "2026-12-09 01:41:27 UTC"},
               "os": "Debian GNU/Linux 12 (bookworm)", "kernel": "6.6.51+rpt-rpi-2712", "image": "Raspberry Pi reference 2024-11-19",
               "uptime": "2d 5h 12m", "packages": 1532, "hostname": "smarthub",
               "hardware": [{"name": "Product", "ok": True, "code": "IRIV-SH5-W432",
                             "detail": "IRIV-SH5-W432 · IRIV SmartHub CM5 Wireless 4GB RAM 32GB eMMC"},
                            {"name": "Compute Module 5", "ok": True, "detail": "Raspberry Pi Compute Module 5 Rev 1.0"},
                            {"name": "RAM", "ok": True, "detail": "4 GB"}, {"name": "eMMC storage", "ok": True, "detail": "31 GB"},
                            {"name": "M.2 NVMe SSD", "ok": None, "detail": "not fitted (optional)"},
                            {"name": "WiFi", "ok": True, "detail": "wlan0"}, {"name": "Bluetooth", "ok": True, "detail": "hci0"},
                            {"name": "Gigabit Ethernet", "ok": True, "detail": "link 1000 Mb/s"},
                            {"name": "USB 2.0 hub", "ok": True, "detail": "QinHeng 1a86:8091"},
                            {"name": "HDMI0", "ok": None, "detail": "no monitor"}, {"name": "HDMI1", "ok": None, "detail": "no monitor"},
                            {"name": "RTC + CR2032", "ok": True, "detail": "battery 3.05 V"},
                            {"name": "CPU temperature", "ok": True, "detail": "48.3 °C"},
                            {"name": "Power supply", "ok": True, "detail": "OK, no under-voltage"},
                            {"name": "USER button / LED0 / buzzer", "ok": True, "detail": "GPIO4 / GPIO20 / GPIO19 in use by this dashboard"}],
               "software": [{"name": "Python", "version": "3.11.2"}, {"name": "Docker", "version": "Docker version 27.3.1"},
                            {"name": "Docker Compose", "version": "Docker Compose version v2.29.7"},
                            {"name": "NetworkManager", "version": "nmcli tool, version 1.42.4"}, {"name": "Node.js", "version": None},
                            {"name": "Mosquitto MQTT", "version": None}, {"name": "Nginx", "version": None},
                            {"name": "Git", "version": "git version 2.39.5"}, {"name": "Node-RED", "version": None}]},
}
# answers the page's fetch() calls from DATA; settings are never saved
MOCK = """<script>const DEMO=%s;
window.fetch=async(u,o)=>new Response(JSON.stringify(o&&o.method=='POST'?{error:'Demo only - nothing is changed. Install it on your SmartHub to use it.'}:DEMO[u.split('/').pop()]),{status:o&&o.method=='POST'?400:200});
</script>""" % json.dumps(DATA)
BANNER = ('<div style="background:#ffd23f;color:#1d2330;text-align:center;font:600 13px system-ui;padding:6px">'
          'Demo with sample data: nothing is saved. <a href="https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard" '
          'style="color:#1d2330">Install it on your SmartHub</a></div>')
page = s.PAGE.replace('src="/logo.webp"', 'src="logo.webp"').replace("<body>", "<body>" + BANNER, 1).replace("<script>", MOCK + "<script>", 1)
assert page.count("DEMO=") == 1 and 'src="logo.webp"' in page, "dashboard page changed: update demo.py"
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
shutil.copy("logo.webp", out)
os.makedirs(os.path.join(out, "reports"), exist_ok=True)  # Cytron staff page: lists private reports after sign-in
shutil.copy(".github/reports.html", os.path.join(out, "reports", "index.html"))
print("demo written to", out)
