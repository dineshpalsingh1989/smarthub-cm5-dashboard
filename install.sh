#!/bin/bash
# IRIV SmartHub CM5 - AP dashboard installer / updater. Same command installs or updates:
#   curl -fsSL https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/main/install.sh | sudo bash
# A failed board check asks "Skip this check?". Non-interactive: ... | sudo bash -s -- --force
# Asks to install Beaver IoT (and Docker, if needed) if it's missing. Non-interactive: --beaver (install it) / --no-beaver
# Building an OS image (.github/image.sh, in a chroot): --image installs without device checks; starts at first boot
# Cytron staff: --register records the serial number in the private repo Cytron-Industry/smarthub-units (asks for a token)
set -euo pipefail
REPO=https://raw.githubusercontent.com/dineshpalsingh1989/smarthub-cm5-dashboard/main
DIR=/opt/smarthub

ok()   { echo "  [OK]   $*"; }
info() { echo "  [INFO] $*"; }
fail() { echo "  [FAIL] $*"; echo "Aborted - nothing was changed."; exit 1; }  # only used before step 3
FORCE=0; SKIPPED=0; BEAVER=ask; REGISTER=0; IMAGE=0
BEAVER_IMAGE=milesight/beaver-iot
BEAVER_TAR=https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/download/beaver-iot-usb/beaver-iot.tar.gz

ask_skip() {  # hardware/board check failed: let the user decide (or --force) instead of hard abort
  echo "  [FAIL] $*"
  local a=""
  if [ "$FORCE" = 1 ]; then
    a=y; echo "  [SKIP] --force given"
  elif (exec </dev/tty) 2>/dev/null; then  # works even when the script itself is piped from curl
    read -r -p "         Skip this check and install anyway? [y/N] " a </dev/tty || a=""
  fi
  [[ $a == [yY]* ]] || { echo "Aborted - nothing was changed. (To skip failed checks: add --force)"; exit 1; }
  SKIPPED=1
}

ask_yn() {  # yes/no question: waits until y or n is typed (Enter alone asks again). No terminal: counts as no
  local a=""
  (exec </dev/tty) 2>/dev/null || return 1
  while true; do
    read -r -p "         $1 [y/n] " a </dev/tty || return 1
    case $a in [yY] | [yY][eE][sS]) return 0 ;; [nN] | [nN][oO]) return 1 ;; esac
    echo "         Please type y (yes) or n (no)."
  done
}

beaver_installed() {  # "created" = an earlier start failed (port busy): not really installed
  docker ps -a --format '{{.Names}} {{.Image}} {{.State}}' 2>/dev/null | grep -v ' created$' | grep -Eq "^beaver-iot | $BEAVER_IMAGE"
}

beaver_run() {  # $1 = web port, $2 = image. Same settings as the dashboard's Install button, so it recognises it
  docker run -d --name beaver-iot --restart unless-stopped -v /var/lib/beaver-iot:/root \
    -p "$1:80" -p 1883:1883 "$2" >/dev/null
}

move_beaver() {  # V2.0 before 11 Dec 2026 put Beaver IoT on 9080; it now gets port 80. Data stays in /var/lib/beaver-iot
  local img
  [ "$1" = 80 ] && docker port beaver-iot 80/tcp 2>/dev/null | grep -q ':9080$' || return 0
  [ -z "$(ss -Hltn 'sport = :80')" ] || { info "Beaver IoT stays on port 9080: port 80 is used by another app"; return 0; }
  if [ "$BEAVER" = ask ]; then
    ask_yn "Beaver IoT is on port 9080. Move it to port 80 (its data is kept)?" || { info "Beaver IoT stays on port 9080"; return 0; }
  elif [ "$BEAVER" != yes ]; then
    return 0
  fi
  img=$(docker inspect -f '{{.Config.Image}}' beaver-iot) && docker rm -f beaver-iot >/dev/null || return 0
  if beaver_run 80 "$img"; then
    ok "Beaver IoT moved to port 80: http://<SmartHub LAN IP>, MQTT port 1883"
  else
    docker rm -f beaver-iot >/dev/null 2>&1; beaver_run 9080 "$img" || true
    info "Beaver IoT could not start on port 80 - left on port 9080"
  fi
}

beaver() {  # step 4: never fails the install - the dashboard is already running
  local bport=$1
  echo "== 4/4 Beaver IoT =="
  if ! command -v docker >/dev/null; then
    if [ "$BEAVER" = ask ]; then
      ask_yn "Beaver IoT needs Docker, which is not installed. Install Docker + Beaver IoT now?" && BEAVER=yes || BEAVER=no
    fi
    [ "$BEAVER" = yes ] || { info "Docker not installed - Beaver IoT skipped (re-run with --beaver to install both)"; return 0; }
    info "Installing Docker (a few minutes)..."
    curl -fsSL https://get.docker.com | sh >/dev/null 2>&1 && command -v docker >/dev/null       || { info "Docker install failed - check internet, then re-run with --beaver"; return 0; }
    ok "Docker installed"
  fi
  if beaver_installed; then
    ok "Beaver IoT already installed"
    move_beaver "$bport"; return 0
  fi
  if [ "$BEAVER" = ask ]; then
    ask_yn "Beaver IoT is not installed. Install it now?" && BEAVER=yes
  fi
  [ "$BEAVER" = yes ] || { info "Beaver IoT not installed (you can install it later from the dashboard: Devices tab)"; return 0; }
  info "Downloading Beaver IoT (about 550 MB, a few minutes)..."
  if ! docker pull "$BEAVER_IMAGE"; then  # Docker Hub blocked/slow: same image from our GitHub release
    info "Docker Hub failed - trying the GitHub copy"
    curl -fL "$BEAVER_TAR" -o "$tmp/beaver-iot.tar.gz" && docker load -i "$tmp/beaver-iot.tar.gz" \
      || { info "Beaver IoT download failed - check internet, or install it later from the dashboard (USB pendrive)"; return 0; }
  fi
  docker rm -f beaver-iot >/dev/null 2>&1 || true  # leftover from a failed start would block the name
  if beaver_run "$bport" "$BEAVER_IMAGE"; then
    ok "Beaver IoT running: http://<SmartHub LAN IP>$([ "$bport" = 80 ] || echo ":$bport"), MQTT port 1883"
  else
    docker rm -f beaver-iot >/dev/null 2>&1 || true  # else it looks installed but never runs
    info "Beaver IoT could not start - is port $bport or 1883 (MQTT) used by another app, e.g. Mosquitto? Free it, then install from the dashboard"
  fi
}

register() {  # Cytron staff only: token typed here, passed to the dashboard's register command, never saved
  local t=""
  echo "== Recording this SmartHub for Cytron =="
  if (exec </dev/tty) 2>/dev/null; then
    read -r -s -p "         GitHub token (Cytron staff, not saved): " t </dev/tty || t=""
    echo
  fi
  [ -n "$t" ] || { info "No token given - not recorded"; return 0; }
  SMARTHUB_GH_TOKEN=$t python3 "$DIR/smarthub_ap.py" register || true  # never fails the install
}

main() {  # wrapped so a half-downloaded script never runs
  local arg
  for arg in "$@"; do
    case $arg in --force) FORCE=1 ;; --beaver) BEAVER=yes ;; --no-beaver) BEAVER=no ;; --register) REGISTER=1 ;; --image) IMAGE=1 ;; esac
  done
  [ "$(id -u)" = 0 ] || { echo "Run with sudo:  curl -fsSL $REPO/install.sh | sudo bash"; exit 1; }

  echo
  echo "/////////////// CYTRON SMARTHUB V2.0 ///////////////"
  echo
  echo "== 1/4 Checking device (nothing is changed yet) =="
  if [ "$IMAGE" = 1 ]; then
    info "Building an OS image: device checks skipped"
  else
    local model
    model=$(tr -d '\0' </proc/device-tree/model 2>/dev/null || true)
    [[ $model == *"Compute Module 5"* ]] && ok "$model" || ask_skip "Not a Compute Module 5 ($model)"
    # one dashboard for both OSes: it picks the GPIO library itself; trixie also gets iptables at step 3
    local os
    os=$(. /etc/os-release 2>/dev/null; echo "${VERSION_CODENAME:-unknown}")
    case $os in
      trixie) ok "Raspberry Pi OS trixie (Debian 13), kernel $(uname -r): GPIO library v2, iptables added at step 3" ;;
      bookworm) ok "Raspberry Pi OS bookworm (Debian 12), kernel $(uname -r): GPIO library v1" ;;
      *) ask_skip "OS '$os' is not Raspberry Pi OS bookworm or trixie - the dashboard is only tested on those" ;;
    esac
    local chip
    chip=$(gpiodetect 2>/dev/null | awk '/pinctrl-rp1/{print $1; exit}')
    [ -n "$chip" ] && ok "GPIO chip for USER button, LED0 and buzzer: $chip" \
      || info "GPIO chip pinctrl-rp1 not listed (gpiodetect missing?) - the dashboard looks it up again when it starts"
    # SmartHub has no ID EEPROM; its onboard USB 2.0 hub (QinHeng 1a86:8091) is the best board fingerprint
    lsusb -d 1a86:8091 >/dev/null 2>&1 && ok "SmartHub onboard USB hub (1a86:8091)" \
      || ask_skip "SmartHub USB hub not found - not an IRIV SmartHub CM5? (if it is: add 'dtoverlay=dwc2,dr_mode=host' under [cm5] in /boot/firmware/config.txt and reboot)"
    # software the dashboard cannot run without: never skippable
    command -v nmcli >/dev/null && systemctl is-active -q NetworkManager \
      && ok "NetworkManager running" || fail "NetworkManager not running (needs Raspberry Pi OS Bookworm or newer)"
    python3 -c 'import gpiozero' 2>/dev/null && ok "python3-gpiozero" || fail "python3-gpiozero missing (sudo apt install python3-gpiozero)"
    python3 -c 'import gpiod' 2>/dev/null && ok "python3-libgpiod" || fail "python3-libgpiod missing (sudo apt install python3-libgpiod)"
    # set the internal pull-up first (runtime only, gone after reboot): a fresh boot may leave GPIO4 without it
    local g4=""
    command -v pinctrl >/dev/null && { pinctrl set 4 ip pu; sleep 0.1; g4=$(pinctrl get 4); }
    [[ $g4 == *"| hi"* ]] && ok "USER button GPIO4 reads high (not pressed)" \
      || ask_skip "GPIO4 is not high - USER button held down, GPIO4 used by something else (e.g. 1-wire), or not a SmartHub. pinctrl: ${g4:-not available}"
    [ "$(nmcli -g WIFI-PROPERTIES.AP dev show wlan0 2>/dev/null)" = yes ] \
      && ok "wlan0 present and supports AP mode" || ask_skip "wlan0 missing or has no AP support (hotspot will not work)"
    if [ "$SKIPPED" = 0 ]; then
      pinctrl set 19 op dh; pinctrl set 20 op dh; sleep 0.3; pinctrl set 19 dl; pinctrl set 20 dl
      ok "Buzzer GPIO19 + LED0 GPIO20 pulsed (you should hear a beep and see LED0 blink)"
    else  # unknown board: don't drive its pins
      info "Buzzer/LED test skipped because a board check was skipped"
    fi
    if ! command -v docker >/dev/null; then
      info "Docker not installed - you will be asked at step 4 (Beaver IoT needs it)"
    elif beaver_installed; then
      ok "Docker found, Beaver IoT installed"
    else
      ok "Docker found"; info "Beaver IoT not installed - you will be asked at step 4"
    fi
  fi

  local tmp; tmp=$(mktemp -d)
  # shellcheck disable=SC2064  # expand $tmp now on purpose: it is local, gone when the trap fires
  trap "rm -rf '$tmp'" EXIT
  local src; src=$(dirname "${BASH_SOURCE[0]:-}")  # empty when piped from curl
  if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "$src/smarthub_ap.py" ] && [ -f "$src/logo.webp" ]; then
    echo "== 2/4 Using files from downloaded package ($src) =="
    cp "$src/smarthub_ap.py" "$src/logo.webp" "$tmp/"
  else
    echo "== 2/4 Downloading =="
    for f in smarthub_ap.py logo.webp; do
      curl -fsSL "$REPO/$f" -o "$tmp/$f" || fail "Download of $f failed - check internet"
    done
  fi
  python3 "$tmp/smarthub_ap.py" test >/dev/null || fail "Downloaded code failed its self-test"
  ok "$(grep -o 'Dashboard V[0-9.a-z-]*' "$tmp/smarthub_ap.py") self-tested"

  echo "== 3/4 Installing =="
  systemctl stop smarthub-ap 2>/dev/null || true  # so our own old copy doesn't count as "port busy"
  local port=8080  # port 80 is Beaver IoT's; the hotspot's port 80 is redirected to the dashboard
  [ "$IMAGE" = 1 ] || for port in 8080 8081 8088 8888; do  # first free one (an image has nothing else running)
    [ -z "$(ss -Hltn "sport = :$port")" ] && break
  done
  [ -z "$(ss -Hltn "sport = :$port")" ] || echo "  [WARN] Ports 8080, 8081, 8088 and 8888 are all in use - dashboard may not open"
  [ "$port" = 8080 ] || info "Port 8080 is used by another app - dashboard uses $port"
  mkdir -p "$DIR"
  install -m 644 "$tmp/smarthub_ap.py" "$tmp/logo.webp" "$DIR/"
  cat >/etc/systemd/system/smarthub-ap.service <<EOF
[Unit]
Description=SmartHub CM5 AP button + network dashboard
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
Environment=SMARTHUB_PORT=$port
ExecStart=/usr/bin/python3 $DIR/smarthub_ap.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF
  # hotspot devices may open the dashboard, but never log in to the SmartHub's terminal
  local sshconf=/etc/ssh/sshd_config.d/smarthub-ap.conf
  if [ -d /etc/ssh/sshd_config.d ]; then
    printf '# smarthub-ap: no SSH from hotspot devices\nDenyUsers *@192.168.4.0/24\n' >"$sshconf"  # sshd has no end-of-line comments
    if [ "$IMAGE" = 1 ] || sshd -t 2>/dev/null; then  # an image has no host keys yet (made at first boot), so -t can't pass
      systemctl reload ssh 2>/dev/null || true
      ok "SSH (terminal) blocked for hotspot devices"
    else
      rm -f "$sshconf"; info "Could not block SSH for hotspot devices (sshd config test failed)"
    fi
  fi
  command -v iptables >/dev/null || apt-get install -y -qq iptables >/dev/null 2>&1     || info "Could not install iptables - Beaver IoT/MQTT block on the hotspot starts once Docker is installed"
  systemctl daemon-reload
  systemctl enable -q smarthub-ap
  [ "$IMAGE" = 0 ] || { ok "Installed into the image: the dashboard starts at first boot"; return 0; }
  systemctl restart smarthub-ap
  sleep 2
  systemctl is-active -q smarthub-ap || { journalctl -u smarthub-ap -n 20 --no-pager; echo "Service failed to start (log above)"; exit 1; }
  local url="http://192.168.4.1"; command -v iptables >/dev/null || url="$url:$port"  # iptables redirects port 80
  ok "Service running"
  [ "$SKIPPED" = 0 ] || echo "  [WARN] Installed with skipped checks - button, LED, buzzer or hotspot may not work on this board"
  beaver "$([ "$port" = 80 ] && echo 9080 || echo 80)"  # same rule as BEAVER_PORT in smarthub_ap.py
  [ "$REGISTER" = 0 ] || register
  echo
  echo "Done. Hold USER button 5 s -> join WiFi 'smarthub' (password smarthub1) -> open $url"
}

main "$@"
