"""Runs in Cytron-Industry/smarthub-inbox (reports.yml): each inbox/<id>.cms a SmartHub dropped is decrypted with
Cytron's private key, opened as a private issue in smarthub-units, answered with done/<id>.json (the issue link,
which the SmartHub shows on its dashboard) and removed from the inbox.
Copy of the file in the smarthub-cm5-dashboard repo (.github/inbox/); edit there and copy over."""
import glob, gzip, json, os, re, subprocess, urllib.request

UNITS = "Cytron-Industry/smarthub-units"


def decrypt(path, key):  # -> {"title", "body"}; raises if it was not made with Cytron's public key
    out = subprocess.run(["openssl", "cms", "-decrypt", "-binary", "-inform", "DER", "-in", path, "-inkey", key],
                         capture_output=True, check=True).stdout
    return json.loads(gzip.decompress(out))


def check(r):  # same rules as the SmartHub: a title it makes, a body under 20000 characters
    return (isinstance(r, dict) and isinstance(r.get("body"), str) and len(r["body"]) <= 20000
            and re.fullmatch(r"SmartHub problem: \w{1,32}", str(r.get("title"))) is not None)


def issue(r, token):
    serial = r["title"].split(": ")[1]
    body = r["body"] + "\n\n---\nUnit record (if registered): [units/%s.json](../blob/main/units/%s.json)" % (serial, serial)
    req = urllib.request.Request("https://api.github.com/repos/%s/issues" % UNITS,
                                 json.dumps({"title": r["title"], "body": body, "labels": ["report"]}).encode(),
                                 {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as f:
        i = json.load(f)
    return {"number": i["number"], "url": i["html_url"]}


def main():
    os.makedirs("done", exist_ok=True)
    for path in sorted(glob.glob("inbox/*.cms")):
        rid = os.path.basename(path)[:-4]
        try:
            r = decrypt(path, os.environ["REPORT_KEY_FILE"])
        except (subprocess.CalledProcessError, OSError, ValueError) as e:
            print("junk, removed:", rid, e)
            os.remove(path)
            continue
        if not check(r) or not re.fullmatch(r"[0-9a-f]{16}", rid):
            print("not a SmartHub report, removed:", rid)
            os.remove(path)
            continue
        link = issue(r, os.environ["UNITS_TOKEN"])  # fails = stays in inbox, tried again on the next run
        with open("done/%s.json" % rid, "w") as f:
            json.dump(link, f)
        os.remove(path)
        print("filed", rid, "->", link["url"])


if __name__ == "__main__":
    main()
