#!/usr/bin/env bash
# DCT installer: configures the signed DCT APT repository and installs Dockers for PVE
# from it. Safe to run again: it repairs the repository configuration and never removes
# containers, Compose stacks, volumes or unrelated Docker configuration.
#
#   curl -fsSL https://palermostest25.github.io/DCT/install.sh | bash
#   curl -fsSL https://palermostest25.github.io/DCT/install.sh | bash -s -- --dry-run
#
# Options:
#   --channel=enhanced|original|experimental   update channel (default: enhanced, or the current one)
#   --runtime=rootless|rootful                 Docker runtime for a new installation (default: rootless)
#   --inspect                                  report what is installed, change nothing
#   --dry-run                                  show the plan, change nothing
#   --repo-only                                configure the repository only, install nothing
#   --yes                                      do not ask for confirmation
set -Eeuo pipefail
umask 022

SITE='https://palermostest25.github.io/DCT'
REPOSITORY="${DCT_REPOSITORY:-$SITE/apt}"
KEY_FINGERPRINT='D963CFE5BFC59E8C3EE19896ED1B849FAEE965E0'
KEYRING=/usr/share/keyrings/dct-archive-keyring.gpg
SOURCES=/etc/apt/sources.list.d/dct.sources
PACKAGE=proxmox-betterdockers

main() {
    local channel='' runtime='' mode=install assume_yes=0
    for option in "$@"; do
        case "$option" in
            --channel=enhanced|--channel=original|--channel=experimental) channel=${option#--channel=} ;;
            --runtime=rootless|--runtime=rootful) runtime=${option#--runtime=} ;;
            --inspect) mode=inspect ;;
            --dry-run) mode=dry-run ;;
            --repo-only) mode=repo-only ;;
            --yes|-y) assume_yes=1 ;;
            -h|--help) sed -n '2,18p' "${BASH_SOURCE[0]:-/dev/stdin}" 2>/dev/null | sed 's/^# \{0,1\}//'; return 0 ;;
            *) fail "Unknown option: $option (see --help)" ;;
        esac
    done
    [[ $EUID -eq 0 ]] || fail 'Run as root on a Proxmox VE node.'
    command -v pveversion >/dev/null || fail 'This is not a Proxmox VE node (pveversion not found).'
    . /etc/os-release
    [[ ${ID:-} == debian && ${VERSION_CODENAME:-} == trixie ]] || fail "Proxmox VE 9 on Debian 13 is required (found ${PRETTY_NAME:-unknown})."

    # ---- inspect ------------------------------------------------------------------
    local installed='' status='' script_install=0 current_channel='' runtime_mode='' dcts=0 nodes=1 docker_version=''
    status=$(dpkg-query -W -f='${db:Status-Status}' "$PACKAGE" 2>/dev/null || true)
    [[ $status == installed ]] && installed=$(dpkg-query -W -f='${Version}' "$PACKAGE")
    [[ -n $status && $status != installed && $status != not-installed && $status != config-files ]] &&
        fail "$PACKAGE is in dpkg state '$status'. Finish or repair the interrupted installation first: apt-get -f install (see docs/recovery.md)."
    if [[ -z $installed && -f /usr/share/perl5/PVE/API2/BetterDocker.pm ]]; then script_install=1; fi
    if [[ -f $SOURCES ]]; then
        current_channel=$(sed -n 's/^Suites:[[:space:]]*//p' "$SOURCES" | awk '{print ($2=="experimental") ? "experimental" : $1}')
    fi
    if [[ -f /etc/betterdocker/runtime.json ]]; then
        runtime_mode=$(python3 -c 'import json;print(json.load(open("/etc/betterdocker/runtime.json")).get("mode",""))' 2>/dev/null || true)
    fi
    if [[ -d /etc/pve/betterdocker/ids ]]; then dcts=$(find /etc/pve/betterdocker/ids -maxdepth 1 -name '*.json' | wc -l); fi
    if [[ -f /etc/pve/.members ]]; then
        nodes=$(python3 -c 'import json;print(len(json.load(open("/etc/pve/.members")).get("nodelist",{})) or 1)' 2>/dev/null || echo 1)
    fi
    command -v dockerd >/dev/null && docker_version=$(dockerd --version 2>/dev/null | sed 's/Docker version \([^,]*\).*/\1/')
    channel=${channel:-${current_channel:-enhanced}}
    if [[ -n $runtime_mode && -n $runtime && $runtime != "$runtime_mode" ]]; then
        fail "This node already uses the $runtime_mode runtime. Converting runtimes is a separate maintenance task (see upstream's Runtime migration)."
    fi
    runtime=${runtime_mode:-${runtime:-rootless}}

    local kind
    if [[ -n $installed ]]; then
        case $installed in *+dct*~exp*) kind="experimental DCT $installed" ;; *+dct*) kind="enhanced DCT $installed" ;; *) kind="original Dockers for PVE package $installed" ;; esac
    elif (( script_install )); then
        kind="original Dockers for PVE, installed by upstream's install.sh ($(sed -n "s/^VERSION = '\(.*\)'/\1/p" /var/lib/betterdocker/installer/source/scripts/dctlib/version.py 2>/dev/null || echo unknown version))"
    else
        kind='nothing (new installation)'
    fi
    echo "DCT installer — node $(hostname -s)"
    echo "  Proxmox VE:       $(pveversion | cut -d/ -f2) (kernel $(uname -r))"
    echo "  Installed:        $kind"
    echo "  Docker runtime:   ${runtime_mode:-not configured} ${docker_version:+(Docker $docker_version)}"
    echo "  DCTs in cluster:  $dcts      Cluster nodes: $nodes"
    echo "  APT channel:      ${current_channel:-not configured} -> $channel"
    [[ $mode == inspect ]] && return 0

    echo
    echo 'Plan:'
    echo "  1. Install the DCT repository signing key ($KEY_FINGERPRINT) and $SOURCES ($channel)."
    echo '  2. apt-get update, then install dct-distribution (repository, release trust and the DCT panel API).'
    if [[ $mode != repo-only ]]; then
        if [[ -z $installed && $script_install == 0 ]]; then
            echo "  3. Prepare Docker for the $runtime runtime with upstream's own docker-install.sh from the package."
            echo "  4. apt-get install $PACKAGE (Proxmox VE integration is applied by the package)."
        elif [[ -n $installed && $installed != *+dct* && $channel != original ]]; then
            echo "  3. apt-get install $PACKAGE from the $channel channel. The PVE integration is reapplied; containers keep running."
        elif (( script_install )); then
            echo "  3. apt-get install $PACKAGE: APT takes over the existing installation (runtime $runtime kept); containers keep running."
        else
            echo "  3. apt-get install $PACKAGE (upgrade if the channel has a newer version)."
        fi
    fi
    (( nodes > 1 )) && echo "  This changes this node only. Run the installer on every cluster node, one node at a time."
    [[ $mode == dry-run ]] && { echo; echo 'Dry run: nothing was changed.'; return 0; }
    if [[ -n $installed && $installed == *+dct* && $channel == original ]]; then
        echo; echo 'To switch an enhanced installation to the original packages use: dct-distribution switch original'
        echo 'or the "Switch to Original DCT" button (Node -> DCT). This installer only configures the channel.'
        mode=repo-only
    fi
    if (( ! assume_yes )); then
        if [[ -r /dev/tty ]]; then
            read -r -p 'Continue? [y/N] ' answer </dev/tty
            [[ $answer == [yY]* ]] || { echo 'Cancelled. Nothing was changed.'; return 1; }
        else
            fail 'No terminal for confirmation: review with --dry-run, then rerun with --yes.'
        fi
    fi

    # ---- repository -----------------------------------------------------------------
    export DEBIAN_FRONTEND=noninteractive
    local work; work=$(mktemp -d /tmp/dct-install.XXXXXXXX); trap "rm -rf -- '$work'" EXIT
    base64 -d > "$work/keyring.gpg" <<'KEYRING'
mQINBGsjZt8BEACnKnBk32expinxPG35D1dLqJMmmpBC7G0eNTnCflX8XZ83r/e4OPmKAe3jxIoo
g3x+8NcAYjHU82/Ig7lr11QTer1GKAMwmXrKEP1PziHJ6uqu0qdReVsfck/jngza0zNPm5f9bXyo
Qd/3pOEgLTllTPC8lKCi5GyG5WY0CQwO+8N0Ep5T+fiC5GRkivcllAsEcIobqdgTo/QQv103IYM0
8eRAEiNRJBe/Lj8hBeuBI7V3G0m13qB3VS7ldTVaWFC1SBn3watLXsqoDSZKpyyLIwr0nDMnHB3j
Dr7yMauJbbDyzH3DjyHj3wiEiq6YWUhibuJ8JbUV2SVKsFT3EAHlMd8P2BFWTf/qKcmObT5U8xeX
EpGGm8wLD4n+rRfU9YH17JMhQCeuRHM4+fG0fdIUi7il0WMSoDzYIFGTKMdl2F/H1TwpusnOh0eT
8gJqWCXVSVmTs5fbBrLxVWk154dDkGXyZvp9w23Pho3IdapSyRYrJDpiM9EhTAX+Bedm6J+hED64
cGPfGG65SPbqrBatDvC5u2LkKZNN6b4j6YsgsDXBu4VyOwpMHsMrS2IfeFNdbP8m32yg/jICQ4H/
71w1B96qXzW4K3S3WV/E7nOPYN1iLKKqo4rZjIAW7c5BT+Ln7gnCWECtFg48XWSZRl/q0doL1VOa
RzYuymq5VxLEfQARAQABtD5EQ1QgQVBUIFJlcG9zaXRvcnkgU2lnbmluZyBLZXkgKGdpdGh1Yi5j
b20vcGFsZXJtb3N0ZXN0MjUvRENUKYkCVAQTAQoAPhYhBNljz+W/xZ6MPuGYlu0bhJ+u6WXgBQJr
I2bfAhsDBQkFo5qABQsJCAcCBhUKCQgLAgQWAgMBAh4BAheAAAoJEO0bhJ+u6WXg/+UP/i6O/ZJC
Oxj7H1wHcrZ01FmWQ/j+lj52XCtsKWymj2byTZ4LSscd6z3nvbtZ7OAzuWDFSl8SyZy5cnJVYvsy
09Q+shP/g9rwB9oLVN49otg7AFyP829xl/KklmJBAOLUqnOI//HSbGIdAVwcX+1TxRVsZxAjLnos
HNuwXCRpFOpEqrxTEI9saJ4p44HwzNaHx6iMqWZdJndBdRsHJxQa9DnbZUYefC6booIIlslEorOP
a7J6CNYOM/pjyhYN5/a7w9xDmLh8dLafC/sULyyH7EbI7FVjxfymqfjH89TFWHfjNM3vU54XFviw
rsTiuNXN7mOtNOEvclfbz3hir7fujHlIKhKzrhujuiMgExQMT/HsO2TFHCUgpM2zQpt96dBFAUrO
CC47whw7KIRdryKlvPXJakpANAbcQ0thZZQfzy8QFiMs/qJV1VKwIFOUPQuHsB9jOvJ3QZOD0W0V
k/Z5d5nStrVdR6StLB9qEJr7xF2ug5fUHFDubGN3DoYOvF/75eX/c/dIcsNnGnYC65qDVuf2grP0
2GdTDXSy3h2E5ASTzomuYD2MlAglq36lXixNGB3mwbKLeSeuBhquN5P/y70GNZVoiuFYE25H5fD3
Vl0a9S0a2/NGaWKs3B/6/c/LsslJlJ/oY5mT6ElwwmxlmkZummjPtzOZqxI1bf+V/kMB
KEYRING
    local actual
    actual=$(gpg --show-keys --with-colons "$work/keyring.gpg" 2>/dev/null | awk -F: '/^fpr/{print $10; exit}' || true)
    if [[ -n $actual && $actual != "$KEY_FINGERPRINT" ]]; then fail 'Embedded repository key does not match its fingerprint.'; fi
    install -m 0644 "$work/keyring.gpg" "$KEYRING"
    cat > "$SOURCES.dct-new" <<SRC
# Managed by dct-distribution. Change the channel with: dct-distribution channel <name>
# DCT is an independent distribution of Dockers for PVE. The "original" suite mirrors
# unmodified upstream packages; it is not an official upstream repository.
Types: deb
URIs: $REPOSITORY
Suites: $([[ $channel == experimental ]] && echo 'enhanced experimental' || echo "$channel")
Components: main
Signed-By: $KEYRING
SRC
    mv "$SOURCES.dct-new" "$SOURCES"
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y dct-distribution
    apt-mark manual dct-distribution >/dev/null
    dct-distribution channel "$channel" ${DCT_REPOSITORY:+--repository="$DCT_REPOSITORY"} >/dev/null
    [[ $mode == repo-only ]] && { echo "Repository configured ($channel). Updates now appear in Proxmox VE: Node -> Updates."; return 0; }

    # ---- package --------------------------------------------------------------------
    if [[ -z $installed && $script_install == 0 ]]; then
        # Same preparation as upstream's installer: rootful keeps the PVE forwarding policy,
        # rootless masks the host-root daemon before Docker is installed.
        (cd "$work" && apt-get -o DPkg::Lock::Timeout=120 download "$PACKAGE")
        dpkg-deb -x "$work"/${PACKAGE}_*.deb "$work/payload"
        bash "$work/payload/opt/betterdocker/scripts/docker-install.sh" "$runtime"
        echo "$PACKAGE $PACKAGE/runtime select $runtime" | debconf-set-selections
    fi
    local allow=()
    # An original package that is not DCT-built has an equal upstream version: allow that one replacement.
    [[ -n $installed && $installed != *+dct* ]] && allow=(--allow-downgrades)
    apt-get -o DPkg::Lock::Timeout=120 install -y "${allow[@]}" "$PACKAGE"
    apt-mark manual "$PACKAGE" >/dev/null
    echo
    dct-distribution status || true
    echo
    echo 'Done. Reload the Proxmox VE web interface (Ctrl+Shift+R). Future updates: Node -> Updates -> Refresh -> Upgrade.'
}

fail() { echo "DCT installer: $*" >&2; exit 1; }

main "$@"
