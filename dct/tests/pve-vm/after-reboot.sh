#!/usr/bin/env bash
# Second half of the integration scenarios, after the VM rebooted.
set -Eeuo pipefail
NODE=$(hostname -s)
step() { echo; echo "=== $*"; CURRENT="$*"; }
pass() { echo "PASS $CURRENT"; }
trap 'echo "FAIL ${CURRENT:-setup} (line $LINENO)"' ERR

step 'Reboot persistence'
[[ -f /root/.dct-before-reboot ]]
for _ in $(seq 1 60); do systemctl is-active --quiet pveproxy pvedaemon && break; sleep 5; done
python3 /usr/local/lib/betterdocker/patch.py status
dct list --output-format json | jq -e '[.[] | select(.vmid == 150)] | length == 1'
dpkg-query -W -f='${Version}\n' proxmox-betterdockers | grep -q +dct
pass

step 'An unsupported Proxmox VE upgrade stops before any package changes'
before=$(dpkg-query -W -f='${Version}' pve-manager)
mkdir -p /tmp/fake/DEBIAN
cat > /tmp/fake/DEBIAN/control <<CONTROL
Package: pve-manager
Version: 9.99.0
Architecture: all
Maintainer: DCT tests <tests@invalid>
Description: Simulated future Proxmox VE release for the DCT upgrade guard test
CONTROL
dpkg-deb --root-owner-group --build /tmp/fake /tmp/pve-manager_9.99.0_all.deb >/dev/null
if apt-get install -y /tmp/pve-manager_9.99.0_all.deb > /tmp/guard.log 2>&1; then
    cat /tmp/guard.log; echo 'unsupported upgrade was not stopped'; false
fi
cat /tmp/guard.log | tail -8
grep -q 'does not support pve-manager 9.99.0' /tmp/guard.log
[[ $(dpkg-query -W -f='${Version}' pve-manager) == "$before" ]]
pass

step 'Interrupted package transaction recovery'
dpkg --audit
apt-get check
pass
