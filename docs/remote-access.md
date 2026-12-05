# 원격으로 tdd-interview 붙기

이 문서만 원격 접속을 다룹니다. 인터뷰/에이전트 동작은 바뀌지 않습니다.

기본 경로는 **Tailscale SSH** 입니다. 클래식 `sshd`는 Tailscale IPv4에만 listen 하며, 암호 로그인은 꺼져 있습니다. 공개 `0.0.0.0:22` 는 쓰지 않습니다.

## 밖에서 붙는 명령

원격 기기에 Tailscale 앱을 설치하고 같은 tailnet에 로그인한 뒤:

```bash
ssh -t changjoon@<tailscale-name> -- tdd-remote
ssh -t changjoon@<tailscale-name> -- tdd-remote --cwd /path/to/increment
ssh -t changjoon@<tailscale-name> -- tdd-remote /resume
```

`<tailscale-name>` 은 `tailscale status` 의 MagicDNS 이름입니다 (보통 호스트명 `changjoon`). `tdd-remote` 는 tmux 세션 `tdd` 를 만들거나 붙인 다음 `tdd-interview` 에 인자를 그대로 넘깁니다.

같은 머신에서: `tdd-interview remote` 도 헬퍼를 exec 합니다.

## 최초 Tailscale 로그인 (이 머신에서 한 번)

구현체가 브라우저 로그인을 대신하지 않습니다. 이 WSL에서:

```bash
sudo tailscale up --ssh
```

`--accept-dns` 는 넣지 마세요 (WSL resolver를 바꿀 수 있습니다). 터미널에 나온 URL을 브라우저에서 열어 이 기기를 tailnet에 붙입니다.

로그인이 끝난 뒤 Tailscale IPv4가 생기면 클래식 sshd를 그 주소에만 바인드합니다:

```bash
sudo systemctl start sshd-tailscale-bind.service
```

원격 기기에도 Tailscale을 설치하고 같은 계정/tailnet으로 로그인합니다.

## 선택: 사용자가 준 pubkey

키를 만들거나 `authorized_keys` 를 추측해서 넣지 않습니다. Tailscale SSH가 기본입니다.

클래식 키 로그인을 쓰려면 **사용자가 준 공개키만** 추가합니다:

```bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
echo 'ssh-ed25519 AAAA... comment' >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

그다음 `sudo systemctl start sshd-tailscale-bind` 로 sshd가 Tailscale IP에만 listen 하는지 확인합니다.

## Windows keep-alive

WSL2는 Windows가 켜져 있어도 유휴 시 꺼질 수 있습니다.

1. `%USERPROFILE%\.wslconfig` 에 `vmIdleTimeout=-1` 을 넣습니다 (다른 키는 유지). **WSL을 한 번 재시작**해야 적용됩니다. 이 세션을 끊지 않으려면 나중에 `wsl --shutdown` 후 다시 여세요.
2. 로그온 시 WSL을 깨우는 Scheduled Task:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/register-wsl-keepalive.ps1
```

수동 한 줄 (스크립트 등록이 실패했을 때):

```powershell
schtasks /Create /TN wsl-tdd-interview-keepalive /SC ONLOGON /TR "wsl.exe -d Ubuntu-24.04 -u changjoon --exec /bin/true" /F
```

## 끊긴 뒤 tmux 재개

같은 명령으로 다시 붙으면 세션 `tdd` 에 attach 됩니다:

```bash
ssh -t changjoon@<tailscale-name> -- tdd-remote
```

이미 그 tmux 안에 있으면 헬퍼는 `tdd-interview` 만 실행합니다.

## 한계

- Windows가 절전하면 “항상 켜짐” 가정이 깨집니다. 호스트 절전을 끄세요.
- Tailscale 키/세션은 만료될 수 있습니다. 그때 이 머신에서 `sudo tailscale up --ssh` 를 다시 합니다.
- Cursor SDK 로그인(`~/.cursor/sdk/auth.json`)은 **이 머신에** 있어야 합니다. 원격에서 `tdd-interview login` 브라우저를 열기는 어렵습니다.
- `~/.local/bin` 이 원격 세션 PATH에 있어야 `tdd-interview` 가 보입니다. 헬퍼가 세션 안으로 PATH를 넣습니다.
