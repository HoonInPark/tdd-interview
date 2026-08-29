#!/usr/bin/env bash
# Start classic sshd only after a Tailscale IPv4 exists, bound to that address.
# Bounded wait. No-op (exit 0) if still logged out — Tailscale SSH is the default.
set -euo pipefail

DROPIN="/etc/ssh/sshd_config.d/99-tailscale-only.conf"
WAIT_SECS=60
SLEEP_SECS=2

if [ "$(id -u)" -ne 0 ]; then
  echo "sshd-bind-tailscale must run as root." >&2
  exit 1
fi

mkdir -p /etc/ssh/sshd_config.d

# Socket activation listens on 0.0.0.0:22. Keep it off.
systemctl stop ssh.socket 2>/dev/null || true
systemctl mask ssh.socket 2>/dev/null || true

is_ipv4_addr() {
  local val="$1"
  case "${val}" in
    */*) return 1 ;;
  esac
  local IFS=.
  set -- ${val}
  if [ "$#" -ne 4 ]; then
    return 1
  fi
  local octet
  for octet in "$1" "$2" "$3" "$4"; do
    case "${octet}" in
      ''|*[!0-9]*) return 1 ;;
    esac
    if [ "${octet}" -gt 255 ]; then
      return 1
    fi
  done
  return 0
}

read_ts_ipv4() {
  if ! command -v tailscale >/dev/null 2>&1; then
    return 0
  fi
  tailscale ip -4 2>/dev/null || true
}

elapsed=0
ts_ip="$(read_ts_ipv4)"
while [ -z "${ts_ip}" ] && [ "${elapsed}" -lt "${WAIT_SECS}" ]; do
  sleep "${SLEEP_SECS}"
  elapsed=$((elapsed + SLEEP_SECS))
  ts_ip="$(read_ts_ipv4)"
done

if [ -z "${ts_ip}" ]; then
  echo "No Tailscale IPv4 yet; leaving classic sshd stopped." >&2
  systemctl stop ssh.service 2>/dev/null || true
  exit 0
fi

if ! is_ipv4_addr "${ts_ip}"; then
  echo "Rejecting Tailscale address (need a single IPv4, not CIDR): ${ts_ip}" >&2
  systemctl stop ssh.service 2>/dev/null || true
  exit 1
fi

cat > "${DROPIN}" << EOF
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
ListenAddress ${ts_ip}
EOF

systemctl unmask ssh.service 2>/dev/null || true
systemctl disable ssh.service 2>/dev/null || true
systemctl restart ssh.service
