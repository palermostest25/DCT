#!/usr/bin/env bash
# Build a complete DCT site (APT repository, installer, metadata) signed with throwaway
# keys, for integration tests. Usage: build-test-site.sh WORKDIR SITE_URL
set -Eeuo pipefail
work=$(realpath -m "$1"); site_url=$2
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
rm -rf "$work"; mkdir -p "$work/keys" "$work/gnupg" "$work/in"
# gpg-agent sockets need a short path.
export GNUPGHOME=$(mktemp -d "${TMPDIR:-/tmp}/dctg.XXXXXX"); trap 'gpgconf --kill gpg-agent; rm -rf "$GNUPGHOME"' EXIT
gpg --batch --quiet --passphrase '' --quick-gen-key 'DCT test archive key' rsa3072 sign 1d
fpr=$(gpg --list-keys --with-colons | awk -F: '/^fpr/{print $10; exit}')
gpg --armor --export "$fpr" > "$work/keys/dct-archive-keyring.asc"
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$work/release-private.pem" 2>/dev/null
openssl pkey -in "$work/release-private.pem" -pubout -out "$work/keys/dct-release-key.pem"
openssl pkey -pubin -in "$work/keys/dct-release-key.pem" -outform DER | sha256sum | cut -d' ' -f1 > "$work/keys/dct-release-key.sha256"
export DCT_KEYS=$work/keys DCT_SITE=$site_url
version=$(python3 "$root/dct/packaging/build.py" version)
release="$work/in/v$version"; mkdir -p "$release"
python3 "$root/dct/packaging/build.py" enhanced --out "$work/stage"
python3 "$root/dct/packaging/build.py" sign --stage "$work/stage" --key "$work/release-private.pem" --out "$release"
python3 "$root/dct/packaging/build.py" companion dct-distribution --version "$version" --out "$release"
(cd "$release" && sha256sum -- * > SHA256SUMS)
printf '{"tagName": "v%s", "isPrerelease": false}\n' "$version" > "$release/release.json"
upstream=$(python3 -c 'import json;print(json.load(open("'"$root"'/dct/release.json"))["upstream_tag"])')
python3 "$root/dct/repo/upstream.py" fetch "$upstream" "$work/in/upstream-$upstream"
python3 "$root/dct/repo/site.py" --input "$work/in" --output "$work/site" --gpg-key "$fpr"
echo "Test site: $work/site (served as $site_url)"
