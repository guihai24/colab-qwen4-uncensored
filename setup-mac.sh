#!/bin/bash
# Qwen4 Colab 一次性安装: colab CLI + LiteLLM + SSH 隧道配置
set -e
cd "$(dirname "$0")"
chmod +x qwen4-up.sh qwen4-down.sh setup-mac.sh 启动Qwen4.command 关闭Qwen4.command
xattr -dr com.apple.quarantine . 2>/dev/null || true

command -v uv >/dev/null || { echo "请先安装 uv: https://docs.astral.sh/uv/getting-started/installation/"; exit 1; }
echo "==> 安装 google-colab-cli"
# 本机接口检查基线: google-colab-cli 0.8.1 / LiteLLM 1.113.3；未做 GPU 验收。
uv tool install --force 'google-colab-cli>=0.8.1'
echo "==> 安装 LiteLLM (Claude Code 协议翻译)"
uv tool install --force 'litellm[proxy]>=1.113.3'
export PATH="$(uv tool dir --bin):$PATH"

echo "==> SSH 密钥 (没有才生成)"
mkdir -p ~/.ssh && chmod 700 ~/.ssh
[ -f ~/.ssh/id_ed25519 ] || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519

echo "==> SSH 隧道配置 ~/.ssh/config"
touch ~/.ssh/config && chmod 600 ~/.ssh/config
if ! grep -q "Host colab-qwen4" ~/.ssh/config; then
cat >> ~/.ssh/config <<'EOF'

Host colab-qwen4
    HostName colab
    User root
    ProxyCommand colab ssh --proxy-mode -s qwen4
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
    ServerAliveInterval 30
EOF
echo "已追加 colab-qwen4 配置"
else
echo "colab-qwen4 配置已存在, 跳过"
fi

echo ""
echo "==> 最后一步: 授权 Google 账号 (会打开浏览器, 请选择你的 Google AI Pro 账号)"
colab usage
echo ""
echo "✅ 安装完成。以后用法:"
echo "   开机部署:  双击「启动Qwen4.command」或 ./qwen4-up.sh"
echo "   用完关机:  双击「关闭Qwen4.command」或 ./qwen4-down.sh"
