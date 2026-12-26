#!/usr/bin/env bash
# Upload only tracked server sources. No software changes or restarts.
set -euo pipefail
[[ $# == 1 && $1 =~ ^root@[a-zA-Z0-9][a-zA-Z0-9.-]*$ ]] || {
    echo 'Usage: bash tools/stage-stack.sh root@HOST' >&2
    exit 2
}
host=$1
cd "$(dirname "$0")/.."
git diff --quiet || { echo "Unstaged changes. Check git status." >&2; exit 1; }
tree=$(git write-tree)
git cat-file -e "$tree:tools/upgrade-stack.py"
git cat-file -e "$tree:common/originauth/slots.go"
umask 077
bundle=$(mktemp)
trap 'rm -f -- "$bundle"' EXIT
git archive --format=tar.gz "$tree" -- VERSION install.sh LICENSE THIRD_PARTY_LICENSES \
    go.mod go.sum client common deploy lab native-quic relay server third_party tools > "$bundle"
digest=$(sha256sum "$bundle" | cut -d' ' -f1)
opts=(-o StrictHostKeyChecking=yes)
stage=$(ssh "${opts[@]}" "$host" 'set -e; test "$(id -u)" = 0; umask 077; mktemp -d /root/mbox-stack.XXXXXXXX')
[[ $stage =~ ^/root/mbox-stack\.[a-zA-Z0-9]{8}$ ]] || { echo 'Unexpected remote path' >&2; exit 1; }
printf 'TREE=%s\nSTAGE=%s\n' "$tree" "$stage"
scp -q "${opts[@]}" "$bundle" "$host:$stage/source.tar.gz"
ssh "${opts[@]}" "$host" "set -eu; cd '$stage'; echo '$digest  source.tar.gz' | sha256sum -c -; tar -xzf source.tar.gz; python3 -B tools/upgrade-stack.py --check"
printf "Apply: ssh -t -o StrictHostKeyChecking=yes %s 'cd %s && python3 -B tools/upgrade-stack.py --apply'\n" "$host" "$stage"
printf "Status: ssh -o StrictHostKeyChecking=yes %s 'cd %s && python3 -B tools/upgrade-stack.py --status'\n" "$host" "$stage"
