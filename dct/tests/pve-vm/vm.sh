#!/usr/bin/env bash
# Disposable Proxmox VE 9 test VM on a CI runner with KVM.
#   vm.sh image DIR        build DIR/pve.qcow2: Debian 13 cloud image + Proxmox VE (cached by CI)
#   vm.sh start DIR        boot DIR/pve.qcow2 as a throwaway overlay, wait for SSH
#   vm.sh ssh DIR CMD...   run a command in the VM as root
#   vm.sh stop DIR
# The VM uses QEMU user networking; the runner is 10.0.2.2 from inside the VM.
set -Eeuo pipefail
action=$1 dir=$(realpath -m "$2"); shift 2
mkdir -p "$dir"
key=$dir/id_ed25519
SSH=(ssh -i "$key" -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=10 -o ServerAliveInterval=15 root@127.0.0.1)
here=$(dirname "$(realpath "${BASH_SOURCE[0]}")")

boot() {
    local disk=$1
    qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 10240 -display none -serial "file:$dir/console.log" -monitor none \
        -drive "file=$disk,if=virtio,cache=unsafe,discard=unmap" ${2:+-drive "file=$2,if=virtio,format=raw,readonly=on"} \
        -netdev user,id=n0,hostfwd=tcp:127.0.0.1:2222-:22,hostfwd=tcp:127.0.0.1:8006-:8006 -device virtio-net-pci,netdev=n0 \
        -pidfile "$dir/qemu.pid" -daemonize
}

wait_ssh() {
    for _ in $(seq 1 180); do
        if "${SSH[@]}" true 2>/dev/null; then return 0; fi
        sleep 5
    done
    echo 'VM did not become reachable; console tail:' >&2; tail -50 "$dir/console.log" >&2; return 1
}

shutdown_vm() {
    "${SSH[@]}" 'systemctl poweroff' 2>/dev/null || true
    for _ in $(seq 1 60); do [[ -e /proc/$(cat "$dir/qemu.pid" 2>/dev/null || echo 0) ]] || return 0; sleep 2; done
    kill "$(cat "$dir/qemu.pid")" 2>/dev/null || true
}

case $action in
image)
    [[ -f $key ]] || ssh-keygen -q -t ed25519 -N '' -f "$key"
    curl -fsSL --retry 5 -o "$dir/base.qcow2" https://cloud.debian.org/images/cloud/trixie/latest/debian-13-genericcloud-amd64.qcow2
    qemu-img convert -O qcow2 "$dir/base.qcow2" "$dir/pve.qcow2" && rm "$dir/base.qcow2"
    qemu-img resize "$dir/pve.qcow2" 32G
    cat > "$dir/user-data" <<UD
#cloud-config
hostname: pve
fqdn: pve.dct.test
manage_etc_hosts: false
disable_root: false
ssh_pwauth: false
users:
  - name: root
    ssh_authorized_keys: ["$(cat "$key.pub")"]
bootcmd:
  - [sh, -c, 'printf "127.0.0.1 localhost\n10.0.2.15 pve.dct.test pve\n" > /etc/hosts']
UD
    printf 'instance-id: pve-test\nlocal-hostname: pve\n' > "$dir/meta-data"
    cloud-localds "$dir/seed.img" "$dir/user-data" "$dir/meta-data"
    boot "$dir/pve.qcow2" "$dir/seed.img"
    wait_ssh
    "${SSH[@]}" 'bash -s stage1' < "$here/provision.sh"
    "${SSH[@]}" 'systemctl reboot' || true
    sleep 20; wait_ssh
    "${SSH[@]}" 'bash -s stage2' < "$here/provision.sh"
    shutdown_vm
    rm -f "$dir/seed.img"
    ;;
start)
    qemu-img create -q -f qcow2 -F qcow2 -b "$dir/pve.qcow2" "$dir/run.qcow2"
    boot "$dir/run.qcow2"
    wait_ssh
    ;;
ssh) "${SSH[@]}" "$@" ;;
wait) wait_ssh ;;
copy) scp -i "$key" -P 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -r "$1" "root@127.0.0.1:$2" ;;
stop) shutdown_vm ;;
*) echo "unknown action $action" >&2; exit 2 ;;
esac
