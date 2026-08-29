#!/usr/bin/env bash
# Ordered host install: sshd drop-in and mask first, then packages.
# Does not run `tailscale up` (browser login is the user's).
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Run as root: sudo $0" >&2
  exit 1
fi

HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "${HERE}/.." && pwd)"
export DEBIAN_FRONTEND=noninteractive

mkdir -p /etc/ssh/sshd_config.d
install -m 0644 "${REPO_ROOT}/scripts/sshd-tailscale-only.conf" \
  /etc/ssh/sshd_config.d/99-tailscale-only.conf

# Ubuntu postinst must not leave 0.0.0.0:22 up.
systemctl mask ssh.service ssh.socket sshd.service 2>/dev/null || true

apt-get update
apt-get install -y openssh-server

if ! command -v tailscale >/dev/null 2>&1; then
  curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg \
    | tee /usr/share/keyrings/tailscale-archive-keyring.gpg >/dev/null
  curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list \
    | tee /etc/apt/sources.list.d/tailscale.list >/dev/null
  apt-get update
  apt-get install -y tailscale
fi

install -m 0755 "${REPO_ROOT}/scripts/sshd-bind-tailscale.sh" \
  /usr/local/sbin/sshd-bind-tailscale
install -m 0644 "${REPO_ROOT}/scripts/sshd-tailscale-bind.service" \
  /etc/systemd/system/sshd-tailscale-bind.service

if [ ! -e /usr/local/bin/tdd-remote ]; then
  install -d /usr/local/bin
  ln -sfn "${REPO_ROOT}/scripts/tdd-remote.sh" /usr/local/bin/tdd-remote
fi

systemctl daemon-reload
systemctl enable tailscaled
systemctl start tailscaled

# Classic sshd stays down until a Tailscale IP exists. Keep ssh.socket masked.
systemctl unmask ssh.service 2>/dev/null || true
systemctl disable ssh.service 2>/dev/null || true
systemctl stop ssh.service 2>/dev/null || true
systemctl mask ssh.socket
systemctl disable --now ssh.socket 2>/dev/null || true

systemctl enable sshd-tailscale-bind.service
systemctl start sshd-tailscale-bind.service || true
