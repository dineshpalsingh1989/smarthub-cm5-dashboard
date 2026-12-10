#!/bin/bash
# SmartHub OS image: the official Raspberry Pi OS (trixie, 64-bit, with desktop) + this dashboard, preinstalled
# by install.sh --image, + Docker and Beaver IoT (started on the first boot: Docker can't run while building). Run as root on an arm64 Linux machine (GitHub: ubuntu-24.04-arm), from the repo root:
#   sudo bash .github/image.sh smarthub-cm5.img.xz [Raspberry Pi OS .img.xz URL]     (output: a file name, written here)
# Nothing else of Raspberry Pi OS is changed: first boot is the normal one (create a user, or Raspberry Pi Imager settings).
set -euo pipefail
out=$1
src=${2:-https://downloads.raspberrypi.com/raspios_arm64_latest}  # always the newest Raspberry Pi OS with desktop
beaver=https://github.com/dineshpalsingh1989/smarthub-cm5-dashboard/releases/download/beaver-iot-usb/beaver-iot.tar.gz
work=$(mktemp -d -p "$PWD")
mnt=$work/root
loop=""
unmount() {
  local m
  for m in dev/pts dev proc sys boot/firmware ""; do ! mountpoint -q "$mnt/$m" || umount "$mnt/$m"; done
  [ -z "$loop" ] || losetup -d "$loop"
  loop=""
}
cleanup() { set +e; unmount; rm -rf "$work"; }
trap cleanup EXIT

url=$(curl -fsSIL -o /dev/null -w '%{url_effective}' "$src")  # -I: follow the redirect, don't download
[[ $url == *trixie*arm64*.img.xz ]] || { echo "Expected Raspberry Pi OS trixie arm64, got $url"; exit 1; }
echo "== Raspberry Pi OS: $url"
curl -fL --retry 3 "$url" -o "$work/os.img.xz"
echo "$(curl -fsSL "$url.sha256" | cut -d' ' -f1)  $work/os.img.xz" | sha256sum -c -
xz -dc -T0 "$work/os.img.xz" >"$work/os.img"
rm "$work/os.img.xz"
truncate -s +1G "$work/os.img"  # room for Docker + Beaver IoT; the first boot grows it to the whole eMMC anyway
command -v parted >/dev/null || apt-get install -y -qq parted
parted -s "$work/os.img" resizepart 2 100%

loop=$(losetup -fP --show "$work/os.img")
e2fsck -fy "${loop}p2" || [ $? -le 1 ]  # 1 = fixed something: fine
resize2fs "${loop}p2"
mkdir -p "$mnt"
mount "${loop}p2" "$mnt"
mount "${loop}p1" "$mnt/boot/firmware"
for m in dev dev/pts proc sys; do mount --bind "/$m" "$mnt/$m"; done
# internet for apt inside the image; the image's own resolv.conf (file or link, if any) goes back below
[ ! -e "$mnt/etc/resolv.conf" ] && [ ! -L "$mnt/etc/resolv.conf" ] || mv "$mnt/etc/resolv.conf" "$work/resolv.conf"
cp -L /etc/resolv.conf "$mnt/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' >"$mnt/usr/sbin/policy-rc.d" && chmod +x "$mnt/usr/sbin/policy-rc.d"  # apt: start no services here

mkdir "$mnt/tmp/smarthub"
cp install.sh smarthub_ap.py logo.webp "$mnt/tmp/smarthub/"
chroot "$mnt" apt-get update -qq
chroot "$mnt" bash /tmp/smarthub/install.sh --image
chroot "$mnt" systemctl is-enabled smarthub-ap

echo "== Docker + Beaver IoT"
chroot "$mnt" apt-get install -y -qq docker.io >/dev/null
curl -fL --retry 3 "$beaver" -o "$mnt/opt/smarthub/beaver-iot.tar.gz"
echo "$(curl -fsSL "$beaver.sha256" | cut -d' ' -f1)  $mnt/opt/smarthub/beaver-iot.tar.gz" | sha256sum -c -
# same container settings as the dashboard's Install button (dashboard on 80, so Beaver IoT on 9080), so it recognises it
cat >"$mnt/opt/smarthub/beaver-firstboot.sh" <<'EOF'
#!/bin/sh
# SmartHub image, first boot: load Beaver IoT into Docker and start it. Tried again at each boot until it works.
set -e
f=/opt/smarthub/beaver-iot.tar.gz
docker load -i "$f"
docker rm -f beaver-iot >/dev/null 2>&1 || true
docker run -d --name beaver-iot --restart unless-stopped -v /var/lib/beaver-iot:/root -p 9080:80 -p 1883:1883 milesight/beaver-iot
rm -f "$f"
EOF
cat >"$mnt/etc/systemd/system/smarthub-beaver-firstboot.service" <<'EOF'
[Unit]
Description=SmartHub image: start Beaver IoT (first boot only, a few minutes)
Requires=docker.service
After=docker.service
ConditionPathExists=/opt/smarthub/beaver-iot.tar.gz

[Service]
Type=exec
ExecStart=/bin/sh /opt/smarthub/beaver-firstboot.sh

[Install]
WantedBy=multi-user.target
EOF
chroot "$mnt" systemctl enable -q smarthub-beaver-firstboot docker
chroot "$mnt" systemctl is-enabled smarthub-beaver-firstboot docker
ver=$(grep -o 'Dashboard V[0-9.a-z-]*' smarthub_ap.py)
echo "$ver + Docker $(chroot "$mnt" dpkg-query -W -f '${Version}' docker.io) + Beaver IoT, preinstalled $(date -u +%Y-%m-%d) on $(basename "$url" .img.xz) from $(git rev-parse --short HEAD 2>/dev/null || echo unknown)" \
  | tee "$mnt/etc/smarthub-image"

rm -rf "$mnt/tmp/smarthub" "$mnt/usr/sbin/policy-rc.d" "$mnt/var/lib/apt/lists/"*
chroot "$mnt" apt-get clean
rm -f "$mnt/etc/resolv.conf"
[ ! -e "$work/resolv.conf" ] && [ ! -L "$work/resolv.conf" ] || mv "$work/resolv.conf" "$mnt/etc/resolv.conf"
fstrim "$mnt"  # freed blocks read as zeros: smaller download
unmount

echo "== Compressing"
xz -T0 -6 -c "$work/os.img" >"$out"
sha256sum "$out" >"$out.sha256"
ls -l "$out"; cat "$out.sha256"
