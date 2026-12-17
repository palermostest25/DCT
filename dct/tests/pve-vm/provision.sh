#!/usr/bin/env bash
# Runs inside the test VM: install Proxmox VE 9 on Debian 13 (as documented by Proxmox).
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
case ${1:-} in
stage1)
    # The cloud image boots with BIOS GRUB on the virtio disk; tell grub-pc where it lives so
    # kernel and grub upgrades can configure without a prompt.
    disk=/dev/$(lsblk -no PKNAME "$(findmnt -no SOURCE /)")
    echo "grub-pc grub-pc/install_devices multiselect $disk" | debconf-set-selections
    echo 'grub-pc grub-pc/install_devices_empty boolean false' | debconf-set-selections
    curl -fsSL --retry 5 https://enterprise.proxmox.com/debian/proxmox-archive-keyring-trixie.gpg -o /usr/share/keyrings/proxmox-archive-keyring.gpg
    cat > /etc/apt/sources.list.d/pve-install-repo.sources <<SRC
Types: deb
URIs: http://download.proxmox.com/debian/pve
Suites: trixie
Components: pve-no-subscription
Signed-By: /usr/share/keyrings/proxmox-archive-keyring.gpg
SRC
    apt-get update -q
    apt-get full-upgrade -y -q
    apt-get install -y -q proxmox-default-kernel
    ;;
stage2)
    uname -r | grep -q -- -pve || { echo "Not running a PVE kernel: $(uname -r)" >&2; exit 1; }
    echo 'postfix postfix/main_mailer_type select Local only' | debconf-set-selections
    echo 'postfix postfix/mailname string pve.dct.test' | debconf-set-selections
    apt-get install -y -q proxmox-ve postfix open-iscsi chrony
    apt-get remove -y -q linux-image-amd64 'linux-image-6.*' os-prober || true
    update-grub
    rm -f /etc/apt/sources.list.d/pve-enterprise.sources /etc/apt/sources.list.d/ceph.sources
    # An internal bridge for DCT endpoints (no physical ports). The cloud image manages its
    # network with systemd-networkd (netplan), so the bridge is defined there too.
    cat > /etc/systemd/network/10-vmbr0.netdev <<NET
[NetDev]
Name=vmbr0
Kind=bridge
NET
    cat > /etc/systemd/network/10-vmbr0.network <<NET
[Match]
Name=vmbr0

[Network]
Address=192.168.77.1/24
ConfigureWithoutCarrier=yes
NET
    systemctl enable systemd-networkd
    pveversion -v | head -5
    apt-get clean
    fstrim -av || true
    ;;
esac
