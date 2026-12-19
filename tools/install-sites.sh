#!/usr/bin/env bash
# Install local assets alongside every production CLI, without publishing them.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
install -d -m 0755 /usr/local/lib/mbox /usr/local/share/mbox
install -m 0644 "$root/tools/mbox-site.py" "$root/tools/mbox-subscription/caddy_route.py" /usr/local/lib/mbox/
install -m 0644 "$root/deploy/five-sites.zip" /usr/local/share/mbox/
