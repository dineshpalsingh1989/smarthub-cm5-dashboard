#!/usr/bin/env python3
"""IRIV SmartHub CM5 - AP-mode network dashboard.

Hold USER button (GPIO4) 5 s -> AP "smarthub" / "smarthub1" on 192.168.4.1 (1 long beep).
Hold again 5 s            -> AP off (2 short beeps). Error = 5 fast beeps.
Keep holding to 15 s      -> network reset (3 beeps): eth0 + WiFi DHCP, hotspot smarthub/smarthub1 and on, no dashboard password.
Hotspot turns itself off after N minutes with no one connected (dashboard option, default 15).
LED0 (GPIO20) flashes while the AP is on.
Browse http://192.168.4.1:<SMARTHUB_PORT> while connected to the AP (default port 80).
The web server only exists while the AP is on: AP off = port closed, free for other software.

Install/update: see README.md (one-line install.sh).   Self-test:  python3 smarthub_ap.py test
Needs Raspberry Pi OS Bookworm+ (NetworkManager/nmcli, gpiozero preinstalled).
"""
import base64, glob, gzip, hashlib, hmac, ipaddress, json, os, pathlib, re, secrets, shutil, socket, subprocess, sys, tempfile, threading, time, types
import urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AP, WIFI, ETH = "smarthub-ap", "smarthub-wifi", "smarthub-eth"  # NetworkManager profile names
PORT = int(os.environ.get("SMARTHUB_PORT", 80))  # 80 is taken if Beaver-IoT/docker runs on the box
HERE = os.path.dirname(os.path.abspath(__file__))
LOGO_FILE = os.path.join(HERE, "logo.webp")
REPORTS_FILE = os.path.join(HERE, "reports.json")  # problem reports waiting for internet + links of sent ones
SETTINGS_FILE = os.path.join(HERE, "settings.json")  # installer only replaces the .py/.webp, so this survives updates
DEFAULTS = {"auto_off": 15, "reset_button": True, "share_internet": False, "pw_hash": "", "report": True}  # report: Report a problem card on/off; auto_off: minutes, 0 = never; pw_hash "" = no dashboard password
VERSION = "V2.0-beta"
REPO = "https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard"
INBOX_API = "https://api.github.com/repos/Cytron-Industry/smarthub-inbox/contents/"  # private drop box; its Action files reports in smarthub-units
TOKEN_FILE = os.path.join(HERE, "report_token")  # inbox token, saved by installer --register; none = public GitHub link instead
# Cytron's public key: reports are encrypted on the SmartHub, so the inbox token can't read anyone's report
REPORT_CERT = """-----BEGIN CERTIFICATE-----
MIIESzCCArOgAwIBAgIULJqgiKGgpzgYSf9qZAAGMV8MMC0wDQYJKoZIhvcNAQEL
BQAwNDEhMB8GA1UEAwwYU21hcnRIdWIgcHJvYmxlbSByZXBvcnRzMQ8wDQYDVQQK
DAZDeXRyb24wIBcNMjYxMjEwMDEzMTIzWhgPMjEyNjExMTYwMTMxMjNaMDQxITAf
BgNVBAMMGFNtYXJ0SHViIHByb2JsZW0gcmVwb3J0czEPMA0GA1UECgwGQ3l0cm9u
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA0/kwwlGAFeRz30aNOQmp
Lw3XdMXxXrEe3r/VCVdy+xEO+uOj1EFEiWdWA01bblbw6QaaUUuLzGd3mxVGVYLq
v4uq3obKzXSHbwUFl1mtWJI0ED98fL4A3aCEteheJW4mHUicwHNpq5apLVk51ggh
6u+2nDu1zPf1FSsaSIBjmcIl68vr9daBhoy/k6+qYz+BHFA6/N6Hd9X5tUTVdriE
IGwmSum4FXyIbXlflqQM6HJ96POYvZuNmJyN6ViuYoOW6vkca1Pz53dS96NrHkpt
qRMXqKhliuf0M3/NimWyuUYKsHVS5KRlYrbitqk6Z/0taAPzqJPBD+DQHD/O7WJ6
n42HtrY/ezVBsgC8PAsJY+m+Zt0979ypsup56r42trK3CahefHUq1iGGRLpENQTh
7FxSOxYgC87axSSlv1S39vRyZDRR3rRKpTkgTxgJm8jPHgFrwnykFwGHLLPF/5go
Rby0dYkuk9j6i/1999kkUWm1ckQXPClnak6xhc3+Ue1/AgMBAAGjUzBRMB0GA1Ud
DgQWBBT65im63I7Qq/B8aiYDevaJz4WrmjAfBgNVHSMEGDAWgBT65im63I7Qq/B8
aiYDevaJz4WrmjAPBgNVHRMBAf8EBTADAQH/MA0GCSqGSIb3DQEBCwUAA4IBgQAh
Y1wvfHr96+yEq8Q8FEmPiW3dBObcst/DnKpZ+br7lvR665SidVkjFhA9VpmNf6i7
zy0pzta/BmTiC9VBzpl/mjQfmIbBLLLn12lAISR7U9NL06IIvAGnbVYqbrrIYGNI
/eA0nME7v1flLHDeuV/6sByHi2Tq2uLn0AmuKieUhQdycfz+nhP1QzO2N2WFPD7Q
dyoUWrRkzy3JVkyUT02A/Oe5sDDe/tsTF4jZGLwIHCruEoUQtL1MgkAtPyxRpfwd
COVWEblzg867BRIT6Kkry8cQMLfXlChK2dforpyxIdjCBRtIR0YKcWeC+pqeQHyF
SWkDnvId9cMmYuKvaoHV7sfg4cIQGpzZHx1SN4UCAArxMQAt82fSYfOiVexNJlDd
IojhdUTgUR5GVbbp4mwYYhJmTrUVXybLJzHxzlGh9+TPQEpu3VibPqHP5qhBguJO
N+XqONAwM/FZA5EAbIQkFLKAvV5WwzRrGbHT6B4xvVQMXnCS6Sphs4N/JWeG6dk=
-----END CERTIFICATE-----
"""
UNITS_API = "https://api.github.com/repos/Cytron-Industry/smarthub-units/contents/units/"  # private: Cytron staff only
# NetworkManager's hotspot DHCP server (dnsmasq) reads this dir; "dhcp-option=3" = give devices no gateway
NO_INTERNET_FILE = "/etc/NetworkManager/dnsmasq-shared.d/smarthub-no-internet.conf"
AUTO_OFF_CHOICES = (0, 5, 10, 15, 30, 60)
LOGO = pathlib.Path(LOGO_FILE).read_bytes() if os.path.exists(LOGO_FILE) else b""  # served locally: AP has no internet
buzzer = None
server = None    # dashboard web server; only running while the AP is up
scan_cache = []  # wlan0 can't scan while it is the AP, so we scan just before starting it


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip().strip("\0")
    except OSError:
        return default


def load_settings():
    try:
        return {**DEFAULTS, **json.loads(read(SETTINGS_FILE, "{}") or "{}")}
    except ValueError:  # corrupt file: fall back to defaults
        return dict(DEFAULTS)


settings = load_settings()


def set_options(d):
    m, rb, si, rp = d.get("auto_off"), d.get("reset_button"), d.get("share_internet"), d.get("report", settings["report"])
    if type(m) is not int or m not in AUTO_OFF_CHOICES or not all(isinstance(x, bool) for x in (rb, si, rp)):
        raise ValueError("Bad options")
    changed = si != settings["share_internet"]
    settings.update(auto_off=m, reset_button=rb, share_internet=si, report=rp)
    save_settings()
    apply_internet()
    if changed and ap_active():  # dnsmasq only re-reads its config when the hotspot restarts
        threading.Timer(1, nm, ("con", "up", AP)).start()


def save_settings():
    with open(SETTINGS_FILE + ".tmp", "w") as f:
        json.dump(settings, f)
    os.replace(SETTINGS_FILE + ".tmp", SETTINGS_FILE)  # atomic: power loss never leaves a half-written file


# ---------- Dashboard password (optional) ----------
sessions = set()                # login cookies; cleared when the hotspot goes off or the password changes
login_lock = threading.Lock()   # one guess at a time, 1 s per wrong guess: slows password guessing
OPEN_PATHS = ("/", "/logo.webp", "/api/login")


def pw_hash(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100000).hex()


def pw_ok(pw):
    h = settings["pw_hash"]
    return not h or hmac.compare_digest(pw_hash(pw, h.split("$")[0]), h)


def needs_login(path, cookie):
    if not settings["pw_hash"] or path in OPEN_PATHS:
        return False
    m = re.search(r"(?:^|;)\s*sh=([0-9a-f]{32})(?:;|$)", cookie or "")
    return not (m and m.group(1) in sessions)


def login(d):  # -> new session token
    with login_lock:
        if not settings["pw_hash"] or not pw_ok(str(d.get("password", ""))):
            time.sleep(1)
            raise ValueError("Wrong password")
        t = secrets.token_hex(16)
        sessions.add(t)
        return t


def set_password(d):
    cur, new = d.get("current", ""), d.get("new", "")
    if not isinstance(cur, str) or not isinstance(new, str):
        raise ValueError("Bad password")
    with login_lock:
        if not pw_ok(cur):
            time.sleep(1)
            raise ValueError("Current password is wrong")
    if new and not 8 <= len(new) <= 64:
        raise ValueError("Password 8-64 characters, or leave it blank for no password")
    settings["pw_hash"] = pw_hash(new) if new else ""
    save_settings()
    sessions.clear()  # everyone logs in again with the new password


def apply_internet():
    # shortcut: soft block - a device that sets its own gateway by hand still gets out; nft rule if that matters
    if settings["share_internet"]:
        if os.path.exists(NO_INTERNET_FILE):
            os.remove(NO_INTERNET_FILE)
    else:
        os.makedirs(os.path.dirname(NO_INTERNET_FILE), exist_ok=True)
        with open(NO_INTERNET_FILE, "w") as f:
            f.write("# smarthub-ap: hotspot devices get no gateway = no internet through the SmartHub\ndhcp-option=3\n")


def nm(*args, check=True):
    r = subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=60)
    if check and r.returncode:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    return r.stdout


def fields(line):  # nmcli -t separates with ':' and escapes ':' inside values as '\:'
    return [f.replace("\\:", ":") for f in re.split(r"(?<!\\):", line)]


# ---------- Access point ----------
def ap_active():
    return "activated" in nm("-g", "GENERAL.STATE", "con", "show", AP, check=False)


def ensure_ap():
    if nm("-g", "connection.id", "con", "show", AP, check=False).strip():
        return
    nm("con", "add", "type", "wifi", "ifname", "wlan0", "con-name", AP, "autoconnect", "no",
       "ssid", "smarthub", "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg",
       "ipv4.method", "shared", "ipv4.addresses", "192.168.4.1/24",  # shared = NM runs DHCP for clients
       "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", "smarthub1",
       "wifi-sec.proto", "rsn", "wifi-sec.pairwise", "ccmp", "wifi-sec.group", "ccmp")


def ap_on():
    global scan_cache
    if "enabled" not in nm("radio", "wifi"):
        nm("radio", "wifi", "on")
        time.sleep(3)  # let wlan0 become available before scanning / starting AP
    scan_cache = wifi_list("yes")
    ensure_ap()
    nm("con", "up", AP)


def ap_off():
    nm("con", "down", AP, check=False)  # NM then auto-reconnects the saved WiFi client profile


def toggle():  # called by the 5 s button hold
    try:
        if ap_active():
            buzzer.beep(0.1, 0.1, 2)
            ap_off()
        else:
            buzzer.beep(0.6, 0, 1)
            ap_on()
    except Exception as e:
        print("AP toggle failed:", e, flush=True)
        buzzer.beep(0.05, 0.05, 5)


def net_reset():  # USER held 15 s: undo network changes that can lock you out (bad static IP, forgotten hotspot password)
    if not settings["reset_button"]:
        return
    buzzer.beep(0.4, 0.2, 3)
    try:
        set_eth({"mode": "dhcp"})
        if nm("-g", "connection.id", "con", "show", WIFI, check=False).strip():  # keep the saved WiFi, just DHCP
            nm("con", "modify", WIFI, "ipv4.method", "auto", "ipv4.addresses", "", "ipv4.gateway", "", "ipv4.dns", "")
        ensure_ap()
        nm("con", "modify", AP, "ssid", "smarthub", "wifi-sec.psk", "smarthub1")
        nm("con", "up", AP) if ap_active() else ap_on()  # re-up applies the default name/password
        settings["pw_hash"] = ""  # a forgotten dashboard password is a lock-out too
        save_settings()
        sessions.clear()
        print("Network reset: eth0 + WiFi DHCP, hotspot smarthub/smarthub1, dashboard password removed", flush=True)
    except Exception as e:
        print("Network reset failed:", e, flush=True)
        buzzer.beep(0.05, 0.05, 5)


def ap_clients():  # phones/laptops joined to the hotspot; None if unknown
    try:
        r = subprocess.run(["iw", "dev", "wlan0", "station", "dump"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None if r.returncode else r.stdout.count("Station ")


def idle_tick(since, clients, now, minutes):  # -> (when the hotspot became empty, turn it off now?)
    if clients != 0 or not minutes:  # someone connected, unknown (iw missing), or auto-off disabled
        return None, False
    since = now if since is None else since
    return since, now - since >= minutes * 60


def wlan0_is_ap():  # no subprocess, so it is cheap to poll: AP mode <=> wlan0 holds 192.168.4.1
    import fcntl, socket, struct
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:  # 0x8915 = SIOCGIFADDR
            return fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", b"wlan0"))[20:24] == socket.inet_aton("192.168.4.1")
        except OSError:  # wlan0 has no IPv4 address
            return False


def button_loop(on_hold, hold=5, line=None, on_long=None, long=15):
    # Kernel GPIO edge events: the thread sleeps with zero CPU until the button moves.
    # (gpiozero's Button costs ~1% CPU forever because lgpio polls for edges.)
    if line is None:
        import gpiod
        if hasattr(gpiod, "request_lines"):  # libgpiod v2 (Raspberry Pi OS trixie): wrap it in the v1 calls used below
            from gpiod.line import Bias, Direction, Edge
            req = gpiod.request_lines("/dev/gpiochip0", consumer="smarthub", config={4: gpiod.LineSettings(
                direction=Direction.INPUT, bias=Bias.PULL_UP, edge_detection=Edge.BOTH)})
            line = types.SimpleNamespace(get_value=lambda: req.get_value(4).value,
                                         event_wait=lambda sec, nsec: req.wait_edge_events(sec + nsec / 1e9),
                                         event_read_multiple=req.read_edge_events)
        else:  # libgpiod v1 (bookworm)
            line = gpiod.Chip("gpiochip0").get_line(4)
            line.request(consumer="smarthub", type=gpiod.LINE_REQ_EV_BOTH_EDGES, flags=gpiod.LINE_REQ_FLAG_BIAS_PULL_UP)

    def wait(t):  # block until an edge or timeout; drop queued edges, we only read the level
        if line.event_wait(sec=int(t), nsec=int(t % 1 * 1e9)):
            line.event_read_multiple()

    def held_until(end):  # True if the button is still down at monotonic time `end`
        while line.get_value() == 0 and end - time.monotonic() > 0:
            wait(end - time.monotonic())
        return line.get_value() == 0

    while True:
        wait(3600)
        if line.get_value():  # high = not pressed
            continue
        t0 = time.monotonic()
        if held_until(t0 + hold):  # still held after 5 s
            on_hold()
            if on_long and held_until(t0 + long):  # kept holding to 15 s
                on_long()
            while line.get_value() == 0:  # wait for release before re-arming
                wait(3600)


def web(on):  # open the dashboard port only while the AP is up; close it (free the port) when it goes down
    global server
    if on and server is None:
        try:
            server = ThreadingHTTPServer(("192.168.4.1", PORT), Handler)
        except OSError as e:  # e.g. another app took the port
            print("Dashboard could not open port", PORT, "-", e, flush=True)
            buzzer.beep(0.05, 0.05, 5)
            return
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("Dashboard open on http://192.168.4.1:%d" % PORT, flush=True)
    elif not on and server is not None:
        server.shutdown()
        server.server_close()
        server = None
        sessions.clear()
        print("Dashboard closed, port %d is free" % PORT, flush=True)


def fw_rules():  # hotspot devices may only reach the dashboard + DHCP/DNS, not Beaver IoT, MQTT or other apps
    return [["INPUT", "-i", "wlan0", "-p", "tcp", "-m", "multiport", "!", "--dports", "%d,53" % PORT],
            ["INPUT", "-i", "wlan0", "-p", "udp", "-m", "multiport", "!", "--dports", "53,67"],
            ["DOCKER-USER", "-i", "wlan0", "-m", "conntrack", "--ctstate", "DNAT"]]  # docker -p ports skip INPUT


def firewall(on):  # only while the AP is up: in WiFi client mode wlan0 is the user's normal network
    for cmd in ("iptables", "ip6tables"):
        for r in fw_rules():
            rule = r + ["-m", "comment", "--comment", "smarthub-ap", "-j", "DROP"]
            try:
                if on and not subprocess.run([cmd, "-C", *rule], capture_output=True, timeout=10).returncode:
                    continue  # already in place (30 s re-check): no gap
                while not subprocess.run([cmd, "-D", *rule], capture_output=True, timeout=10).returncode:
                    pass  # remove every copy, also ones left by a crash
                if on:  # fails quietly if Docker (DOCKER-USER chain) is not installed
                    subprocess.run([cmd, "-I", *rule], capture_output=True, timeout=10)
            except (OSError, subprocess.TimeoutExpired) as e:  # no iptables = no Docker; nothing to protect
                print("Firewall:", cmd, e, flush=True)
                break


def ap_watch(led):  # LED0 + web server follow the real AP state, whatever changed it (button, dashboard, WiFi)
    up, idle, n = False, None, 0
    firewall(False)  # clear rules a crash left behind while the AP was on
    while True:
        on = wlan0_is_ap()
        if on != up:
            led.blink(0.5, 0.5) if on else led.off()
            firewall(on)
            web(on)
            up, idle = on, None
        n += 1
        if on and n % 15 == 0 and shutil.which("iptables"):  # Docker/iptables may arrive while the AP is up
            firewall(True)
        if on and n % 15 == 0:  # every 30 s: is anyone still on the hotspot?
            idle, off = idle_tick(idle, ap_clients(), time.monotonic(), settings["auto_off"])
            if off:
                print("No one on the hotspot for %d min - turning it off" % settings["auto_off"], flush=True)
                buzzer.beep(0.1, 0.1, 2)
                ap_off()
        time.sleep(2)


def set_ap(d):
    ssid, pw = d.get("ssid", ""), d.get("password", "")
    if not 1 <= len(ssid.encode()) <= 32 or not 8 <= len(pw) <= 63:
        raise ValueError("AP name 1-32 chars, password 8-63 chars")
    ensure_ap()
    nm("con", "modify", AP, "ssid", ssid, "wifi-sec.psk", pw)
    if ap_active():
        threading.Timer(1, nm, ("con", "up", AP)).start()  # restart after the reply is sent


# ---------- Ethernet / WiFi client ----------
def ipv4_args(d):
    if d.get("mode") != "static":
        return ["ipv4.method", "auto"]
    ip = d.get("ip", "").strip()
    args = ["ipv4.method", "manual", "ipv4.addresses",
            str(ipaddress.IPv4Interface(ip if "/" in ip else ip + "/24"))]
    if d.get("gateway", "").strip():
        args += ["ipv4.gateway", str(ipaddress.IPv4Address(d["gateway"].strip()))]
    if d.get("dns", "").strip():
        args += ["ipv4.dns", ",".join(str(ipaddress.IPv4Address(x)) for x in d["dns"].replace(",", " ").split())]
    return args


def replace_profile(name, args):  # add the new profile first: if nmcli refuses it, the old one is still there
    nm("con", "delete", name + "-new", check=False)  # leftover from an interrupted change
    nm("con", "add", "con-name", name + "-new", *args)
    nm("con", "delete", name, check=False)
    nm("con", "modify", name + "-new", "connection.id", name)


def set_eth(d):
    replace_profile(ETH, ["type", "ethernet", "ifname", "eth0",
                          "connection.autoconnect-priority", "10", *ipv4_args(d)])
    nm("con", "up", ETH, check=False)  # no cable -> profile is saved and applies when plugged


def set_wifi(d):
    ssid, pw = d.get("ssid", ""), d.get("password", "")
    if not 1 <= len(ssid.encode()) <= 32:
        raise ValueError("Pick a WiFi network")
    if pw and not 8 <= len(pw) <= 63:
        raise ValueError("WiFi password must be 8-63 chars")
    sec = ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", pw] if pw else []
    replace_profile(WIFI, ["type", "wifi", "ifname", "wlan0", "ssid", ssid,
                           "connection.autoconnect-priority", "10", *sec, *ipv4_args(d)])

    def go():  # wlan0 is one radio: joining WiFi drops the AP; bring the AP back if it fails
        try:
            nm("con", "up", WIFI)
            buzzer.beep(0.1, 0.1, 2)
        except RuntimeError as e:
            print("WiFi connect failed:", e, flush=True)
            nm("con", "up", AP, check=False)
            buzzer.beep(0.05, 0.05, 5)
    threading.Timer(1, go).start()


def wifi_list(rescan="no"):
    best = {}
    for line in nm("-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", rescan, check=False).splitlines():
        f = fields(line)
        if len(f) == 3 and f[0] and int(f[1] or 0) > best.get(f[0], {}).get("signal", -1):
            best[f[0]] = {"ssid": f[0], "signal": int(f[1] or 0), "security": f[2]}
    return sorted(best.values(), key=lambda w: -w["signal"])


# ---------- Docker containers ----------
def docker(*args, timeout=90):
    r = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    return r.stdout


def containers():
    out = docker("ps", "-a", "--format", "{{.Names}}\t{{.State}}\t{{.Status}}\t{{.Image}}")
    return [dict(zip(("name", "state", "status", "image"), l.split("\t"))) for l in out.splitlines()]


def set_docker(d):
    if d.get("action") not in ("start", "stop", "restart"):
        raise ValueError("Unknown action")
    if d.get("name") not in {c["name"] for c in containers()}:
        raise ValueError("Unknown container")
    docker(d["action"], d["name"])


def status():
    devs = []
    for line in nm("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev").splitlines():
        dev, typ, state, con = (fields(line) + [""] * 4)[:4]
        if typ in ("ethernet", "wifi") and state != "unmanaged":  # skip docker veth
            ip = nm("-g", "IP4.ADDRESS", "dev", "show", dev, check=False).strip()
            devs.append({"device": dev, "state": state, "connection": con, "ip": ip})
    ssid = nm("-g", "802-11-wireless.ssid", "con", "show", AP, check=False).strip() or "smarthub"
    default_pw = nm("-s", "-g", "802-11-wireless-security.psk", "con", "show", AP, check=False).strip() == "smarthub1"
    try:
        ctrs, derr = containers(), ""
    except FileNotFoundError:
        ctrs, derr = [], "Docker is not installed on this SmartHub."
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:  # e.g. docker daemon stopped
        ctrs, derr = [], "Docker error: " + str(e)
    return {"ap": ap_active(), "ap_ssid": ssid, "ap_default_pw": default_pw, "devices": devs, "containers": ctrs, "docker_error": derr,
            "usb": usb_devices(), "options": {**{k: v for k, v in settings.items() if k != "pw_hash"}, "pw_set": bool(settings["pw_hash"])},
            "beaver": {"installed": beaver_installed(ctrs), "busy": beaver_lock.locked(), "msg": beaver_msg[0], "port": BEAVER_PORT},
            "reports": (lambda r: {"waiting": len(r["waiting"]), "sent": r["sent"][-5:]})(load_reports())}


def internet():  # -> interface the SmartHub reaches the internet (Docker Hub) through, e.g. "eth0"; None = no internet
    try:
        dev = re.search(r"\bdev (\S+)", subprocess.run(["ip", "route", "get", "1.1.1.1"],
                                                       capture_output=True, text=True, timeout=5).stdout)
        if dev:  # there is a default route: can we really reach Docker Hub (DNS + HTTPS port)?
            socket.create_connection(("registry-1.docker.io", 443), timeout=4).close()
            return dev.group(1)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


# ---------- Beaver IoT (Milesight) - install from internet or USB pendrive ----------
BEAVER_IMAGE = "milesight/beaver-iot"
BEAVER_PORT = 9080 if PORT == 80 else 80  # official web port is 80; it would clash with this dashboard on 80
USB_MNT = "/run/smarthub-usb"
beaver_lock = threading.Lock()  # held while an install runs
beaver_msg = [""]               # progress, or why the last install failed


def beaver_installed(ctrs):  # "created" = docker run failed to start it (port busy): not installed
    return any((c["name"] == "beaver-iot" or c.get("image", "").startswith(BEAVER_IMAGE)) and c.get("state") != "created"
               for c in ctrs)


def usb_partitions(tree):  # lsblk -J tree -> [(device, mountpoint or None)] for filesystems on USB drives
    out = []

    def walk(n, usb):
        usb = usb or n.get("tran") == "usb"
        for c in n.get("children") or []:
            walk(c, usb)
        if usb and n.get("fstype") and not n.get("children"):
            out.append((n["name"], n.get("mountpoint")))
    for n in tree.get("blockdevices", []):
        walk(n, False)
    return out


def find_beaver_file(root):  # beaver*.tar or .tar.gz in the pendrive's top folder or one folder down
    hits = [p for p in sorted(glob.glob(os.path.join(root, "*")) + glob.glob(os.path.join(root, "*", "*")))
            if re.search(r"beaver.*\.tar(\.gz)?$", os.path.basename(p).lower()) and os.path.isfile(p)]
    return hits[0] if hits else None


def beaver_from_usb():  # docker load the image from a pendrive; -> image name to run
    lsblk = subprocess.run(["lsblk", "-J", "-p", "-o", "NAME,TRAN,FSTYPE,MOUNTPOINT"], capture_output=True, text=True, timeout=10)
    parts = usb_partitions(json.loads(lsblk.stdout or "{}"))
    if not parts:
        raise RuntimeError("No USB pendrive found - plug it into a USB port and try again")
    for dev, mnt in parts:
        mounted = not mnt
        if mounted:  # headless OS does not auto-mount pendrives; read-only so we never change the user's files
            os.makedirs(USB_MNT, exist_ok=True)
            if subprocess.run(["mount", "-o", "ro,nosuid,nodev,noexec", dev, USB_MNT], capture_output=True, timeout=30).returncode:
                continue
            mnt = USB_MNT
        try:
            f = find_beaver_file(mnt)
            if f:
                beaver_msg[0] = "Loading %s from the USB pendrive (a few minutes)..." % os.path.basename(f)
                out = docker("load", "-i", f, timeout=1800)
                image = re.search(r"Loaded image: (\S+)", out)
                if not image or not image.group(1).startswith(BEAVER_IMAGE):
                    raise RuntimeError("%s is not the Beaver IoT image (%s)" % (os.path.basename(f), out.strip()[-80:]))
                return image.group(1)
        finally:
            if mounted:
                subprocess.run(["umount", USB_MNT], capture_output=True, timeout=30)
    raise RuntimeError("No beaver-iot .tar file found on the USB pendrive")


def beaver_install(source):  # background thread: download/load can take many minutes
    try:
        image = BEAVER_IMAGE
        if source == "usb":
            image = beaver_from_usb()
        else:
            beaver_msg[0] = "Downloading Beaver IoT from the internet (a few minutes)..."
            docker("pull", BEAVER_IMAGE, timeout=1800)
        beaver_msg[0] = "Starting Beaver IoT..."
        rm = ["docker", "rm", "-f", "beaver-iot"]  # a container left by a failed start would block the name
        subprocess.run(rm, capture_output=True, timeout=60)
        try:
            docker("run", "-d", "--name", "beaver-iot", "--restart", "unless-stopped", "-v", "/var/lib/beaver-iot:/root",
                   "-p", "%d:80" % BEAVER_PORT, "-p", "1883:1883", image)  # 1883 = Beaver's built-in MQTT broker
        except RuntimeError as e:
            subprocess.run(rm, capture_output=True, timeout=60)
            raise RuntimeError("it could not start - is port %d or 1883 (MQTT) used by another app, e.g. Mosquitto? (%s)"
                               % (BEAVER_PORT, str(e)[-120:]))
        beaver_msg[0] = ""
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
        beaver_msg[0] = "Beaver IoT install failed: %s" % e
        print(beaver_msg[0], flush=True)
    finally:
        beaver_lock.release()


def set_beaver(d):
    if d.get("source") not in ("internet", "usb"):
        raise ValueError("Unknown source")
    if beaver_installed(containers()):
        raise ValueError("Beaver IoT is already installed")
    if not beaver_lock.acquire(blocking=False):
        raise ValueError("Beaver IoT install is already running")
    beaver_msg[0] = "Starting install..."
    threading.Thread(target=beaver_install, args=(d["source"],), daemon=True).start()


# ---------- USB ports ----------
def usb_port(name, path):
    """SmartHub port a USB device sits on. name: sysfs name ("1-1", "5-1.3"); path: its real sysfs path."""
    m = re.search(r"xhci-hcd\.(\d+)", path)  # the two blue ports each have their own CM5 xhci controller
    if m:
        return "USB 3.0 port %d" % (int(m.group(1)) + 1)
    # black ports + mini PCIe hang off the onboard USB 2.0 hub on the CM5's dwc2 port
    return "USB 2.0 / mini PCIe (hub port %s)" % name.rsplit(".", 1)[-1] if "." in name else "USB 2.0"


def usb_devices(root="/sys/bus/usb/devices"):
    out = []
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        d = os.path.join(root, name)
        if ":" in name or name.startswith("usb") or read(d + "/bDeviceClass") == "09":
            continue  # interfaces, root hubs, hubs (incl. the onboard hub)
        vid = read(d + "/idVendor")
        if vid:
            out.append({"port": usb_port(name, os.path.realpath(d)),
                        "name": read(d + "/product") or "Unknown device", "maker": read(d + "/manufacturer"),
                        "id": vid + ":" + read(d + "/idProduct"), "speed": read(d + "/speed") + " Mb/s"})
    return out


def usb_has(vid_pid, root="/sys/bus/usb/devices"):
    return any(read(os.path.join(root, n, "idVendor")) + ":" + read(os.path.join(root, n, "idProduct")) == vid_pid
               for n in (os.listdir(root) if os.path.isdir(root) else []))


# ---------- Hardware check (IRIV SmartHub CM5 datasheet) ----------
VARIANTS = {(16, 64): "W1664", (8, 64): "W864", (4, 32): "W432", (2, 16): "W216"}  # Cytron code IRIV-SH5-W<RAM GB><eMMC GB>


def product(ram_gb, emmc_gb, wifi):  # -> (code or None, description). Sizes read a bit low (OS reserve, GB vs GiB): round to nearest
    if not ram_gb or not emmc_gb:
        return None, "unknown (RAM or eMMC not found)"
    r = min((2, 4, 8, 16), key=lambda o: abs(ram_gb - o))
    e = min((16, 32, 64), key=lambda o: abs(emmc_gb - o))
    code = VARIANTS.get((r, e)) if wifi else None
    if code:
        return "IRIV-SH5-" + code, "IRIV SmartHub CM5 Wireless %dGB RAM %dGB eMMC" % (r, e)
    return None, "not a standard variant (%s%dGB RAM, %dGB eMMC)" % ("" if wifi else "no WiFi, ", r, e)


def hardware():
    rows = []
    add = lambda name, ok, detail: rows.append({"name": name, "ok": ok, "detail": detail})  # ok None = info only
    model = read("/proc/device-tree/model")
    add("Compute Module 5", "Compute Module 5" in model, model or "unknown")
    m = re.search(r"MemTotal:\s+(\d+)", read("/proc/meminfo"))
    mem = int(m.group(1)) / 1048576 if m else 0
    add("RAM", mem > 0, "%d GB" % round(mem) if mem else "unknown")
    emmc = int(read("/sys/block/mmcblk0/size", "0") or 0) * 512
    add("eMMC storage", emmc > 0, "%.0f GB" % (emmc / 1e9) if emmc else "not found")
    nvme = sorted(glob.glob("/sys/class/nvme/nvme*"))
    add("M.2 NVMe SSD", True if nvme else None, read(nvme[0] + "/model") if nvme else "not fitted (optional)")
    code, desc = product(mem, emmc / 1e9, os.path.exists("/sys/class/net/wlan0"))
    rows.insert(0, {"name": "Product", "ok": True if code else None, "detail": (code + " · " + desc) if code else desc, "code": code})
    add("WiFi", os.path.exists("/sys/class/net/wlan0"), "wlan0" if os.path.exists("/sys/class/net/wlan0") else "not found")
    add("Bluetooth", os.path.exists("/sys/class/bluetooth/hci0"), "hci0" if os.path.exists("/sys/class/bluetooth/hci0") else "not found")
    link = read("/sys/class/net/eth0/carrier") == "1"
    add("Gigabit Ethernet", True if link else None,
        "link %s Mb/s" % read("/sys/class/net/eth0/speed") if link else "no cable / no link")
    add("USB 2.0 hub", usb_has("1a86:8091"), "QinHeng 1a86:8091" if usb_has("1a86:8091") else "not found")
    for i in (1, 2):
        st = [read(p) for p in glob.glob("/sys/class/drm/card*-HDMI-A-%d/status" % i)]
        add("HDMI%d" % (i - 1), None, {"connected": "monitor connected", "disconnected": "no monitor"}.get(st[0] if st else "", "unknown"))
    rtc = os.path.exists("/sys/class/rtc/rtc0")
    bv = read("/sys/class/rtc/rtc0/battery_voltage")
    add("RTC + CR2032", rtc and (not bv or int(bv) > 2500000),
        (("battery %.2f V" if int(bv) > 2500000 else "battery %.2f V - low or no CR2032 fitted") % (int(bv) / 1e6)
         if bv else "battery voltage unknown") if rtc else "RTC not found")
    t = read("/sys/class/thermal/thermal_zone0/temp")
    add("CPU temperature", int(t) < 80000 if t else None, "%.1f °C" % (int(t) / 1000) if t else "unknown")
    try:
        thr = int(subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5).stdout.split("=")[1], 16)
        add("Power supply", not thr & 0x1, "under-voltage NOW" if thr & 0x1 else
            "under-voltage happened since boot" if thr & 0x10000 else "OK, no under-voltage")
    except (OSError, IndexError, ValueError, subprocess.TimeoutExpired):
        add("Power supply", None, "unknown (vcgencmd missing)")
    add("USER button / LED0 / buzzer", True, "GPIO4 / GPIO20 / GPIO19 in use by this dashboard")
    return rows


# ---------- OS + software ----------
def first_line(cmd):  # version line of a program, or None if not installed
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
    return lines[0][:70] if lines else None


SOFTWARE = [("Docker", ["docker", "--version"]), ("Docker Compose", ["docker", "compose", "version"]),
            ("NetworkManager", ["nmcli", "--version"]), ("Node.js", ["node", "--version"]),
            ("Mosquitto MQTT", ["mosquitto", "-h"]), ("Nginx", ["nginx", "-v"]), ("Git", ["git", "--version"])]


def serial():  # unique per CM5, burned into the chip at the factory
    m = re.search(r"^Serial\s*:\s*(\w+)", read("/proc/cpuinfo"), re.M)
    return m.group(1) if m else read("/proc/device-tree/serial-number") or "unknown"


def out(cmd, timeout=10):  # stdout of a command, "" if it is missing or fails
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def time_info():
    time.tzset()  # pick up a time zone changed since we started
    td = dict(l.split("=", 1) for l in out(["timedatectl", "show"]).splitlines() if "=" in l)
    rtc = read("/sys/class/rtc/rtc0/date")
    return {"now": time.strftime("%Y-%m-%d %H:%M:%S"), "tz": td.get("Timezone", "unknown"),
            "ntp": td.get("NTPSynchronized") == "yes", "rtc": rtc + " " + read("/sys/class/rtc/rtc0/time") + " UTC" if rtc else "no RTC"}


def set_time(d):  # phone's time + time zone; the clock is only set when there is no internet time
    tz, t = d.get("tz"), d.get("epoch")
    if not isinstance(tz, str) or not re.fullmatch(r"[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*", tz) \
            or not os.path.isfile("/usr/share/zoneinfo/" + tz):
        raise ValueError("Unknown time zone")
    if type(t) is not int or not 1700000000 < t < 4102444800:
        raise ValueError("Bad time")
    if subprocess.run(["timedatectl", "set-timezone", tz], capture_output=True, timeout=10).returncode:
        raise RuntimeError("Could not set the time zone")
    if not time_info()["ntp"]:
        subprocess.run(["date", "-s", "@%d" % t], capture_output=True, timeout=10, check=True)
        subprocess.run(["hwclock", "-w"], capture_output=True, timeout=10)  # also into the RTC so it survives power off; skip if missing


def set_power(d):
    a = {"reboot": "reboot", "poweroff": "poweroff"}.get(d.get("action"))
    if not a:
        raise ValueError("Unknown action")
    threading.Timer(1, subprocess.run, (["systemctl", a],)).start()  # after the reply is sent


def logs(n=200):
    return out(["journalctl", "-u", "smarthub-ap", "-n", str(n), "--no-pager", "-o", "short-iso"]) or "No log found"


def report():  # problem report for a GitHub issue: no passwords, no IP addresses
    y, st = system(), status()
    prod = next((h["detail"] for h in y["hardware"] if h["name"] == "Product"), "unknown")
    bad = "; ".join(h["name"] + ": " + h["detail"] for h in y["hardware"] if h["ok"] is False) or "none"
    ctrs = ", ".join(c["name"] + " " + c["state"] for c in st["containers"]) or st["docker_error"] or "none"
    log = "\n".join(report_log(logs(500).splitlines()))
    body = "\n".join([
        "**What went wrong?** (write here)", "", "",
        "| | |", "|---|---|", "| Serial | `%s` |" % y["serial"], "| Product | %s |" % prod, "| Dashboard | %s |" % VERSION,
        "| OS | %s, kernel %s |" % (y["os"], y["kernel"]), "| Uptime | %s |" % y["uptime"], "| Hardware problems | %s |" % bad,
        "| Network | %s |" % "; ".join(d["device"] + " " + d["state"] for d in st["devices"]), "| Docker | %s |" % ctrs,
        "", "<details><summary>Last log lines</summary>", "", "```", log, "```", "</details>"])
    return {"title": "SmartHub problem: %s" % y["serial"], "body": body, "url": REPO + "/issues/new", "private": bool(inbox_token())}


REPORT_MAX = 20000      # characters per report
report_lock = threading.Lock()  # reports.json
send_lock = threading.Lock()    # one sender at a time, so a report is never sent twice


def inbox_token():
    return read(TOKEN_FILE).strip()


def load_reports():
    try:
        with open(REPORTS_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"waiting": [], "sent": []}


def save_reports(r):
    with open(REPORTS_FILE + ".tmp", "w") as f:
        json.dump(r, f)
    os.replace(REPORTS_FILE + ".tmp", REPORTS_FILE)


def encrypt(data):  # -> openssl CMS (DER) that only Cytron's private key opens; openssl is on every Debian
    with open(os.path.join(tempfile.gettempdir(), "smarthub-report-cert.pem"), "w") as f:
        f.write(REPORT_CERT)
    return subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "DER", f.name],
                          input=data, capture_output=True, check=True, timeout=20).stdout


def gh(url, data=None, method=None):  # GitHub API with the inbox token -> parsed JSON
    h = {"Authorization": "Bearer " + inbox_token(), "Accept": "application/vnd.github+json", "User-Agent": "smarthub"}
    req = urllib.request.Request(url, json.dumps(data).encode() if data else None, h, method=method)
    with urllib.request.urlopen(req, timeout=20) as f:
        return json.load(f)


def queue_report(d):  # POST /api/report: keep it on the SmartHub, send when there is internet
    if not settings["report"] or not inbox_token():
        raise RuntimeError("Sending reports to Cytron is not set up on this SmartHub")
    if not isinstance(d.get("body"), str) or not d["body"].strip() or len(d["body"]) > REPORT_MAX:
        raise ValueError("Report is empty or too long")
    with report_lock:
        r = load_reports()
        if len(r["waiting"]) >= 5:
            raise RuntimeError("5 reports are already waiting for internet")
        r["waiting"].append({"id": secrets.token_hex(8), "title": "SmartHub problem: %s" % serial(), "body": d["body"],
                             "made": time.strftime("%Y-%m-%d %H:%M")})
        save_reports(r)
    threading.Thread(target=send_reports, daemon=True).start()  # maybe there is internet right now


def send_reports():  # -> number sent. Stops at the first failure (no internet): the rest wait for the next try
    if not inbox_token() or not send_lock.acquire(blocking=False):
        return 0
    done = 0
    try:
        with report_lock:
            r = load_reports()
        for w in r["waiting"]:
            blob = encrypt(gzip.compress(json.dumps({"title": w["title"], "body": w["body"]}).encode()))
            try:
                gh(INBOX_API + "inbox/%s.cms" % w["id"], {"message": "report", "content": base64.b64encode(blob).decode()}, "PUT")
            except (OSError, ValueError):  # URLError/HTTPError are OSErrors
                break
            with report_lock:
                r2 = load_reports()
                r2["waiting"] = [x for x in r2["waiting"] if x["id"] != w["id"]]
                r2["sent"] = (r2["sent"] + [{"id": w["id"], "when": time.strftime("%Y-%m-%d %H:%M"), "url": None}])[-10:]
                save_reports(r2)
            print("Problem report sent to Cytron: %s" % w["id"], flush=True)
            done += 1
        for x in [x for x in r["sent"] if not x.get("url")]:  # Cytron's Action leaves done/<id>.json with the issue link
            try:
                d = json.loads(base64.b64decode(gh(INBOX_API + "done/%s.json" % x["id"])["content"]))
            except (OSError, ValueError, KeyError):
                continue
            with report_lock:
                r2 = load_reports()
                for y in r2["sent"]:
                    if y["id"] == x["id"]:
                        y.update(url=d["url"], number=d["number"])
                save_reports(r2)
        return done
    finally:
        send_lock.release()


def report_sender():  # background: retry waiting reports every minute, hotspot on or off
    while True:
        time.sleep(60)
        send_reports()


def report_log(lines, n=25):  # last n real events: the page's 10 s refreshes (successful GETs) would push errors out
    keep = [l for l in lines if not re.search(r'"GET [^"]*" (200|304) ', l)]  # saves (POST) and failed requests stay
    return [re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "x.x.x.x", l) for l in keep[-n:]]  # no IP addresses


def system():
    up = float(read("/proc/uptime", "0").split()[0] or 0)
    osr = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', read("/etc/os-release"), re.M))
    apps = [{"name": "Python", "version": sys.version.split()[0]}]
    apps += [{"name": n, "version": first_line(c)} for n, c in SOFTWARE]
    nr = glob.glob("/usr/lib/node_modules/node-red/package.json") + glob.glob("/usr/local/lib/node_modules/node-red/package.json")
    apps.append({"name": "Node-RED", "version": json.loads(read(nr[0], "{}")).get("version") if nr else None})
    try:
        pkgs = len(subprocess.run(["dpkg-query", "-f", ".\n", "-W"], capture_output=True, text=True, timeout=20).stdout.split())
    except (OSError, subprocess.TimeoutExpired):
        pkgs = None
    return {"serial": serial(), "time": time_info(), "os": osr.get("PRETTY_NAME", "unknown"), "kernel": os.uname().release if hasattr(os, "uname") else "",
            "image": read("/etc/rpi-issue").split("\n")[0], "uptime": "%dd %dh %dm" % (up // 86400, up % 86400 // 3600, up % 3600 // 60),
            "packages": pkgs, "hostname": read("/etc/hostname"), "hardware": hardware(), "software": apps}


def register(token):  # Cytron staff (installer --register): one file per SN, so units never clash and re-installs show as history
    y = system()
    if y["serial"] == "unknown":
        raise RuntimeError("No serial number found")
    rec = {"serial": y["serial"], "product": y["hardware"][0].get("code") or y["hardware"][0]["detail"],
           "eth0_mac": read("/sys/class/net/eth0/address"), "os": y["os"], "kernel": y["kernel"], "dashboard": VERSION,
           "recorded": time.strftime("%Y-%m-%dT%H:%M:%S%z")}  # nothing about the customer's network or settings
    h = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "User-Agent": "smarthub-installer"}
    url = UNITS_API + rec["serial"] + ".json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20) as r:
            sha = json.load(r)["sha"]  # already recorded: update it
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise RuntimeError({401: "GitHub token is wrong or expired", 403: "GitHub token has no access to Cytron-Industry/smarthub-units"}
                               .get(e.code, "GitHub error %d" % e.code))
        sha = None
    body = {"message": "%s %s %s" % (rec["serial"], rec["product"], VERSION),
            "content": base64.b64encode((json.dumps(rec, indent=2) + "\n").encode()).decode(), **({"sha": sha} if sha else {})}
    try:
        urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), h, method="PUT"), timeout=20).close()
    except urllib.error.HTTPError as e:
        raise RuntimeError("GitHub refused the record (%d) - token needs Contents: write on Cytron-Industry/smarthub-units" % e.code)
    try:  # Report a problem: the inbox token Cytron keeps in smarthub-units, so this unit can send reports privately
        with urllib.request.urlopen(urllib.request.Request(UNITS_API.replace("units/", "inbox-token.txt"), headers=h), timeout=20) as r:
            tok = base64.b64decode(json.load(r)["content"]).decode().strip()
        with open(os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(tok)
    except (OSError, ValueError, KeyError) as e:
        print("  [INFO] Report a problem stays on the public GitHub link: no inbox token (%s)" % e)
    return rec, "updated" if sha else "added"


# ---------- Web server ----------
ROUTES = {"/api/eth": set_eth, "/api/wifi": set_wifi, "/api/ap": set_ap, "/api/docker": set_docker, "/api/options": set_options,
          "/api/beaver": set_beaver, "/api/password": set_password, "/api/time": set_time, "/api/power": set_power,
          "/api/ap/off": lambda d: threading.Timer(1, ap_off).start(), "/api/report": queue_report}


MAX_BODY = 4096  # real requests are ~100 bytes


def request_problem(h, post, limit=MAX_BODY):  # h: request headers. Blocks other websites and DNS rebinding from using the dashboard
    host = h.get("Host") or ""
    if host.split(":")[0] != "192.168.4.1":
        return 403, "Open the dashboard at http://192.168.4.1"
    if not post:
        return None
    if h.get("Origin") not in (None, "http://" + host):
        return 403, "Request from another website blocked"
    if (h.get("Content-Type") or "").split(";")[0].strip() != "application/json":
        return 415, "JSON only"  # browsers can't send this cross-site without asking first, and we never say yes
    try:
        n = int(h.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if not 0 <= n <= limit:
        return 413, "Request too large"
    return None


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # hang up on clients that go silent, so stalled connections can't pile up
    def send(self, code, body, ctype="application/json", cookie=None):
        b = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if cookie:
            self.send_header("Set-Cookie", "sh=%s; Path=/; HttpOnly; SameSite=Strict" % cookie)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def allowed(self, post=False):  # only devices on the SmartHub AP (server binds 192.168.4.1 only; 2nd guard)
        if not self.client_address[0].startswith("192.168.4."):
            return self.send(403, {"error": "Connect to the SmartHub AP"})
        bad = request_problem(self.headers, post, REPORT_MAX * 2 if self.path == "/api/report" else MAX_BODY)  # JSON escaping can double it
        if bad:
            return self.send(bad[0], {"error": bad[1]})
        if needs_login(self.path, self.headers.get("Cookie")):
            return self.send(401, {"error": "Log in first"})
        return True

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == "/":
            self.send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/logo.webp":
            self.send(200, LOGO, "image/webp")
        elif self.path == "/api/status":
            self.send(200, status())
        elif self.path == "/api/scan":
            self.send(200, wifi_list() or scan_cache)
        elif self.path == "/api/system":
            self.send(200, system())
        elif self.path == "/api/internet":
            self.send(200, {"via": internet()})
        elif self.path == "/api/logs":
            self.send(200, {"log": logs()})
        elif self.path == "/api/report":
            self.send(200, report()) if settings["report"] else self.send(403, {"error": "Report a problem is turned off (Network tab, Safety options)"})
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.allowed(post=True):
            return
        fn = ROUTES.get(self.path)
        if not fn and self.path != "/api/login":
            return self.send(404, {"error": "not found"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if not isinstance(d, dict):
                raise ValueError("JSON object expected")
            if self.path == "/api/login":
                return self.send(200, {"ok": True}, cookie=login(d))
            fn(d)
            self.send(200, {"ok": True})
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            print("Failed %s: %s" % (self.path, e), flush=True)  # same text the user saw, so a problem report shows it
            self.send(400, {"error": str(e)})


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>SmartHub Dashboard</title>
<style>
:root{--bg:#eef2f6;--card:#fff;--ink:#16202c;--mute:#6b7684;--line:#e2e7ed;--blue:#0a84c6;--blue2:#e4f2fb;--green:#1f9d55;--green2:#e2f5e9;--red:#d03a2f;--red2:#fde6e4;--amber:#c27c0e;--amber2:#fff3d9}
@media(prefers-color-scheme:dark){:root{--bg:#0f141a;--card:#18202a;--ink:#e6edf3;--mute:#8d99a8;--line:#273241;--blue:#2ea0e0;--blue2:#11314a;--green:#3cc47a;--green2:#12331f;--red:#f0685d;--red2:#3a1816;--amber:#e3a43a;--amber2:#3a2b0e}}
*{box-sizing:border-box}
body{margin:0;font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:2}
.top{max-width:760px;margin:0 auto;padding:10px 16px 6px;display:flex;align-items:center;gap:12px}
.top img{height:36px;width:72px}
.top h1{font-size:16px;margin:0;flex:1;line-height:1.2}.top h1 small{display:block;font-weight:400;color:var(--mute);font-size:12px}
.pill{font-size:12px;font-weight:600;padding:4px 10px;border-radius:99px;background:var(--amber2);color:var(--amber);white-space:nowrap}
nav{max-width:760px;margin:0 auto;padding:4px 16px 10px;display:flex;gap:6px}
nav button{flex:1;padding:8px 4px;border:0;border-radius:8px;background:transparent;color:var(--mute);font:inherit;font-weight:600;cursor:pointer}
nav button.on{background:var(--blue2);color:var(--blue)}nav button:not(.on):hover{color:var(--ink)}
main{max-width:760px;margin:0 auto;padding:14px 16px 28px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:8px;margin-bottom:14px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:9px 10px;min-width:0;font:inherit;color:inherit;text-align:left;cursor:pointer;box-shadow:0 1px 2px #0000000a;transition:border-color .15s,transform .15s}.tile:hover{border-color:var(--blue);transform:translateY(-1px)}
.tile .k{font-size:11.5px;white-space:nowrap;overflow:hidden;color:var(--mute);display:flex;align-items:center;gap:6px}
.tile .v{font-size:14.5px;font-weight:700;margin-top:3px;line-height:1.25;overflow-wrap:anywhere}
.dot{width:8px;height:8px;border-radius:50%;background:var(--line);display:inline-block;flex:none}
.dot.g{background:var(--green)}.dot.r{background:var(--red)}.dot.a{background:var(--amber)}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin-bottom:12px;scroll-margin-top:110px;box-shadow:0 1px 3px #0000000d;break-inside:avoid}
.card h2{font-size:16px;margin:0 0 10px;display:flex;justify-content:space-between;align-items:center}
label{display:block;margin:10px 0 4px;font-size:13px;color:var(--mute)}
input,select{width:100%;padding:10px;font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px}
input:focus,select:focus,button:focus-visible{outline:2px solid var(--blue);outline-offset:1px}
.btn{width:100%;margin-top:12px;padding:11px;border:0;border-radius:8px;background:var(--blue);color:#fff;font:inherit;font-weight:600;cursor:pointer}
.btn.red{background:var(--red)}.btn.out{background:transparent;color:var(--red);border:1.5px solid var(--red);margin-top:22px}
.pw{position:relative}.pw input{padding-right:64px}.pw button{position:absolute;right:4px;top:50%;transform:translateY(-50%);border:0;background:none;color:var(--blue);font:inherit;font-size:13px;font-weight:600;cursor:pointer;padding:6px 8px}.btn.ghost{background:var(--blue2);color:var(--blue)}
.btn:hover{filter:brightness(1.08)}.btn:active{transform:translateY(1px)}
.btn.sm{width:auto;padding:6px 12px;margin:8px 6px 0 0;font-size:13px}
.seg{display:flex;background:var(--bg);border-radius:8px;padding:3px}
.seg button{flex:1;border:0;background:transparent;padding:8px;border-radius:6px;font:inherit;color:var(--mute);cursor:pointer}
.seg button.on{background:var(--card);color:var(--ink);font-weight:600;box-shadow:0 1px 2px #0003}
.kv{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid var(--line);font-size:14px;align-items:baseline}.kv:last-child{border:0}
.kv b{flex:0 0 44%;font-weight:600;display:flex;gap:7px;align-items:center}.kv span{flex:1;color:var(--mute);word-break:break-word}
.badge{font-size:11px;font-weight:700;padding:2px 8px;border-radius:99px;text-transform:uppercase;margin-left:6px}
.badge.g{background:var(--green2);color:var(--green)}.badge.r{background:var(--red2);color:var(--red)}.badge.n{background:var(--bg);color:var(--mute)}
.ctr{padding:10px 0;border-bottom:1px solid var(--line)}.ctr:last-child{border:0}.ctr .s{font-size:13px;color:var(--mute)}
.chk{display:flex;gap:10px;align-items:flex-start;color:var(--ink);font-size:14px;margin-top:14px;cursor:pointer}
.chk input{width:18px;height:18px;flex:none;margin:1px 0 0;accent-color:var(--blue)}
.note{font-size:12.5px;color:var(--mute);margin:10px 0 0}.note.warn{color:var(--amber);background:var(--amber2);padding:8px 10px;border-radius:8px}
#toast{position:fixed;left:50%;bottom:18px;transform:translate(-50%,30px);opacity:0;transition:.25s;background:var(--ink);color:var(--card);padding:10px 16px;border-radius:10px;font-size:14px;max-width:90%;z-index:3}
#toast.show{opacity:1;transform:translate(-50%,0)}#toast.err{background:var(--red);color:#fff}
footer{text-align:center;font-size:12px;color:var(--mute);padding:4px 16px 20px}
@media(min-width:1000px){.top,nav,main{max-width:1120px}[data-tab]{columns:2;column-gap:12px}.tiles{grid-template-columns:repeat(7,1fr)}}
a{color:var(--blue);font-weight:600}
[hidden]{display:none!important}
.locked nav,.locked main>:not(#login),body:not(.locked) #login{display:none!important}
pre.log{font-size:11.5px;max-height:320px;overflow:auto;background:var(--bg);padding:10px;border-radius:8px;white-space:pre-wrap;word-break:break-all}
textarea{width:100%;padding:10px;font:12.5px/1.4 ui-monospace,monospace;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px}
</style></head><body>
<header><div class="top"><img src="/logo.webp" alt="Cytron Technologies"><h1>SmartHub CM5<small>Network dashboard</small></h1><span class="pill" id="pill">Hotspot on</span></div>
<nav><button class="on" data-go="net">Network</button><button data-go="dev">Devices</button><button data-go="sys">System</button></nav></header>
<main>
<section class="card" id="login"><h2>Log in</h2><label for="lpw">Dashboard password</label><input id="lpw" type="password" autocomplete="current-password" onkeydown="if(event.key=='Enter')dologin()">
<button class="btn" onclick="dologin()">Log in</button><p class="note">Forgot it? Hold the USER button for 15 s (network reset): this removes the dashboard password.</p></section>
<div class="tiles" id="tiles"></div>

<div data-tab="net">
<section class="card"><h2>Connections</h2><div id="status">Loading...</div></section>
<section class="card" id="eth"><h2>Ethernet (eth0)</h2><div class="ipf"></div><button class="btn" onclick="send('eth')">Apply</button>
<p class="note">Changing Ethernet can change the SmartHub's IP address on your wired network.</p></section>
<section class="card" id="wifi"><h2>Connect to WiFi</h2><button class="btn ghost" onclick="scan()">Search WiFi</button>
<label>Network</label><select name="ssid"><option value="">Press Search WiFi first</option></select>
<label>Password (blank for open network)</label><input name="password" type="password" autocomplete="off">
<div class="ipf"></div><button class="btn" onclick="send('wifi')">Connect</button>
<p class="note">Connecting turns the hotspot off (one WiFi radio). If it fails, the hotspot comes back.</p></section>
<section class="card" id="ap"><h2>Hotspot</h2><label>Name (SSID)</label><input name="ssid">
<label>Password (8-63 characters)</label><input name="password" type="password" autocomplete="new-password">
<p class="note warn" id="defpw" hidden>Still the default password smarthub1, which is published online. Change it for devices in the field.</p>
<button class="btn" onclick="send('ap')">Save</button><button class="btn out" onclick="if(confirm('Turn off the hotspot? This page will close.'))post('ap/off',{})">Turn off hotspot</button>
<p class="note">Turning the hotspot off also closes this dashboard and frees its port for other software.</p></section>
<section class="card" id="opt"><h2>Safety options</h2>
<label for="autooff">Turn the hotspot off automatically</label><select id="autooff">
<option value="0">Never</option><option value="5">After 5 min with no one connected</option><option value="10">After 10 min with no one connected</option>
<option value="15">After 15 min with no one connected</option><option value="30">After 30 min with no one connected</option><option value="60">After 60 min with no one connected</option></select>
<label class="chk"><input type="checkbox" id="resetbtn"><span>Network reset button<br><small style="color:var(--mute)">Hold USER for 15 s: Ethernet and WiFi go back to DHCP, hotspot back to smarthub / smarthub1 and on, dashboard password removed (3 beeps)</small></span></label>
<label class="chk"><input type="checkbox" id="netshare"><span>Share internet with hotspot devices<br><small style="color:var(--mute)">Off: phones on the hotspot can open this dashboard but get no internet through the SmartHub. Changing it restarts the hotspot: rejoin it.</small></span></label>
<label class="chk"><input type="checkbox" id="reportok"><span>Report a problem (Cytron support)<br><small style="color:var(--mute)">Shows the Report a problem card in the System tab. Off: the card is hidden and no report can be made.</small></span></label>
<button class="btn" onclick="post('options',{auto_off:+$('#autooff').value,reset_button:$('#resetbtn').checked,share_internet:$('#netshare').checked,report:$('#reportok').checked})">Save options</button>
<p class="note">Auto-off frees the dashboard port even if someone forgets to turn the hotspot off. Hotspot devices can never log in to the SmartHub's terminal (SSH is blocked for them).</p></section>
<section class="card" id="password"><h2>Dashboard password</h2><p class="note" id="pwstate"></p>
<div id="pwcur"><label>Current password</label><input name="current" type="password" autocomplete="current-password"></div>
<label>New password (8-64 characters, blank = no password)</label><input name="new" type="password" autocomplete="new-password">
<button class="btn" onclick="send('password');$$('#password input').forEach(i=>i.value='')">Save password</button>
<p class="note">Forgot it? Hold USER for 15 s (network reset): this removes the password.</p></section>
</div>

<div data-tab="dev" hidden>
<section class="card"><h2>USB ports</h2><div id="usb">Loading...</div></section>
<section class="card"><h2>Docker</h2><div id="docker">Loading...</div></section>
<section class="card"><h2>Beaver IoT</h2><div id="beaver">Loading...</div></section>
</div>

<div data-tab="sys" hidden>
<section class="card"><h2>Hardware check <button class="btn ghost sm" style="margin:0" onclick="sysload()">Check again</button></h2><div id="hw">Loading...</div></section>
<section class="card"><h2>System</h2><div id="sys">Loading...</div>
<button class="btn ghost sm" onclick="power('reboot')">Restart</button><button class="btn red sm" onclick="power('poweroff')">Shut down</button></section>
<section class="card" id="time"><h2>Date and time</h2><div id="tm">Loading...</div>
<button class="btn ghost" onclick="post('time',{epoch:Math.floor(Date.now()/1000),tz:Intl.DateTimeFormat().resolvedOptions().timeZone})">Use this phone's time and time zone</button>
<p class="note">With internet the SmartHub keeps its own clock right; then only the time zone changes.</p></section>
<section class="card" id="report"><h2>Report a problem</h2>
<p class="note">Makes a report for Cytron support on GitHub: serial number, product, versions, hardware check and the last log lines. No passwords or IP addresses.</p>
<div id="repst"></div><button class="btn ghost" onclick="mkreport()">Make report</button><div id="rep" hidden><label for="rept">Write what went wrong at the top</label><textarea id="rept" rows="12"></textarea>
<button class="btn" id="repsend" onclick="sendreport()">Open GitHub to send it</button><button class="btn ghost" onclick="$('#rept').select();document.execCommand('copy');toast('Copied')">Copy text</button>
<p class="note warn" id="repnote">GitHub issues are public: check the text first. GitHub needs internet on your phone: if it doesn't open, turn off WiFi (use mobile data) and press it again.</p></div></section>
<section class="card"><h2>Log <button class="btn ghost sm" style="margin:0" onclick="showlog()">Show</button></h2><pre class="log" id="log" hidden></pre></section>
<section class="card"><h2>Software</h2><div id="sw">Loading...</div></section>
</div>
</main>
<footer>SmartHub Network Dashboard V2.0-beta</footer>
<div id="toast" role="status"></div>
<script>
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
let S={},Y=null,tt,optset=0,net,netbusy=0;  // net: undefined = checking, null = no internet, else interface
$$('nav button').forEach(b=>b.onclick=()=>{$$('nav button').forEach(x=>x.classList.toggle('on',x==b));
  $$('[data-tab]').forEach(t=>t.hidden=t.dataset.tab!=b.dataset.go);history.replaceState(null,'','#'+b.dataset.go)});
($$('nav button').find(b=>'#'+b.dataset.go==location.hash)||{click(){}}).click();  // keep tab on refresh
$$('input[type=password]').forEach(i=>{const w=el('div','pw'),b=el('button',null,'Show');b.type='button';  // typos on a phone lock people out
  b.onclick=()=>{const s=i.type=='password';i.type=s?'text':'password';b.textContent=s?'Hide':'Show'};i.replaceWith(w);w.append(i,b)});
$$('.ipf').forEach(e=>{e.innerHTML=`<label>IP address</label><div class="seg"><button type="button" class="on" data-m="dhcp">Dynamic (DHCP)</button>
<button type="button" data-m="static">Static</button></div><input type="hidden" name="mode" value="dhcp">
<div class="static" hidden><label>IP address / prefix</label><input name="ip" placeholder="192.168.1.50/24">
<label>Gateway</label><input name="gateway" placeholder="192.168.1.1"><label>DNS</label><input name="dns" placeholder="8.8.8.8, 1.1.1.1"></div>`;
  e.querySelectorAll('.seg button').forEach(b=>b.onclick=()=>{e.querySelectorAll('.seg button').forEach(x=>x.classList.toggle('on',x==b));
    e.querySelector('[name=mode]').value=b.dataset.m;e.querySelector('.static').hidden=b.dataset.m!='static'})});
function toast(t,err){const m=$('#toast');m.textContent=t;m.className='show'+(err?' err':'');clearTimeout(tt);tt=setTimeout(()=>m.className='',4000)}
async function api(p,o){const r=await fetch('/api/'+p,o);if(r.status==401){document.body.classList.add('locked');throw 0}return r}  // 401 = password set: show Log in
async function post(path,data){
  try{const r=await api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const j=await r.json();
    if(r.ok){toast('Saved \u2713');setTimeout(load,2000)}else toast(j.error,1)}
  catch(e){if(e!==0)toast('Connection lost - SmartHub is switching network',1)}}
async function dologin(){try{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:$('#lpw').value})});
  if(!r.ok)return toast((await r.json()).error,1);$('#lpw').value='';document.body.classList.remove('locked');load();sysload()}catch(e){toast('Connection lost',1)}}
function power(a){if(confirm(a=='reboot'?'Restart the SmartHub? The hotspot goes off: hold USER 5 s to turn it on again.':'Shut down the SmartHub? To start it again, unplug the power and plug it back in.'))post('power',{action:a})}
let RP;async function mkreport(){toast('Making report...');try{RP=await (await api('report')).json()}catch(e){return}$('#rept').value=RP.body;$('#rep').hidden=false;toast('Report ready');
  if(RP.private){$('#repsend').textContent='Send to Cytron support';$('#repnote').textContent='Goes privately to Cytron support, encrypted (not public). No internet? The SmartHub keeps it and sends it by itself when it has internet.'}}
async function sendreport(){let b=$('#rept').value;
  if(RP.private){try{const r=await api('report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({body:b.slice(0,20000)})});
    if(!r.ok)return toast((await r.json()).error,1)}catch(e){return toast('Connection lost',1)}
    $('#rep').hidden=true;toast('Saved: the SmartHub sends it to Cytron now, or as soon as it has internet');load();return}
  while(b.length>200&&encodeURIComponent(b).length>6500)b=b.slice(0,-200);  // GitHub refuses very long links
  window.open(RP.url+'?title='+encodeURIComponent(RP.title)+'&body='+encodeURIComponent(b),'_blank')}
async function showlog(){try{$('#log').textContent=(await (await api('logs')).json()).log}catch(e){return}$('#log').hidden=false;$('#log').scrollTop=1e9}
function send(id){const d={};$$('#'+id+' [name]').forEach(e=>d[e.name]=e.value);post(id,d)}
async function scan(){toast('Searching...');
  try{const l=await (await api('scan')).json();
    $('#wifi [name=ssid]').replaceChildren(...l.map(w=>new Option(w.ssid+'  ('+w.signal+'%, '+(w.security||'open')+')',w.ssid)));
    toast(l.length+' networks found')}catch(e){toast('Search failed - try again',1)}}
function kv(k,v,dot,muted){const r=el('div','kv'),b=el('b');if(dot!==undefined)b.append(el('i','dot '+dot));b.append(k);
  r.append(b,el('span',muted?'':null,v));if(muted)r.lastChild.style.opacity=.6;return r}
function tile(k,v,dot,go){const t=el('button','tile'),h=el('div','k');t.type='button';h.append(el('i','dot '+(dot||'')),k);t.append(h,el('div','v',v));
  t.onclick=()=>{$('nav [data-go='+go[0]+']').click();$(go[1]).closest('section').scrollIntoView({behavior:'smooth'})};return t}  // tap = open its card
const ip=x=>(x&&x.ip||'').split(' | ')[0].split('/')[0];
const ccls=c=>c.state=='running'?'g':(c.state=='created'||/Exited \\(0\\)/.test(c.status))?'n':'r';
function tiles(){const dv=n=>(S.devices||[]).find(x=>x.device==n)||{},e=dv('eth0'),w=dv('wlan0'),cs=S.containers||[];
  const run=cs.filter(c=>c.state=='running').length,bad=cs.filter(c=>ccls(c)=='r').length,hot=w.connection=='smarthub-ap';
  const t=Y&&Y.hardware.find(h=>h.name=='CPU temperature'),bad1=Y&&Y.hardware.filter(h=>h.ok===false),iss=bad1&&bad1.length;
  $('#tiles').replaceChildren(
    tile('Ethernet',ip(e)||(e.state?'no cable':'not found'),ip(e)?'g':'r',['net','#eth']),
    tile('Internet',net===undefined?'checking...':net?'yes · '+(net=='eth0'?'LAN port':net):'none',net?'g':net===null?'r':'',['dev','#beaver']),
    tile('WiFi',hot?'Hotspot':ip(w)||w.state||'off',hot?'a':ip(w)?'g':'',['net','#wifi']),
    tile('USB devices',String((S.usb||[]).length),(S.usb||[]).length?'g':'',['dev','#usb']),
    tile('Docker',S.docker_error?'not available':run+' of '+cs.length+' running',S.docker_error?'':bad?'r':'g',['dev','#docker']),
    tile('CPU temp',t?t.detail:'...',t?(t.ok?'g':'r'):'',['sys','#hw']),
    tile('Hardware',Y?(iss==1?bad1[0].name:iss?iss+' issues':'All OK'):'...',Y?(iss?'r':'g'):'',['sys','#hw']))}  // 1 issue: say which
async function load(){try{S=await (await api('status')).json()}catch(e){return}
  $('#status').replaceChildren(...S.devices.map(d=>kv(d.device,d.state+(d.connection?' · '+d.connection:'')+(ip(d)?' · '+ip(d):''),
    d.state=='connected'?'g':'r')));
  $('#pill').textContent='Hotspot on · '+S.ap_ssid;
  if(!$('#ap [name=ssid]').value)$('#ap [name=ssid]').value=S.ap_ssid;
  $('#defpw').hidden=!S.ap_default_pw;$('#report').hidden=!!S.options&&S.options.report===false;const pw=S.options&&S.options.pw_set;$('#pwcur').hidden=!pw;
  $('#pwstate').textContent=pw?'Password on: people on the hotspot must log in.':'No password: anyone who joins the hotspot can open this dashboard and change the network.';$('#pwstate').classList.toggle('warn',!pw);
  if(S.options&&!optset){optset=1;$('#autooff').value=S.options.auto_off;$('#resetbtn').checked=S.options.reset_button;$('#netshare').checked=S.options.share_internet;$('#reportok').checked=S.options.report}
  $('#docker').replaceChildren(...(S.docker_error?[el('p','note',S.docker_error)]:S.containers.length?S.containers.map(crow):[el('p','note','No containers')]));
  const p3=['USB 3.0 port 1','USB 3.0 port 2'],u=S.usb,us=d=>d.name+(d.maker?' ('+d.maker+')':'')+' · '+d.speed;
  const rows=[];for(const p of p3){const ds=u.filter(d=>d.port==p);rows.push(...(ds.length?ds.map(d=>kv(p,us(d),'g')):[kv(p,'empty','',1)]))}
  const u2=u.filter(d=>!p3.includes(d.port));rows.push(...(u2.length?u2.map(d=>kv(d.port,us(d),'g')):[kv('USB 2.0 ports','empty','',1)]));
  $('#usb').replaceChildren(...rows);const R=S.reports;if(R)$('#repst').replaceChildren(...(R.waiting?[el('p','note warn',R.waiting+' report'+(R.waiting>1?'s':'')+' waiting for internet: the SmartHub sends by itself when it has internet.')]:[]),
    ...R.sent.slice().reverse().map(x=>{if(!x.url)return kv('Sent '+x.when,'Cytron is filing it...','g');const r=kv('Sent '+x.when,'','g'),a=el('a',null,'Report #'+x.number);a.href=x.url;a.target='_blank';r.lastChild.append(a);return r}));tiles();bvr();netload()}
async function netload(){if(netbusy)return;netbusy=1;  // the check can take seconds when there is no internet
  try{net=(await (await api('internet')).json()).via}catch(e){}netbusy=0;tiles();bvr()}
function bvr(){const b=S.beaver,x=$('#beaver');if(!b)return;
  if(S.docker_error)return x.replaceChildren(el('p','note','Beaver IoT runs in Docker. '+S.docker_error));
  if(b.installed){const a=ip((S.devices||[]).find(d=>d.device=='eth0'));
    const h=a||'<SmartHub LAN IP>';return x.replaceChildren(kv('Web page','http://'+h+(b.port==80?'':':'+b.port),'g'),kv('MQTT broker',h+':1883','g'),
      el('p','note','Use these from your office or factory network (Ethernet). Beaver IoT and MQTT are blocked on the hotspot address 192.168.4.1.'))}
  if(b.busy)return x.replaceChildren(el('p',null,b.msg+' Keep the SmartHub powered on.'));
  const r=[];if(b.msg)r.push(kv('Last try',b.msg,'r'));r.push(el('p',null,'Beaver IoT is not installed.'));
  if(net){r.push(el('p',null,'The SmartHub has internet. Download and install Beaver IoT now?'));
    const k=el('button','btn','Yes, download and install');k.onclick=()=>post('beaver',{source:'internet'});r.push(k)}
  else r.push(el('p','note',net===undefined?'Checking internet...':'No internet: plug a LAN cable with internet into the Ethernet port, or install from a USB pendrive.'));
  const u=el('button','btn ghost','Install from USB pendrive');u.onclick=()=>post('beaver',{source:'usb'});
  r.push(u,el('p','note','USB pendrive: download beaver-iot.tar.gz from the SmartHub dashboard GitHub page (Releases), copy it to the top folder of the pendrive and plug it into any USB port.'));
  x.replaceChildren(...r)}
function crow(c){const r=el('div','ctr'),k=ccls(c),h=el('div');
  h.append(el('b',null,c.name),el('span','badge '+k,k=='r'?'error':c.state));r.append(h,el('div','s',c.status));
  for(const a of c.state=='running'?['restart','stop']:['start','restart']){
    const b=el('button','btn sm'+(a=='stop'?' red':' ghost'),a[0].toUpperCase()+a.slice(1));b.onclick=()=>dock(c.name,a);r.append(b)}
  return r}
async function dock(name,action){if(action=='stop'&&!confirm('Stop '+name+'?'))return;toast(action+' '+name+'... please wait');await post('docker',{name,action})}
async function sysload(){$('#hw').textContent='Checking...';
  try{Y=await (await api('system')).json()}catch(e){return}
  const pr=Y.hardware.find(h=>h.code);if(pr)$('.top h1 small').textContent=pr.code+' · Network dashboard';  // e.g. IRIV-SH5-W432
  $('#hw').replaceChildren(...Y.hardware.map(h=>kv(h.name,h.detail,h.ok===true?'g':h.ok===false?'r':'',h.ok===null)));
  const T=Y.time;$('#tm').replaceChildren(kv('SmartHub time',T.now),kv('Time zone',T.tz),kv('Internet time',T.ntp?'yes, synced':'no',T.ntp?'g':'a'),kv('RTC clock',T.rtc));
  $('#sys').replaceChildren(kv('Serial number',Y.serial),kv('OS',Y.os),kv('Kernel',Y.kernel),kv('OS image',Y.image||'unknown'),kv('Hostname',Y.hostname),
    kv('Uptime',Y.uptime),kv('Packages installed',String(Y.packages??'unknown')));
  $('#sw').replaceChildren(...Y.software.map(a=>kv(a.name,a.version||'not installed',a.version?'g':'',!a.version)));tiles()}
load();sysload();setInterval(()=>{if(!document.hidden)load()},10000);  // no polling while the tab is in the background
</script></body></html>"""


def selftest():
    assert ipv4_args({"mode": "dhcp"}) == ["ipv4.method", "auto"]
    assert fw_rules()[0][-1] == "%d,53" % PORT and all(r[1:3] == ["-i", "wlan0"] for r in fw_rules())
    assert ipv4_args({"mode": "static", "ip": "192.168.1.50", "gateway": "192.168.1.1", "dns": "8.8.8.8, 1.1.1.1"}) == \
        ["ipv4.method", "manual", "ipv4.addresses", "192.168.1.50/24", "ipv4.gateway", "192.168.1.1", "ipv4.dns", "8.8.8.8,1.1.1.1"]
    for bad in ("999.1.1.1", "abc", "1.2.3.4/40", ""):
        try:
            ipv4_args({"mode": "static", "ip": bad})
            raise AssertionError(bad)
        except ValueError:
            pass
    assert fields(r"my\:net:80:WPA2") == ["my:net", "80", "WPA2"]
    class FakeLine:  # scripted button: [(seconds until edge, new level)], 0 = pressed
        def __init__(self, script):
            self.v, self.script = 1, list(script)
        def get_value(self):
            return self.v
        def event_read_multiple(self):
            pass
        def event_wait(self, sec, nsec):
            if not self.script:
                raise EOFError  # script finished: stop the loop
            delay, v = self.script[0]
            if delay > sec + nsec / 1e9:
                self.script[0] = (delay - sec - nsec / 1e9, v)
                time.sleep(sec + nsec / 1e9)
                return False
            time.sleep(delay)
            self.v = v
            self.script.pop(0)
            return True

    for script, want in (([(0, 0), (.05, 1)], 0),                          # short press: ignored
                         ([(0, 0), (.3, 1)], 1),                           # held past 0.2 s: toggles once
                         ([(0, 0), (.01, 1), (.01, 0), (.3, 1)], 1),       # bounce, then hold
                         ([(0, 0), (.3, 1), (.05, 0), (.3, 1)], 2)):       # two holds: toggles twice
        calls = []
        try:
            button_loop(lambda: calls.append(1), hold=.2, line=FakeLine(script))
        except EOFError:
            pass
        assert len(calls) == want, (script, calls)
    for script, want in (([(0, 0), (.3, 1)], ["hold"]),                     # 5 s style hold: toggle only
                         ([(0, 0), (.6, 1)], ["hold", "long"])):            # held past 15 s style: toggle, then reset
        calls = []
        try:
            button_loop(lambda: calls.append("hold"), hold=.2, line=FakeLine(script),
                        on_long=lambda: calls.append("long"), long=.5)
        except EOFError:
            pass
        assert calls == want, (script, calls)
    assert idle_tick(None, 0, 100, 15) == (100, False)          # hotspot just became empty: start the clock
    assert idle_tick(100, 0, 100 + 899, 15) == (100, False)
    assert idle_tick(100, 0, 100 + 900, 15) == (100, True)      # empty for 15 min: off
    assert idle_tick(100, 1, 2000, 15) == (None, False)         # someone joined: clock resets
    assert idle_tick(100, None, 2000, 15) == (None, False)      # iw missing: never turn off blindly
    assert idle_tick(100, 0, 2000, 0) == (None, False)          # auto-off disabled
    for bad in ({"auto_off": 7, "reset_button": True, "share_internet": False},
                {"auto_off": 15, "reset_button": "yes", "share_internet": False},
                {"auto_off": True, "reset_button": True, "share_internet": False},
                {"auto_off": 15, "reset_button": True}, {},
                {"auto_off": 15, "reset_button": True, "share_internet": False, "report": "off"}):
        try:
            set_options(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert usb_port("3-1", "/sys/devices/platform/axi/1000120000.pcie/1f00300000.usb/xhci-hcd.1/usb3/3-1") == "USB 3.0 port 2"
    assert usb_port("1-1.4", "/sys/devices/x/xhci-hcd.0/usb1/1-1/1-1.4") == "USB 3.0 port 1"  # behind an external hub
    assert usb_port("5-1.3", "/sys/devices/platform/axi/1000480000.usb/usb5/5-1/5-1.3") == "USB 2.0 / mini PCIe (hub port 3)"
    import tempfile
    with tempfile.TemporaryDirectory() as root:  # fake /sys/bus/usb/devices
        for name, attrs in {"usb5": {"idVendor": "1d6b"}, "5-1": {"idVendor": "1a86", "idProduct": "8091", "bDeviceClass": "09"},
                            "5-1.3": {"idVendor": "0781", "idProduct": "5567", "product": "Cruzer", "manufacturer": "SanDisk",
                                      "speed": "480", "bDeviceClass": "00"}, "5-1.3:1.0": {}}.items():
            if ":" in name and os.name == "nt":
                continue  # Windows file names can't contain ':' (interface entries only exist on Linux anyway)
            os.mkdir(os.path.join(root, name))
            for k, v in attrs.items():
                with open(os.path.join(root, name, k), "w") as f:
                    f.write(v + "\n")
        assert usb_devices(root) == [{"port": "USB 2.0 / mini PCIe (hub port 3)", "name": "Cruzer", "maker": "SanDisk",
                                      "id": "0781:5567", "speed": "480 Mb/s"}], usb_devices(root)
        assert usb_has("1a86:8091", root) and not usb_has("dead:beef", root)
    for bad in ({"action": "rm", "name": "x"}, {"action": "exec"}):  # only start/stop/restart reach docker
        try:
            set_docker(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert product(3.8, 31.3, True) == ("IRIV-SH5-W432", "IRIV SmartHub CM5 Wireless 4GB RAM 32GB eMMC")
    assert product(15.8, 62.5, True)[0] == "IRIV-SH5-W1664" and product(7.9, 62.5, True)[0] == "IRIV-SH5-W864"
    assert product(1.9, 15.6, True)[0] == "IRIV-SH5-W216"
    assert product(8, 31.3, True)[0] is None and product(4, 31.3, False)[0] is None and product(0, 31.3, True)[0] is None
    tree = {"blockdevices": [{"name": "/dev/mmcblk0", "tran": None, "children": [{"name": "/dev/mmcblk0p2", "fstype": "ext4", "mountpoint": "/"}]},
                             {"name": "/dev/sda", "tran": "usb", "children": [{"name": "/dev/sda1", "fstype": "vfat", "mountpoint": None}]},
                             {"name": "/dev/sdb", "tran": "usb", "fstype": "exfat", "mountpoint": "/media/x"}]}  # no partition table
    assert usb_partitions(tree) == [("/dev/sda1", None), ("/dev/sdb", "/media/x")], usb_partitions(tree)
    with tempfile.TemporaryDirectory() as root:
        assert find_beaver_file(root) is None
        os.mkdir(os.path.join(root, "images"))
        for f in ("notes.txt", "Beaver-IoT.tar.txt", os.path.join("images", "beaver-iot-arm64.TAR.GZ")):
            open(os.path.join(root, f), "w").close()
        assert find_beaver_file(root) == os.path.join(root, "images", "beaver-iot-arm64.TAR.GZ")
    assert beaver_installed([{"name": "my-beaver", "image": "milesight/beaver-iot:latest"}]) and \
        beaver_installed([{"name": "beaver-iot"}]) and not beaver_installed([{"name": "nginx", "image": "nginx"}]) and         not beaver_installed([{"name": "beaver-iot", "state": "created", "image": BEAVER_IMAGE}])  # failed start
    for bad in ({"source": "ftp"}, {}):
        try:
            set_beaver(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    ok = {"Host": "192.168.4.1:8080", "Origin": "http://192.168.4.1:8080", "Content-Type": "application/json",
          "Content-Length": "60"}
    assert request_problem(ok, True) is None and request_problem({"Host": "192.168.4.1"}, False) is None
    for change, code in (({"Host": "evil.example:8080"}, 403),           # DNS rebinding
                         ({"Origin": "http://evil.example"}, 403),      # other website (CSRF)
                         ({"Content-Type": "text/plain"}, 415),         # cross-site "simple" request
                         ({"Content-Length": "99999999"}, 413), ({"Content-Length": "x"}, 413)):
        assert request_problem({**ok, **change}, True)[0] == code, change
    saved = settings["pw_hash"]
    try:  # dashboard password: hash check and which requests need a login cookie
        assert not needs_login("/api/status", None)                  # no password set: open
        settings["pw_hash"] = pw_hash("secret123")
        assert pw_ok("secret123") and not pw_ok("secret124") and not pw_ok("")
        assert pw_hash("secret123") != settings["pw_hash"]          # random salt
        assert needs_login("/api/status", None) and needs_login("/api/eth", "sh=" + "0" * 32)
        assert not needs_login("/", None) and not needs_login("/api/login", None)
        t = secrets.token_hex(16)
        sessions.add(t)
        assert not needs_login("/api/status", "a=1; sh=" + t) and needs_login("/api/status", "sh=" + t + "x")
        sessions.discard(t)
        for bad in ({"current": "wrong", "new": "whatever1"}, {"current": 5}):  # refused before anything is saved
            try:
                set_password(bad)
                raise AssertionError(bad)
            except ValueError:
                pass
    finally:
        settings["pw_hash"] = saved
    try:
        set_password({"current": "", "new": "short"})
        raise AssertionError("short password")
    except ValueError:
        pass
    for bad in ({"tz": "../../etc/passwd", "epoch": 1800000000}, {"tz": "Asia/Kuala_Lumpur", "epoch": "now"},
                {"tz": "Asia/Kuala_Lumpur", "epoch": 5}, {"epoch": 1800000000}):
        try:
            set_time(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    for bad in ({"action": "halt"}, {}):
        try:
            set_power(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    lg = ['x python3[1]: AP toggle failed: no wlan0', 'x python3[1]: 192.168.4.5 - - [d] "GET /api/status HTTP/1.1" 200 -',
          'x python3[1]: 192.168.4.5 - - [d] "POST /api/wifi HTTP/1.1" 400 -', 'x python3[1]: 10.0.0.9 - - [d] "GET /api/x HTTP/1.1" 404 -']
    assert report_log(lg) == [lg[0], lg[2].replace("192.168.4.5", "x.x.x.x"), lg[3].replace("10.0.0.9", "x.x.x.x")]
    assert len(report_log(lg * 20)) == 25
    # register(): new SN -> PUT without sha; known SN -> PUT with its sha (update, keeps history)
    real_open, real_system, sent = urllib.request.urlopen, system, []
    def fake_open(req, timeout=0):
        if req.get_method() == "PUT":
            sent.append(json.loads(req.data))
            return io.BytesIO(b"{}")
        if known:
            return io.BytesIO(b'{"sha": "abc"}')
        raise urllib.error.HTTPError(req.full_url, 404, "", {}, None)
    import io
    globals()["system"] = lambda: {"serial": "33fd91f524ba6cb0", "os": "Debian 13", "kernel": "6.18",
                                   "hardware": [{"name": "Product", "detail": "x", "code": "IRIV-SH5-W216"}]}
    urllib.request.urlopen = fake_open
    try:
        for known in (False, True):
            rec, how = register("t")
            assert how == ("updated" if known else "added") and ("sha" in sent[-1]) == known
            assert json.loads(base64.b64decode(sent[-1]["content"]))["product"] == "IRIV-SH5-W216"
    finally:
        urllib.request.urlopen, globals()["system"] = real_open, real_system
    # report queue: kept while there is no internet, encrypted into the inbox once there is, then the issue link comes back
    real = REPORTS_FILE, TOKEN_FILE, serial, settings["report"]
    tmp = tempfile.mkdtemp()
    globals().update(REPORTS_FILE=os.path.join(tmp, "r.json"), TOKEN_FILE=os.path.join(tmp, "t"), serial=lambda: "abc")
    settings["report"] = True
    try:
        try:
            queue_report({"body": "a"})
            raise AssertionError("no token: not set up")
        except RuntimeError:
            pass
        with open(TOKEN_FILE, "w") as f:
            f.write("tok\n")
        with send_lock:  # the sender thread queue_report starts gives up at once
            queue_report({"body": "secret text 1"})
            queue_report({"body": "secret text 2"})
            for bad in ({"body": ""}, {"body": "x" * (REPORT_MAX + 1)}, {}):
                try:
                    queue_report(bad)
                    raise AssertionError(bad)
                except ValueError:
                    pass
        def offline(req, timeout=0):
            raise urllib.error.URLError("no internet")
        urllib.request.urlopen = offline
        assert send_reports() == 0 and len(load_reports()["waiting"]) == 2
        puts = []
        def online(req, timeout=0):
            assert req.get_header("Authorization") == "Bearer tok"
            if req.get_method() == "PUT":
                puts.append((req.full_url, base64.b64decode(json.loads(req.data)["content"])))
                return io.BytesIO(b"{}")
            if done:
                return io.BytesIO(json.dumps({"content": base64.b64encode(b'{"number": 7, "url": "https://github.com/x/7"}').decode()}).encode())
            raise urllib.error.HTTPError(req.full_url, 404, "", {}, None)
        urllib.request.urlopen, done = online, False
        assert send_reports() == 2 and load_reports()["waiting"] == []
        assert all("/smarthub-inbox/contents/inbox/" in u and b[0] == 0x30 and b"secret" not in b for u, b in puts)  # DER, not readable
        assert [x["url"] for x in load_reports()["sent"]] == [None, None]
        done = True
        send_reports()
        assert [x["url"] for x in load_reports()["sent"]] == ["https://github.com/x/7"] * 2
    finally:
        urllib.request.urlopen = real_open
        globals().update(REPORTS_FILE=real[0], TOKEN_FILE=real[1], serial=real[2])
        settings["report"] = real[3]
    print("selftest ok")


def main():
    global buzzer
    from gpiozero import LED, Buzzer
    buzzer = Buzzer(19)                    # active buzzer, beeps when high
    try:
        apply_internet()  # match the saved internet-sharing option (fresh install: no internet for hotspot devices)
    except OSError as e:
        print("Could not apply internet sharing option:", e, flush=True)
    threading.Thread(target=button_loop, args=(toggle,), kwargs={"on_long": net_reset},  # USER pulls GPIO4 to GND
                     daemon=True).start()
    threading.Thread(target=report_sender, daemon=True).start()
    print("SmartHub AP dashboard running - hold USER button 5 s to toggle AP", flush=True)
    ap_watch(LED(20))  # LED0 flashes + dashboard port open only while the AP is on


if __name__ == "__main__":
    if sys.argv[1:] == ["register"]:  # token from the installer, never saved
        try:
            r, how = register(os.environ.get("SMARTHUB_GH_TOKEN", ""))
            print("  [OK]   Recorded for Cytron (%s): %s %s" % (how, r["serial"], r["product"]))
        except (RuntimeError, OSError) as e:
            sys.exit("  [INFO] Not recorded: %s" % e)
    else:
        selftest() if sys.argv[1:] == ["test"] else main()
