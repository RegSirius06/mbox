#!/usr/bin/env bash
# Explicit lab install only. Run after building as an ordinary user.
set -euo pipefail
[[ $EUID == 0 && $# == 1 ]] || { echo "Usage: sudo $0 BUILD_DIRECTORY" >&2; exit 2; }
[[ $(systemctl is-active mbox-desktop.target || true) != active && ! -e /run/mbox-desktop/net-state.json ]] || { echo 'Disconnect and clean up before installing.' >&2; exit 1; }
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
for cmd in ip nft resolvectl systemctl python3 runuser; do command -v "$cmd" >/dev/null; done
if ! getent passwd mbox-vpn >/dev/null; then
  useradd --system --user-group --no-create-home --shell /usr/bin/nologin mbox-vpn
fi
install -d -o root -g mbox-vpn -m 0750 /etc/mbox-desktop
install -d -o root -g root -m 0755 /usr/local/lib/mbox-desktop
for f in mbox-core mbox-native-quic hev-socks5-tunnel; do
  install -o root -g root -m 0755 "$1/$f" /usr/local/lib/mbox-desktop/"$f"
done
install -o root -g root -m 0755 "$1/mbox" /usr/local/bin/mbox
install -o root -g root -m 0755 "$root/linux/net.py" /usr/local/lib/mbox-desktop/net.py
for unit in "$root"/linux/systemd/*; do install -o root -g root -m 0644 "$unit" /etc/systemd/system/; done
systemctl daemon-reload
printf '%s\n' 'Installed. No services started, enabled or network settings changed.'
