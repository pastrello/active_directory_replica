#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
version=$(awk '/^Version:/ {print $2}' sambahub.spec)
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
name=samba-$version.tar
base=https://download.samba.org/pub/samba
dest=${HOME}/rpmbuild/SOURCES
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export GNUPGHOME="$work"
fetch() {
    curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --retry 3 --max-time 300 "$base/$1" -o "$work/$2"
}
fetch stable/$name.gz "$name.gz"
fetch stable/$name.asc signature
fetch samba-pubkey.asc keys
if gzip -t "$work/keys" 2>/dev/null; then gzip -dc "$work/keys" > "$work/public"; else cp "$work/keys" "$work/public"; fi
gpg --batch --dearmor -o "$work/keys.gpg" "$work/public"
gzip -dc "$work/$name.gz" | gpg --batch --no-default-keyring --keyring "$work/keys.gpg" --status-fd 1 --verify "$work/signature" - > "$work/status"
grep -Fq '[GNUPG:] VALIDSIG 81F5E2832BD2545A1897B713AA99442FB680B620 ' "$work/status"
(cd "$work" && sha256sum "$name.gz") | diff - source.sha256
mkdir -p "$dest"
install -m 0644 "$work/$name.gz" "$dest/$name.gz"
