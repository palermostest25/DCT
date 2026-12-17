#!/usr/bin/env bash
# Integration scenarios, run as root inside a disposable Proxmox VE VM.
#   scenarios.sh SITE_URL RUNTIME START
# START=deb:    fresh node, DCT installer with the Original channel, then the Updates window to Enhanced.
# START=script: node installed with upstream's own install.sh, then the DCT installer takes it over.
# Each step prints "PASS <name>" or stops with "FAIL <name>". The runner collects the log.
set -Eeuo pipefail
SITE=$1 RUNTIME=${2:-rootless} START=${3:-deb}
NODE=$(hostname -s)
VMID=150
export DEBIAN_FRONTEND=noninteractive
step() { echo; echo "=== $*"; CURRENT="$*"; }
pass() { echo "PASS $CURRENT"; }
diagnostics() {
    echo '--- diagnostics'
    journalctl -n 120 --no-pager -o short-precise 2>/dev/null | grep -v 'pam_unix\|sshd' || true
    tail -n 60 /var/log/betterdocker/*.log 2>/dev/null || true
    pvesh get "/nodes/$NODE/tasks" --limit 5 --output-format json 2>/dev/null | jq -r '.[] | "\(.upid) \(.status)"' || true
    echo '--- end diagnostics'
}
trap 'echo "FAIL ${CURRENT:-setup} (line $LINENO)"; diagnostics' ERR
# Run a pvesh command that starts a task, keeping its output, and wait for the task.
run_task() {
    local out; out=$(mktemp)
    if ! "$@" --output-format json >"$out" 2>&1; then cat "$out"; return 1; fi
    local upid; upid=$(grep -o '"UPID:[^"]*"' "$out" | tail -1 | tr -d '"')
    [[ -n $upid ]] || { echo "no task id in output:"; cat "$out"; return 1; }
    wait_task "$upid"
}

version() { dpkg-query -W -f='${Version}' proxmox-betterdockers; }
wait_task() {
    local upid=$1
    for _ in $(seq 1 360); do
        local status; status=$(pvesh get "/nodes/$NODE/tasks/$upid/status" --output-format json)
        if [[ $(jq -r .status <<<"$status") == stopped ]]; then
            pvesh get "/nodes/$NODE/tasks/$upid/log" --limit 1000 --output-format json | jq -r '.[].t' | tail -60
            [[ $(jq -r .exitstatus <<<"$status") == OK ]] || { echo "task failed: $(jq -r .exitstatus <<<"$status")"; return 1; }
            return 0
        fi
        sleep 5
    done
    echo "task timed out: $upid"; return 1
}
guests() { dct list --output-format json | jq -c '[.[] | {vmid, status}] | sort_by(.vmid)'; }
integration_current() { python3 /usr/local/lib/betterdocker/patch.py status; systemctl is-active --quiet pveproxy pvedaemon; }

apt-get install -y -q jq >/dev/null
# pvestatd reports the node online shortly after boot; upstream's installer skips offline nodes.
for _ in $(seq 1 60); do
    [[ $(pvesh get /nodes --output-format json | jq -r --arg n "$NODE" '.[] | select(.node == $n) | .status') == online ]] && break
    sleep 5
done
[[ -d /sys/class/net/vmbr0/bridge ]] || { echo "FAIL setup: test bridge vmbr0 is missing"; ip -br link; exit 1; }
echo "Proxmox VE: $(pveversion)  kernel: $(uname -r)  runtime: $RUNTIME"

if [[ $START == script ]]; then
    step "Upstream install.sh installation ($RUNTIME)"
    upstream=$(curl -fsSL "$SITE/status.json" | jq -r '.channels.original["proxmox-betterdockers"]')
    curl -fsSL "https://raw.githubusercontent.com/GDLev/Dockers-for-PVE/v$upstream/install.sh" | bash -s -- install --runtime="$RUNTIME" --yes
    if dpkg-query -W proxmox-betterdockers 2>/dev/null; then exit 1; fi
    python3 /usr/local/lib/betterdocker/patch.py status
else
    step "Fresh installation from the Original channel ($RUNTIME)"
    curl -fsSL "$SITE/install.sh" | DCT_REPOSITORY="$SITE/apt" bash -s -- --channel=original --runtime="$RUNTIME" --yes
    [[ $(version) != *+dct* ]]
    dct-distribution status
fi
integration_current
pvesh get "/nodes/$NODE/docker" --diagnostics 1 --output-format json | jq -c '.[0] | {addon, runtime, integration}'
pass

step 'Create and start a DCT workload'
deployment=$(jq -nc --arg c "$(printf 'services:\n  web:\n    image: busybox:1.36\n    command: ["sh", "-c", "mkdir -p /data && echo dct > /data/marker && exec httpd -f -p 8080 -h /data"]\n')" \
    --argjson id $VMID '{vmid: $id, name: "dct-smoke", mode: "compose", compose: $c, bridge: "vmbr0", ipv4mode: "none"}')
run_task pvesh create "/nodes/$NODE/docker" --deployment "$deployment" --start 1
for _ in $(seq 1 30); do [[ $(guests) == *'"running"'* ]] && break; sleep 5; done
BEFORE=$(guests); echo "guests: $BEFORE"
[[ $BEFORE == *'"running"'* ]]
pass

if [[ $START == script ]]; then
    step 'DCT installer takes over the upstream script installation'
    curl -fsSL "$SITE/install.sh" | DCT_REPOSITORY="$SITE/apt" bash -s -- --dry-run | tee /tmp/dry
    grep -q "installed by upstream's install.sh" /tmp/dry
    curl -fsSL "$SITE/install.sh" | DCT_REPOSITORY="$SITE/apt" bash -s -- --yes
    [[ $(version) == *+dct* ]]
    integration_current
    [[ $(guests) == "$BEFORE" ]]
    pass
else
    step 'Proxmox VE Updates window lists the enhanced package'
    dct-distribution channel enhanced
    run_task pvesh create "/nodes/$NODE/apt/update"
    pvesh get "/nodes/$NODE/apt/update" --output-format json | jq -r '.[] | "\(.Package) \(.OldVersion) -> \(.Version)"' | tee /tmp/updates
    grep -q '^proxmox-betterdockers .* -> .*+dct' /tmp/updates
    pass

    step 'Upgrade as the Upgrade button does (apt-get dist-upgrade)'
    apt-get -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold dist-upgrade
    [[ $(version) == *+dct* ]]
    integration_current
    [[ $(guests) == "$BEFORE" ]]
    pass
fi

step 'Distribution API reports the enhanced build'
pvesh get "/nodes/$NODE/dct" --output-format json | jq -c '{distribution, installed, channel, compatibility}'
pass

step 'Switch to Original DCT through the Proxmox VE API (the panel button)'
plan=$(pvesh get "/nodes/$NODE/dct/plan" --target original --output-format json)
jq . <<<"$plan"
[[ $(jq -r .ready <<<"$plan") == true ]]
run_task pvesh create "/nodes/$NODE/dct/switch" --target original --plan "$(jq -r .plan_id <<<"$plan")"
[[ $(version) != *+dct* ]]
integration_current
[[ $(guests) == "$BEFORE" ]]
pass

step 'The original build serves no DCT panel API'
if pvesh get "/nodes/$NODE/dct/plan" --target original >/dev/null 2>&1; then
    echo 'plan endpoint should be gone with the original build'; false
fi
pass

step 'Switch back to enhanced with the one-line installer'
curl -fsSL "$SITE/install.sh" | DCT_REPOSITORY="$SITE/apt" bash -s -- --channel=enhanced --yes
[[ $(version) == *+dct* ]]
integration_current
[[ $(guests) == "$BEFORE" ]]
pass

step 'Installer is idempotent and has a dry run'
curl -fsSL "$SITE/install.sh" | DCT_REPOSITORY="$SITE/apt" bash -s -- --dry-run | tee /tmp/dry
grep -q 'Dry run: nothing was changed' /tmp/dry
curl -fsSL "$SITE/install.sh" | DCT_REPOSITORY="$SITE/apt" bash -s -- --yes
[[ $(version) == *+dct* ]]
dct-distribution doctor
pass

step 'Reboot persistence'
touch /root/.dct-before-reboot
echo REBOOT
