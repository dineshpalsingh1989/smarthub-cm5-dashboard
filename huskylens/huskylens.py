#!/usr/bin/env python3
"""HuskyLens (DFRobot SEN0305, V1) dashboard for the IRIV SmartHub CM5, over the HuskyLens USB port.

Run:        python3 huskylens.py            then open http://<SmartHub LAN IP>:8090
Self-test:  python3 huskylens.py test
Port/serial device: HUSKYLENS_WEB_PORT (default 8090), HUSKYLENS_DEV (default: the CP210x USB serial).
Settings file: HUSKYLENS_CONF (default huskylens.json next to this file): MQTT, rules, ID names.
The user needs the dialout group (and video, for a USB webcam): pi has both. Python standard library only;
the webcam view also needs ffmpeg.

USB facts (found on a real unit): the CP2102N runs the HuskyLens protocol at 3,000,000 baud, and DTR/RTS must
stay low; Linux raises them when the port opens, which holds the HuskyLens in reset and it never answers.
Anyone on the LAN who can open the page can control the camera: keep it on trusted networks.
"""
import collections, csv, fcntl, glob, io, json, os, re, select, shutil, socket, struct, subprocess, sys, termios, threading, time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_PORT = int(os.environ.get("HUSKYLENS_WEB_PORT", 8090))
CONF = os.environ.get("HUSKYLENS_CONF") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "huskylens.json")
BAUD = termios.B3000000
ALGORITHMS = ["Face recognition", "Object tracking", "Object recognition", "Line tracking", "Color recognition",
              "Tag recognition", "Object classification", "QR code (newer firmware)", "Barcode (newer firmware)"]
REQUEST, KNOCK, ALGORITHM, NAME, PHOTO, SAVE_MODEL, LOAD_MODEL, TEXT, CLEAR_TEXT, LEARN, FORGET, SCREENSHOT, IS_PRO = (
    0x20, 0x2C, 0x2D, 0x2F, 0x30, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x39, 0x3B)
INFO, BLOCK, ARROW, OK, BUSY, NEED_PRO = 0x29, 0x2A, 0x2B, 0x2E, 0x3D, 0x3E


# ---------- protocol: 0x55 0xAA 0x11 len cmd data checksum(low byte of the sum) ----------
def frame(cmd, data=b""):
    f = bytes([0x55, 0xAA, 0x11, len(data), cmd]) + data
    return f + bytes([sum(f) & 0xFF])


def parse(buf):  # -> ([(cmd, data)], unused bytes); skips noise and bad checksums
    out = []
    while True:
        i = buf.find(b"\x55\xaa\x11")
        if i < 0:
            return out, buf[-2:]
        buf = buf[i:]
        if len(buf) < 6 or len(buf) < 6 + buf[3]:
            return out, buf
        n = buf[3]
        if sum(buf[:5 + n]) & 0xFF == buf[5 + n]:
            out.append((buf[4], buf[5:5 + n]))
            buf = buf[6 + n:]
        else:
            buf = buf[1:]


def u16s(data):
    return struct.unpack("<%dH" % (len(data) // 2), data)


def results(frames):  # REQUEST answer -> info + blocks + arrows
    info, blocks, arrows = None, [], []
    for cmd, d in frames:
        if cmd == INFO and len(d) >= 6:
            count, learned, fr = u16s(d[:6])
            info = {"count": count, "learned": learned, "frame": fr}
        elif cmd == BLOCK and len(d) == 10:
            x, y, w, h, i = u16s(d)
            blocks.append({"x": x, "y": y, "w": w, "h": h, "id": i})
        elif cmd == ARROW and len(d) == 10:
            x1, y1, x2, y2, i = u16s(d)
            arrows.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "id": i})
    return info, blocks, arrows


def text_data(x, y, s):  # custom text: len, x flag, x, y, ascii (x over 254: flag 0xFF and x % 255, as the protocol says)
    b = s.encode("ascii")
    return bytes([len(b), 0xFF if x >= 255 else 0, x % 255 if x >= 255 else x, y]) + b


def name_data(i, s):  # custom name: id, len+1, ascii, 0
    b = s.encode("ascii")
    return bytes([i, len(b) + 1]) + b + b"\x00"


# ---------- USB serial ----------
class Lens:
    def __init__(self):
        self.fd, self.buf, self.lock, self.error = None, b"", threading.Lock(), ""

    def device(self):
        return os.environ.get("HUSKYLENS_DEV") or next(iter(glob.glob("/dev/serial/by-id/*CP210*")), "/dev/ttyUSB0")

    def open(self):
        fd = os.open(self.device(), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        a = termios.tcgetattr(fd)
        a[0] = a[1] = a[3] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL  # no HUPCL: closing must not reset it either
        a[4] = a[5] = BAUD
        termios.tcsetattr(fd, termios.TCSANOW, a)
        fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("I", termios.TIOCM_DTR | termios.TIOCM_RTS))  # see top of file
        time.sleep(3)  # opening still pulses DTR for a moment, which restarts the HuskyLens: let it boot
        termios.tcflush(fd, termios.TCIOFLUSH)
        self.fd, self.buf = fd, b""

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
        self.fd = None

    def ask(self, cmd, data=b"", wait=0.6):  # -> frames of the answer; a REQUEST waits for all its objects
        with self.lock:
            try:
                if self.fd is None:
                    self.open()
                os.write(self.fd, frame(cmd, data))
                got, end = [], time.time() + wait
                while time.time() < end:
                    if select.select([self.fd], [], [], 0.05)[0]:
                        f, self.buf = parse(self.buf + os.read(self.fd, 4096))
                        got += f
                    if cmd == REQUEST:
                        info = next((d for c, d in got if c == INFO), None)
                        if info is not None and len(got) > u16s(info[:2])[0]:
                            break
                    elif any(c in (OK, BUSY, NEED_PRO, IS_PRO) for c, _ in got):
                        break
                self.error = "" if got else "No answer from the HuskyLens"
                return got
            except OSError as e:  # unplugged: reopen on the next call
                self.close()
                self.error = "HuskyLens not connected (%s)" % e.strerror
                return []


lens = Lens()
state = {"algorithm": None, "pro": None}  # the protocol can't read the algorithm back: remember what we set
conf = {"mqtt": {"host": "", "port": 1883, "user": "", "password": "", "topic": "huskylens"}, "rules": [], "names": {}}
# shortcut: the detection log lives in memory (lost at restart); append to a file if people need history
log = collections.deque(maxlen=500)
status = {}  # last result of each action kind (mqtt, webhook, text, cleartext), shown on the page


def load():
    try:
        with open(CONF) as f:
            conf.update(json.load(f))
    except (OSError, ValueError):
        pass


def save():  # owner-only: it holds the MQTT password
    tmp = CONF + ".tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(conf, f, indent=1)
    os.replace(tmp, CONF)


# ---------- MQTT 3.1.1 publish (QoS 0), standard library only ----------
def rlen(n):  # MQTT remaining length: 7 bits a byte, high bit = more follows
    out = b""
    while True:
        n, d = n >> 7, n & 0x7F
        out += bytes([d | (0x80 if n else 0)])
        if not n:
            return out


def mqtt_publish(m, topic, payload):
    # shortcut: one connection per message (events come a few a second at most); keep it open if it ever goes per-frame
    s16 = lambda b: struct.pack(">H", len(b)) + b
    flags, body = 0x02, s16(b"smarthub-huskylens")
    if m.get("user"):
        flags, body = flags | 0x80, body + s16(m["user"].encode())
        if m.get("password"):
            flags, body = flags | 0x40, body + s16(m["password"].encode())
    connect = s16(b"MQTT") + bytes([4, flags]) + struct.pack(">H", 30) + body
    pub = s16(topic.encode()) + payload
    with socket.create_connection((m["host"], m["port"]), timeout=5) as c:
        c.sendall(b"\x10" + rlen(len(connect)) + connect)
        ack = b""
        while len(ack) < 4:
            b = c.recv(4 - len(ack))
            if not b:
                break
            ack += b
        if len(ack) < 4 or ack[0] != 0x20:
            raise OSError("no answer from the MQTT broker")
        if ack[3]:
            raise OSError({4: "wrong MQTT user or password", 5: "not authorized"}.get(ack[3], "MQTT refused (code %d)" % ack[3]))
        c.sendall(b"\x30" + rlen(len(pub)) + pub + b"\xe0\x00")  # PUBLISH, DISCONNECT


# ---------- events: a learned ID appears / leaves ----------
def track(present, ids, now, hold=1.0):  # -> (appeared, gone); present = {id: last seen}, updated in place
    appeared = sorted(i for i in ids if i not in present)
    for i in ids:
        present[i] = now
    gone = sorted(i for i, t in present.items() if now - t > hold)  # hold: a box that flickers for a frame isn't "gone"
    for i in gone:
        del present[i]
    return appeared, gone


def act(what, e, arg=""):  # MQTT or one rule action; in its own thread, so a slow network can't stall the watcher
    try:
        if what == "mqtt":
            mqtt_publish(conf["mqtt"], conf["mqtt"]["topic"] + "/event", json.dumps(e).encode())
        elif what == "webhook":
            req = urllib.request.Request(arg, json.dumps(e).encode(), {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).close()
        elif what == "text":
            lens.ask(TEXT, text_data(10, 10, arg), 1)
        else:
            lens.ask(CLEAR_TEXT, b"", 1)
        status[what] = "ok at " + time.strftime("%H:%M:%S")
    except (OSError, ValueError) as x:
        status[what] = "failed at %s: %s" % (time.strftime("%H:%M:%S"), x)


def notify(kind, i, s):
    e = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "event": kind, "id": i, "name": conf["names"].get(str(i), "")}
    if kind == "appear":
        o = next((o for o in s["blocks"] + s["arrows"] if o["id"] == i), {})
        e.update({k: v for k, v in o.items() if k != "id"})
    log.append(e)
    jobs = [("mqtt", "")] if conf["mqtt"]["host"] else []
    jobs += [(r["do"], r["arg"]) for r in conf["rules"] if r["on"] == kind and r["id"] in (0, i)]
    for what, arg in jobs:
        threading.Thread(target=act, args=(what, e, arg), daemon=True).start()


latest = {"connected": False, "error": "Starting...", "blocks": [], "arrows": [], "algorithms": ALGORITHMS}


def watch():  # reads the HuskyLens all the time, page open or not, so events and rules always work
    global latest
    present = {}
    while True:
        s = snapshot()
        appeared, gone = track(present, {o["id"] for o in s["blocks"] + s["arrows"] if o["id"]}, time.time())
        for i in appeared:
            notify("appear", i, s)
        for i in gone:
            notify("gone", i, s)
        latest = s
        time.sleep(0.2)


def configure(d):  # page settings -> error text or None
    a = d.get("action")
    if a == "clearlog":
        log.clear()
        return None
    if a == "rules":
        rules = d.get("rules")
        if not (isinstance(rules, list) and len(rules) <= 20):
            return "Up to 20 rules"
        for r in rules:
            if not (isinstance(r, dict) and isinstance(r.get("id"), int) and 0 <= r["id"] <= 1023
                    and r.get("on") in ("appear", "gone") and r.get("do") in ("webhook", "text", "cleartext")):
                return "Bad rule"
            arg = r.get("arg", "")
            if r["do"] == "webhook" and not (isinstance(arg, str) and re.fullmatch(r"https?://[!-~]{1,200}", arg)):
                return "Webhook: an http:// or https:// address"
            if r["do"] == "text" and not (isinstance(arg, str) and re.fullmatch(r"[ -~]{1,20}", arg)):
                return "Text: 1-20 English characters"
        conf["rules"] = [{"id": r["id"], "on": r["on"], "do": r["do"], "arg": "" if r["do"] == "cleartext" else r["arg"]} for r in rules]
        save()
        return None
    m = {k: d.get(k, v) for k, v in (("host", ""), ("port", 1883), ("user", ""), ("password", ""), ("topic", "huskylens"))}
    if not (isinstance(m["host"], str) and re.fullmatch(r"[A-Za-z0-9.:-]{0,253}", m["host"])
            and isinstance(m["port"], int) and 1 <= m["port"] <= 65535
            and all(isinstance(m[k], str) and re.fullmatch(r"[ -~]{0,64}", m[k]) for k in ("user", "password"))
            and isinstance(m["topic"], str) and re.fullmatch(r"[A-Za-z0-9_/-]{1,64}", m["topic"])):
        return "MQTT: broker name or IP, port 1-65535, topic of letters, digits, _ - /"
    if m["user"] and not m["password"]:  # blank password on the page = keep the saved one
        m["password"] = conf["mqtt"]["password"]
    if not m["user"]:
        m["password"] = ""
    conf["mqtt"] = m
    save()
    if m["host"]:
        try:
            mqtt_publish(m, m["topic"] + "/event", json.dumps({"event": "test", "time": time.strftime("%Y-%m-%d %H:%M:%S")}).encode())
            status["mqtt"] = "test ok at " + time.strftime("%H:%M:%S")
        except OSError as x:
            status["mqtt"] = "test failed: %s" % x
            return "Saved, but the MQTT test failed: %s" % x
    return None


def command(d):  # POST /api/cmd -> error text or None
    a = d.get("action")
    if a in ("rules", "mqtt", "clearlog"):
        return configure(d)
    n = d.get("id", d.get("n", 0))
    if not isinstance(n, int) or not 0 <= n <= 1023:
        return "Number must be 0-1023"
    if a == "algorithm":
        if not n < len(ALGORITHMS):
            return "Unknown algorithm"
        cmd, data, wait = ALGORITHM, struct.pack("<H", n), 3  # switching takes a moment
    elif a == "learn":
        cmd, data, wait = LEARN, struct.pack("<H", max(n, 1)), 2
    elif a == "forget":
        cmd, data, wait = FORGET, b"", 2
    elif a == "name":
        s = str(d.get("name", ""))
        if not (1 <= n <= 255 and re.fullmatch(r"[ -~]{1,20}", s)):
            return "Name: ID 1-255, 1-20 English letters/digits"
        cmd, data, wait = NAME, name_data(n, s), 1
    elif a == "text":
        s, x, y = str(d.get("text", "")), d.get("x", 0), d.get("y", 0)
        if not (re.fullmatch(r"[ -~]{1,20}", s) and isinstance(x, int) and isinstance(y, int) and 0 <= x <= 319 and 0 <= y <= 239):
            return "Text: 1-20 English characters, x 0-319, y 0-239"
        cmd, data, wait = TEXT, text_data(x, y, s), 1
    elif a in ("cleartext", "photo", "screenshot"):
        cmd, data, wait = {"cleartext": CLEAR_TEXT, "photo": PHOTO, "screenshot": SCREENSHOT}[a], b"", 3
    elif a in ("savemodel", "loadmodel"):
        cmd, data, wait = (SAVE_MODEL if a == "savemodel" else LOAD_MODEL), struct.pack("<H", n), 3
    else:
        return "Unknown action"
    got = [c for c, _ in lens.ask(cmd, data, wait)]
    if OK in got:
        if a == "algorithm":
            state["algorithm"] = n
        if a == "name":  # the HuskyLens can't report names back: remember them for the log and MQTT
            conf["names"][str(n)] = d["name"]
            save()
        return None
    if a == "algorithm" and n >= 7 and not got:
        return "This HuskyLens firmware has no %s: update its firmware" % ALGORITHMS[n].split(" (")[0]
    return {BUSY: "HuskyLens is busy, try again", NEED_PRO: "Needs a HuskyLens Pro"}.get(got[0] if got else None) or lens.error or "HuskyLens did not confirm"


def snapshot():
    info, blocks, arrows = results(lens.ask(REQUEST))
    if state["pro"] is None and info:
        r = [d for c, d in lens.ask(IS_PRO) if c == IS_PRO]
        state["pro"] = bool(r and u16s(r[0][:2])[0])
    return {"connected": info is not None, "error": lens.error, "device": lens.device(), "info": info,
            "blocks": blocks, "arrows": arrows, "algorithm": state["algorithm"], "algorithms": ALGORITHMS, "pro": state["pro"]}


def page_state():
    m = dict(conf["mqtt"], password="", password_set=bool(conf["mqtt"]["password"]))
    return dict(latest, log=list(log)[::-1][:30], rules=conf["rules"], names=conf["names"], mqtt=m, status=status,
                camera=webcam(), ffmpeg=bool(shutil.which("ffmpeg")), camera_error=cam.error)


def log_csv():
    out, keys = io.StringIO(), ["time", "event", "id", "name", "x", "y", "w", "h", "x1", "y1", "x2", "y2"]
    w = csv.writer(out)
    w.writerow(keys)
    for e in log:  # a leading = + - @ would run as a formula in Excel
        w.writerow(["'" + v if isinstance(v, str) and v[:1] in "=+-@" and v else v for v in (e.get(k, "") for k in keys)])
    return out.getvalue()


# ---------- USB webcam (any UVC camera) -> MJPEG over HTTP ----------
def webcam():  # by-id lists only USB cameras, not the CM5's own video nodes (codec, ISP)
    return next(iter(sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))), None)


def jpegs(buf):  # ffmpeg's MJPEG stream -> ([whole JPEG frames], unused bytes)
    out = []
    while True:
        a = buf.find(b"\xff\xd8")
        z = buf.find(b"\xff\xd9", a + 2) if a >= 0 else -1
        if z < 0:
            return out, buf[a:] if a >= 0 else buf[-1:]
        out.append(buf[a:z + 2])
        buf = buf[z + 2:]


class Cam:  # one ffmpeg for every viewer: a webcam can be opened only once
    def __init__(self):
        self.cond, self.frame, self.viewers, self.thread, self.error = threading.Condition(), None, 0, None, ""

    def start(self, dev):  # call with cond held
        if self.thread is None:
            self.thread = threading.Thread(target=self.run, args=(dev,), daemon=True)
            self.thread.start()

    def run(self, dev):
        # shortcut: re-encodes to 640x480 MJPEG at 10 fps (works with any webcam, ~10% of a core); pass the camera's own MJPEG through if CPU matters
        p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-f", "v4l2", "-video_size", "640x480", "-i", dev,
                              "-r", "10", "-q:v", "7", "-f", "mjpeg", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        buf, idle = b"", False
        while True:
            with self.cond:
                if not self.viewers:
                    idle = True
                    break
            b = p.stdout.read1(65536)
            if not b:
                break
            f, buf = jpegs(buf + b)
            if f:
                with self.cond:
                    self.frame = f[-1]
                    self.cond.notify_all()
        p.kill()
        err = p.communicate()[1].decode(errors="replace").strip()
        with self.cond:
            self.thread, self.error = None, "" if idle else (err.splitlines() or ["ffmpeg stopped"])[-1][:200]
            if idle and self.viewers:  # someone came while it was stopping: start again for them
                self.start(dev)
            else:
                self.frame = None
                self.cond.notify_all()


cam = Cam()


# ---------- web ----------
class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json", headers=()):
        b = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):  # the page polls 4x a second: keep the journal quiet
        pass

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/":
            self.send(200, PAGE, "text/html; charset=utf-8")
        elif p == "/api/state":
            self.send(200, page_state())
        elif p == "/api/log.csv":
            self.send(200, log_csv(), "text/csv", [("Content-Disposition", 'attachment; filename="huskylens-log.csv"')])
        elif p == "/video.mjpg":
            self.video()
        else:
            self.send(404, {"error": "not found"})

    def video(self):
        dev = webcam()
        if not (dev and shutil.which("ffmpeg")):
            return self.send(404, {"error": "no USB webcam, or ffmpeg is not installed"})
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with cam.cond:
            cam.viewers += 1
            cam.start(dev)
        last = None
        try:
            while True:
                with cam.cond:
                    cam.cond.wait_for(lambda: cam.frame is not None and cam.frame is not last or cam.thread is None, timeout=10)
                    f = cam.frame
                if f is None or f is last:  # camera stopped, or no frame for 10 s
                    break
                last = f
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(f) + f + b"\r\n")
        except OSError:  # the viewer closed the page
            pass
        finally:
            with cam.cond:
                cam.viewers -= 1

    def do_POST(self):
        # JSON only: other websites can't send it without a CORS preflight, which we never answer
        if self.path != "/api/cmd" or (self.headers.get("Content-Type") or "").split(";")[0] != "application/json":
            return self.send(415, {"error": "JSON only"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            d = json.loads(self.rfile.read(n)) if 0 < n <= 16384 else None  # 20 rules with long webhook addresses
        except ValueError:
            d = None
        if not isinstance(d, dict):
            return self.send(400, {"error": "bad request"})
        err = command(d)
        print("HuskyLens %s: %s" % (str(d.get("action"))[:20], err or "ok"), flush=True)
        self.send(400 if err else 200, {"error": err} if err else {"ok": True})


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>HuskyLens · SmartHub</title>
<style>
:root{--bg:#eef2f6;--card:#fff;--ink:#16202c;--mute:#6b7684;--line:#e2e7ed;--blue:#0a84c6;--blue2:#e4f2fb;--green:#1f9d55;--green2:#e2f5e9;--red:#d03a2f;--red2:#fde6e4;--amber:#c27c0e;--amber2:#fff3d9}
@media(prefers-color-scheme:dark){:root{--bg:#0f141a;--card:#18202a;--ink:#e6edf3;--mute:#8d99a8;--line:#273241;--blue:#2ea0e0;--blue2:#11314a;--green:#3cc47a;--green2:#12331f;--red:#f0685d;--red2:#3a1816;--amber:#e3a43a;--amber2:#3a2b0e}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:2}
.top{max-width:1120px;margin:0 auto;padding:12px 16px;display:flex;align-items:center;gap:12px}.top h1{font-size:16px;margin:0;flex:1;line-height:1.2}
.top h1 small{display:block;font-weight:400;color:var(--mute);font-size:12px}
.pill{font-size:12px;font-weight:600;padding:4px 10px;border-radius:99px;white-space:nowrap;background:var(--red2);color:var(--red)}.pill.on{background:var(--green2);color:var(--green)}
main{max-width:1120px;margin:0 auto;padding:14px 16px 28px}
@media(min-width:1000px){.cols{columns:2;column-gap:12px}}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:8px;margin-bottom:12px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:9px 10px;box-shadow:0 1px 2px #0000000a}.tile .k{font-size:11.5px;color:var(--mute)}.tile .v{font-size:15px;font-weight:700;overflow-wrap:anywhere}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin-bottom:12px;box-shadow:0 1px 3px #0000000d;break-inside:avoid}
.card h2{font-size:16px;margin:0 0 10px;display:flex;justify-content:space-between;align-items:center}
label{display:block;margin:10px 0 4px;font-size:13px;color:var(--mute)}
input,select{width:100%;padding:10px;font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px}
.row{display:flex;gap:8px;align-items:end}.row>*{flex:1}.row>.btn{flex:none;width:auto}
.btn{width:100%;margin-top:10px;padding:10px 14px;border:0;border-radius:8px;background:var(--blue);color:#fff;font:inherit;font-weight:600;cursor:pointer}
.btn.ghost{background:var(--blue2);color:var(--blue)}.btn.red{background:transparent;color:var(--red);border:1.5px solid var(--red)}.btn:hover{filter:brightness(1.08)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:8px}
canvas,#vid{width:100%;aspect-ratio:4/3;background:#10161d;border-radius:10px;display:block}#vid{object-fit:contain}
.card h2 .btn{width:auto;margin:0;padding:5px 12px;font-size:13px}h2 a{font-size:13px;font-weight:600;color:var(--blue)}
.rule{display:flex;gap:8px;align-items:center;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--line);font-size:13.5px;overflow-wrap:anywhere}.rule .btn{width:auto;margin:0;padding:4px 10px;flex:none}
table{width:100%;border-collapse:collapse;font-size:13.5px}th{text-align:left;color:var(--mute);font-weight:600;font-size:12px;padding:6px 4px;border-bottom:1px solid var(--line)}td{padding:6px 4px;border-bottom:1px solid var(--line)}
.note{font-size:12.5px;color:var(--mute);margin:8px 0 0}.note.warn{color:var(--amber);background:var(--amber2);padding:8px 10px;border-radius:8px}
.chk{display:flex;gap:8px;align-items:center;font-size:13.5px;margin-top:8px;color:var(--ink)}.chk input{width:auto}
#toast{position:fixed;left:50%;bottom:18px;transform:translate(-50%,30px);opacity:0;transition:.25s;background:var(--ink);color:var(--card);padding:10px 16px;border-radius:10px;font-size:14px;z-index:3}
#toast.show{opacity:1;transform:translate(-50%,0)}#toast.err{background:var(--red);color:#fff}
</style></head><body>
<header><div class="top"><h1>HuskyLens<small>AI vision sensor · SmartHub USB</small></h1><span class="pill" id="pill">Connecting...</span></div></header>
<main>
<p class="note warn" id="err" hidden></p>
<div class="tiles" id="tiles"></div>
<div class="cols">
<section class="card"><h2>Live view <span class="note" id="fps"></span></h2><canvas id="cv" width="320" height="240"></canvas>
<label class="chk"><input type="checkbox" id="lonly"> Learned objects only</label>
<p class="note">Boxes and arrows as the HuskyLens sees them (320 × 240). The camera picture itself is shown on the HuskyLens screen: USB carries only the results.</p></section>
<section class="card"><h2>USB webcam <button class="btn ghost" id="vbtn" hidden onclick="video()">Start video</button></h2><img id="vid" alt="USB webcam video" hidden>
<p class="note" id="vnote"></p></section>
<section class="card"><h2>Detected</h2><div id="list"></div></section>
<section class="card"><h2>Detection log <a href="/api/log.csv" download>Download CSV</a></h2><div id="log"></div>
<button class="btn ghost" onclick="cmd({action:'clearlog'})">Clear log</button>
<p class="note">A line each time a learned ID appears or leaves (gone for 1 s). Last 500, kept until the SmartHub restarts, recorded even with this page closed.</p></section>
<section class="card"><h2>Rules</h2><div id="rules"></div>
<div class="grid2"><div><label>When ID (0 = any learned ID)</label><input id="rid" type="number" min="0" max="1023" value="1"></div>
<div><label>Event</label><select id="ron"><option value="appear">appears</option><option value="gone">leaves</option></select></div></div>
<div class="grid2"><div><label>Do</label><select id="rdo"><option value="webhook">Call a webhook (HTTP POST)</option><option value="text">Show text on the HuskyLens</option><option value="cleartext">Clear HuskyLens text</option></select></div>
<div><label id="rargl">Webhook address</label><input id="rarg" placeholder="http://..."></div></div>
<button class="btn" onclick="addRule()">Add rule</button><p class="note" id="rnote"></p></section>
<section class="card"><h2>MQTT (Beaver IoT)</h2>
<div class="row"><div><label>Broker (empty = off)</label><input id="mh" placeholder="127.0.0.1"></div><div style="flex:0 0 96px"><label>Port</label><input id="mp" type="number" min="1" max="65535" value="1883"></div></div>
<div class="grid2"><div><label>User</label><input id="mu" autocomplete="off"></div><div><label>Password</label><input id="mw" type="password" autocomplete="new-password"></div></div>
<label>Topic</label><input id="mt" value="huskylens">
<button class="btn" onclick="cmd({action:'mqtt',host:$('#mh').value.trim(),port:+$('#mp').value,user:$('#mu').value,password:$('#mw').value,topic:$('#mt').value.trim()})">Save and test</button>
<p class="note" id="mnote"></p></section>
<section class="card"><h2>Algorithm</h2><select id="algo"></select><button class="btn" onclick="cmd({action:'algorithm',id:+$('#algo').value})">Switch</button>
<p class="note" id="algonote">The HuskyLens can't report which algorithm it runs: the dashboard shows the last one chosen here.</p></section>
<section class="card"><h2>Learn</h2><div class="row"><div><label>ID to learn (1-1023)</label><input id="lid" type="number" min="1" max="1023" value="1"></div>
<button class="btn" onclick="cmd({action:'learn',id:+$('#lid').value})">Learn</button></div>
<p class="note">Point the HuskyLens at the object first. Learning uses the current algorithm.</p>
<button class="btn red" onclick="confirm('Forget everything learned in the current algorithm?')&&cmd({action:'forget'})">Forget all (current algorithm)</button></section>
<section class="card"><h2>Name an ID</h2><div class="row"><div><label>ID</label><input id="nid" type="number" min="1" max="255" value="1"></div>
<div><label>Name (English, max 20)</label><input id="nname" maxlength="20" placeholder="e.g. Operator"></div></div>
<button class="btn" onclick="$('#nname').value.trim()?cmd({action:'name',id:+$('#nid').value,name:$('#nname').value}):toast('Type a name first',1)">Set name</button></section>
<section class="card"><h2>Text on the HuskyLens screen</h2><label>Text (English, max 20)</label><input id="tt" maxlength="20" placeholder="e.g. Hello">
<div class="grid2"><div><label>X (0-319)</label><input id="tx" type="number" min="0" max="319" value="10"></div><div><label>Y (0-239)</label><input id="ty" type="number" min="0" max="239" value="10"></div></div>
<div class="grid2"><button class="btn" onclick="$('#tt').value.trim()?cmd({action:'text',text:$('#tt').value,x:+$('#tx').value,y:+$('#ty').value}):toast('Type the text first',1)">Show text</button>
<button class="btn ghost" onclick="cmd({action:'cleartext'})">Clear text</button></div></section>
<section class="card"><h2>microSD card</h2><p class="note">Needs a microSD card in the HuskyLens.</p>
<div class="grid2"><button class="btn ghost" onclick="cmd({action:'photo'})">Save photo</button><button class="btn ghost" onclick="cmd({action:'screenshot'})">Save screenshot</button></div>
<div class="row"><div><label>Model file number</label><input id="mn" type="number" min="0" max="1023" value="1"></div></div>
<div class="grid2"><button class="btn ghost" onclick="cmd({action:'savemodel',n:+$('#mn').value})">Save model</button>
<button class="btn ghost" onclick="cmd({action:'loadmodel',n:+$('#mn').value})">Load model</button></div>
<p class="note">Model = what was learned in the current algorithm, e.g. <i>FaceRecognition_Backup_1.conf</i>.</p></section>
</div></main><div id="toast" role="status"></div>
<script>
const $=s=>document.querySelector(s),el=(t,x)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;return e};
const COL=['#8d99a8','#2ea0e0','#3cc47a','#e3a43a','#f0685d','#b37feb','#13c2c2','#eb2f96'],col=i=>COL[i%COL.length];
let S={},tt,n=0,t0=Date.now(),busy=0;
const NEED=['a face','an object','one of 20 common things (person, cup, car...)','a line','a colored object','an AprilTag','a learned object'];
const LEARN_FIRST={1:'Object tracking follows only a learned object.',6:'Object classification knows only learned objects.'};  // these two detect nothing until something is learned
function toast(t,e){const m=$('#toast');m.textContent=t;m.className='show'+(e?' err':'');clearTimeout(tt);tt=setTimeout(()=>m.className='',3500)}
async function cmd(d){toast('Sending...');try{const r=await fetch('/api/cmd',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});
  const j=await r.json();r.ok?toast('Done \\u2713'):toast(j.error,1)}catch(e){toast('SmartHub not reachable',1)}}
function hint(c){const a=S.algorithm,i=S.info||{};let t=['Nothing detected right now.'];
  if(!S.connected)t=['HuskyLens offline.'];else if(LEARN_FIRST[a]&&!i.learned)t=[LEARN_FIRST[a],'Point the HuskyLens at it,','then press Learn.'];else if(LEARN_FIRST[a])t=['Nothing detected.','Point the HuskyLens at the learned object'+(i.learned==1?' (ID1).':'s.')];else if(a!=null)t=['Nothing detected.','Point the HuskyLens at '+NEED[a]+'.'];
  c.fillStyle='#8d99a8';c.font='13px system-ui';c.textAlign='center';t.forEach((l,k)=>c.fillText(l,160,110+k*18));c.textAlign='start'}
function draw(){const c=$('#cv').getContext('2d'),lo=$('#lonly').checked;c.clearRect(0,0,320,240);c.lineWidth=2;c.font='bold 12px system-ui';
  if(!(S.blocks||[]).concat(S.arrows||[]).some(x=>!lo||x.id)){hint(c);return}
  for(const b of S.blocks||[]){if(lo&&!b.id)continue;c.strokeStyle=c.fillStyle=col(b.id);c.strokeRect(b.x-b.w/2,b.y-b.h/2,b.w,b.h);c.fillText(b.id?'ID'+b.id:'?',b.x-b.w/2+3,b.y-b.h/2+13)}
  for(const a of S.arrows||[]){if(lo&&!a.id)continue;c.strokeStyle=c.fillStyle=col(a.id);c.beginPath();c.moveTo(a.x1,a.y1);c.lineTo(a.x2,a.y2);c.stroke();
    const g=Math.atan2(a.y2-a.y1,a.x2-a.x1);c.beginPath();c.moveTo(a.x2,a.y2);c.lineTo(a.x2-9*Math.cos(g-.4),a.y2-9*Math.sin(g-.4));c.lineTo(a.x2-9*Math.cos(g+.4),a.y2-9*Math.sin(g+.4));c.fill();c.fillText(a.id?'ID'+a.id:'?',a.x2+4,a.y2)}}
function list(){const lo=$('#lonly').checked,r=[...(S.blocks||[]).map(b=>['Box',b.id,b.x+', '+b.y,b.w+' × '+b.h]),...(S.arrows||[]).map(a=>['Arrow',a.id,a.x1+', '+a.y1+' → '+a.x2+', '+a.y2,''])].filter(x=>!lo||x[1]);
  if(!r.length)return $('#list').replaceChildren(el('p','Nothing detected right now.'));const t=el('table'),h=el('tr');['Type','ID','Position','Size'].forEach(x=>h.append(el('th',x)));t.append(h);
  for(const x of r){const tr=el('tr');x.forEach((v,i)=>{const d=el('td',i==1?(v?idn(v):'not learned'):v);if(i==1)d.style.color=col(v);tr.append(d)});t.append(tr)}$('#list').replaceChildren(t)}
function tiles(){const i=S.info||{},T=[['Status',S.connected?'Connected':'Offline'],['Algorithm',S.algorithm==null?'as on device':S.algorithms[S.algorithm].replace(' (newer firmware)','')],
  ['Detected',S.connected?String(i.count):'-'],['Learned IDs',S.connected?String(i.learned):'-'],['Frame',S.connected?String(i.frame):'-'],['Model',S.pro==null?'-':S.pro?'Pro':'Standard']];
  $('#tiles').replaceChildren(...T.map(([k,v])=>{const d=el('div');d.className='tile';const a=el('div',k),b=el('div',v);a.className='k';b.className='v';d.append(a,b);return d}))}
const idn=i=>'ID'+i+((S.names||{})[i]?' '+S.names[i]:''),ON={appear:'appears',gone:'leaves'};
function video(on){const v=$('#vid'),go=on??v.hidden;v.hidden=!go;go?v.src='/video.mjpg?'+Date.now():v.removeAttribute('src');$('#vbtn').textContent=go?'Stop video':'Start video'}
$('#vid').onerror=()=>{if(!$('#vid').hidden){video(false);toast('Webcam video stopped',1)}};
function cams(){const c=S.camera,ok=c&&S.ffmpeg;$('#vbtn').hidden=!ok;if(!ok&&!$('#vid').hidden)video(false);
  $('#vnote').textContent=!c?'No USB webcam found. Plug a UVC webcam into a SmartHub USB port to see real video here (the HuskyLens itself can\\'t send its picture).'
   :!S.ffmpeg?'Webcam found, but ffmpeg is missing. On the SmartHub: sudo apt install ffmpeg':c.split('/').pop()+' · 640 × 480, 10 fps. A separate camera: the boxes above are from the HuskyLens.'+(S.camera_error?' Last error: '+S.camera_error:'')}
function logs(){const L=S.log||[];if(!L.length)return $('#log').replaceChildren(el('p','Nothing yet.'));const t=el('table'),h=el('tr');['Time','ID','Event'].forEach(x=>h.append(el('th',x)));t.append(h);
  for(const e of L){const tr=el('tr'),d=el('td',idn(e.id));d.style.color=col(e.id);tr.append(el('td',e.time.slice(11)),d,el('td',ON[e.event]));t.append(tr)}$('#log').replaceChildren(t)}
let RJ;function rules(){const R=S.rules||[],j=JSON.stringify([R,S.names]),st=S.status||{};
  $('#rnote').textContent='The webhook gets the event as JSON. '+['webhook','text','cleartext'].filter(k=>st[k]).map(k=>'Last '+k+': '+st[k]).join(' · ');
  if(j===RJ)return;RJ=j;if(!R.length)return $('#rules').replaceChildren(el('p','No rules yet.'));
  $('#rules').replaceChildren(...R.map((r,k)=>{const d=el('div'),b=el('button','Delete');d.className='rule';b.className='btn red';
    d.append(el('span',(r.id?idn(r.id):'Any learned ID')+' '+ON[r.on]+' \\u2192 '+{webhook:'call '+r.arg,text:'show "'+r.arg+'"',cleartext:'clear text'}[r.do]),b);
    b.onclick=()=>cmd({action:'rules',rules:R.filter((_,i)=>i!=k)});return d}))}
function addRule(){const a=$('#rarg').value.trim(),d=$('#rdo').value;if(d!='cleartext'&&!a)return toast(d=='webhook'?'Type the webhook address':'Type the text',1);
  cmd({action:'rules',rules:[...(S.rules||[]),{id:+$('#rid').value,on:$('#ron').value,do:d,arg:d=='cleartext'?'':a}]})}
$('#rdo').onchange=()=>{const d=$('#rdo').value;$('#rarg').disabled=d=='cleartext';$('#rargl').textContent=d=='text'?'Text (English, max 20)':'Webhook address';$('#rarg').placeholder=d=='webhook'?'http://...':''};
let MF;function mqtt(){const m=S.mqtt;if(!m)return;if(!MF){MF=1;$('#mh').value=m.host;$('#mp').value=m.port;$('#mu').value=m.user;$('#mt').value=m.topic}
  $('#mw').placeholder=m.password_set?'saved (blank = keep)':'';const s=(S.status||{}).mqtt;
  $('#mnote').textContent='Sends every log line as JSON to '+(m.topic||'huskylens')+'/event. Beaver IoT on this SmartHub: broker 127.0.0.1, port 1883.'+(s?' Last: '+s:'')}
async function poll(){if(busy||document.hidden)return;busy=1;try{S=await (await fetch('/api/state')).json();n++}catch(e){S={connected:false,error:'SmartHub not reachable'}}busy=0;
  $('#pill').textContent=S.connected?'Connected':'Offline';$('#pill').className='pill'+(S.connected?' on':'');$('#err').hidden=S.connected;$('#err').textContent=(S.error||'')+(S.connected?'':' · Check the USB cable ('+(S.device||'')+').');
  if(!$('#algo').options.length&&S.algorithms)S.algorithms.forEach((a,i)=>$('#algo').add(new Option(a,i)));
  if(S.algorithm!=null&&document.activeElement!=$('#algo'))$('#algo').value=S.algorithm;
  tiles();draw();list();cams();logs();rules();mqtt();if(Date.now()-t0>2000){$('#fps').textContent=(n*1000/(Date.now()-t0)).toFixed(1)+' updates/s';n=0;t0=Date.now()}}
$('#lonly').onchange=()=>{draw();list()};setInterval(poll,250);poll();
</script></body></html>"""


def selftest():
    assert frame(KNOCK) == bytes.fromhex("55aa11002c3c")  # from the protocol document
    assert frame(SCREENSHOT)[-1] == 0x49
    f, rest = parse(b"\x00junk" + frame(INFO, struct.pack("<5H", 2, 1, 73, 0, 0)) + frame(BLOCK, struct.pack("<5H", 300, 200, 40, 30, 1))
                    + frame(ARROW, struct.pack("<5H", 10, 20, 30, 40, 0)) + b"\x55\xaa\x11\x0a")
    assert [c for c, _ in f] == [INFO, BLOCK, ARROW] and rest == b"\x55\xaa\x11\x0a"  # last frame incomplete: kept
    info, blocks, arrows = results(f)
    assert info == {"count": 2, "learned": 1, "frame": 73} and blocks[0]["x"] == 300 and arrows[0]["y2"] == 40
    bad = bytearray(frame(OK)); bad[-1] ^= 1
    assert parse(bytes(bad) + frame(OK))[0] == [(OK, b"")]  # bad checksum skipped, next frame still found
    assert text_data(120, 120, "TEST_1") == bytes.fromhex("0600787854455354 5f31".replace(" ", ""))  # protocol example
    assert text_data(300, 5, "A")[1:3] == bytes([0xFF, 45])
    assert name_data(1, "TEST") == bytes.fromhex("01055445535400")  # protocol example
    for bad in ({"action": "learn", "id": 5000}, {"action": "name", "id": 1, "name": "ünïcode"}, {"action": "text", "text": "x", "x": 400, "y": 0},
                {"action": "algorithm", "id": 99}, {"action": "nope"}):
        assert command(bad), bad  # refused before anything is sent
    p = {}
    assert track(p, {1, 2}, 0) == ([1, 2], [])
    assert track(p, {1}, 0.5) == ([], [])  # ID2 missed one frame: not gone yet
    assert track(p, {1}, 1.6) == ([], [2]) and track(p, {1, 2}, 1.7) == ([2], [])
    assert jpegs(b"xx\xff\xd8a\xff\xd9\xff\xd8b") == ([b"\xff\xd8a\xff\xd9"], b"\xff\xd8b")
    assert rlen(0) == b"\x00" and rlen(321) == b"\xc1\x02"  # example from the MQTT spec
    srv, got = socket.create_server(("127.0.0.1", 0)), []

    def broker():  # fake MQTT broker: accept, CONNACK ok, record what comes
        c = srv.accept()[0]
        got.append(c.recv(1024))
        c.sendall(b"\x20\x02\x00\x00")
        data = b""
        while True:
            b = c.recv(1024)
            if not b:
                break
            data += b
        got.append(data)
        c.close()
    t = threading.Thread(target=broker)
    t.start()
    mqtt_publish({"host": "127.0.0.1", "port": srv.getsockname()[1], "user": "u", "password": "p"}, "hl/event", b"{}")
    t.join(5)
    srv.close()
    assert got[0][0] == 0x10 and got[0][4:8] == b"MQTT" and got[0][9] == 0xC2, got  # CONNECT with user + password
    assert got[1] == b"\x30\x0c\x00\x08hl/event{}\xe0\x00", got
    for bad in ({"action": "rules", "rules": [{"id": 1, "on": "appear", "do": "webhook", "arg": "file:///etc/passwd"}]},
                {"action": "rules", "rules": [{"id": 1, "on": "later", "do": "text", "arg": "hi"}]},
                {"action": "mqtt", "host": "x", "port": 1883, "topic": "a b"}):
        assert configure(bad), bad
    assert configure({"action": "rules", "rules": [{"id": 0, "on": "gone", "do": "cleartext", "arg": "x"}]}) is None
    assert conf["rules"] == [{"id": 0, "on": "gone", "do": "cleartext", "arg": ""}] and os.path.exists(CONF)
    log.append({"time": "t", "event": "appear", "id": 1, "name": "=cmd"})
    assert "'=cmd" in log_csv()
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        import tempfile
        CONF = os.path.join(tempfile.mkdtemp(), "huskylens.json")  # never touch the real settings
        selftest()
    else:
        load()
        threading.Thread(target=watch, daemon=True).start()
        print("HuskyLens dashboard on http://0.0.0.0:%d (device %s)" % (WEB_PORT, lens.device()), flush=True)
        ThreadingHTTPServer(("0.0.0.0", WEB_PORT), Handler).serve_forever()
