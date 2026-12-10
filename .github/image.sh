#!/bin/bash
# SmartHub OS image: the official Raspberry Pi OS (trixie, 64-bit, with desktop) + this dashboard, preinstalled
# by install.sh --image. Run as root on an arm64 Linux machine (GitHub: ubuntu-24.04-arm), from the repo root:
#   sudo bash .github/image.sh smarthub-cm5.img.xz [Raspberry Pi OS .img.xz URL]     (output: a file name, written here)
# Nothing else of Raspberry Pi OS is changed: first boot is the normal one (create a user, or Raspberry Pi Imager settings).
set -euo pipefail
out=$1
src=${2:-https://downloads.raspberrypi.com/raspios_arm64_latest}  # always the newest Raspberry Pi OS with desktop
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

loop=$(losetup -fP --show "$work/os.img")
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
ver=$(grep -o 'Dashboard V[0-9.a-z-]*' smarthub_ap.py)
echo "$ver, preinstalled $(date -u +%Y-%m-%d) on $(basename "$url" .img.xz) from $(git rev-parse --short HEAD 2>/dev/null || echo unknown)" \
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
