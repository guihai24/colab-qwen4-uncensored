#!/bin/bash
# macOS Bash 3.2 compatible; default model 8080 / Claude Code 4000.
set -Ee -o pipefail
cd "$(dirname "$0")"
PROJECT_DIR=$(pwd -P)
RUNTIME="$PROJECT_DIR/scripts/qwen4_runtime.py"
runtime() { python3 "$RUNTIME" "$@"; }

for tool in python3 colab ssh curl litellm; do
  command -v "$tool" >/dev/null || { echo "❌ 缺少 $tool，请先运行 bash setup-mac.sh"; exit 1; }
done

SESSION_SOURCE=none
MODEL_PORT=8080
CC_PORT=4000
SSH_PID=0
LITELLM_PID=0
ACTIVE_PID=0
LOCAL_CLEANUP=0
runtime lock "$$" || exit 1
trap 'runtime unlock "$$" || true' EXIT

save_state() {
  runtime save "$SESSION_SOURCE" "$MODEL_PORT" "$CC_PORT" "$SSH_PID" "$LITELLM_PID"
}

failure() {
  local code=$1
  local reason=$2
  local answer=""
  trap - ERR INT TERM
  set +e
  echo ""
  echo "❌ $reason"
  if [ "$ACTIVE_PID" -gt 1 ]; then
    runtime stop-child "$ACTIVE_PID" "$$" || echo "⚠️ 无法停止本次 Colab CLI 子进程，请检查进程状态"
  fi
  if [ "$LOCAL_CLEANUP" = 1 ]; then
    runtime stop-local || echo "⚠️ 本地进程清理失败，请检查 ssh.log / litellm.log"
  fi
  if [ "$SESSION_SOURCE" != none ]; then
    echo "⚠️⚠️ Colab 机器可能仍在运行并持续计费（消耗 CU）！"
    echo "   保留可重试并复用下载/编译缓存。释放命令: colab stop -s qwen4"
    echo "   或双击「关闭Qwen4」，并用 colab usage 检查。"
    if [ "$SESSION_SOURCE" = new ] && [ -t 0 ] && [ -t 1 ]; then
      echo "选择: [1] 保留机器重试（默认，仍计费） / [2] 立即释放"
      printf "请输入 1/2，直接回车保留: "
      IFS= read -r answer || answer=""
      if [ "$answer" = 2 ]; then
        if colab stop -s qwen4; then
          runtime remove-state || true
          echo "✅ 已释放机器"
        else
          echo "❌ 释放机器失败！机器可能仍在计费。请执行 colab stop -s qwen4"
          code=1
        fi
      else
        echo "⚠️ 已保留机器，仍在计费；用完必须释放。"
      fi
    elif [ "$SESSION_SOURCE" = reused ]; then
      echo "⚠️ 本次复用已有会话，可能还有其他任务；不提供自动释放选项。"
    else
      echo "⚠️ 非交互或会话来源未确认，不自动释放；请手动检查并执行释放命令。"
    fi
  fi
  [ "$code" -ne 0 ] || code=1
  exit "$code"
}
trap 'failure $? "部署失败，请查看上方错误"' ERR
trap 'failure 130 "部署被 Ctrl+C 中断"' INT
trap 'failure 143 "部署被终止"' TERM

EXISTING=$(runtime active-local)
if [ -n "$EXISTING" ]; then
  echo "⚠️ 本项目连接正在运行: $EXISTING"
  echo "再次启动会断开现有 SSH / LiteLLM 连接，并重启模型；Claude Code 正在执行的任务可能中断。"
  if [ -t 0 ] && [ -t 1 ]; then
    printf "是否继续重启？[y/N]: "
    ANSWER=""
    IFS= read -r ANSWER || true
    case "$ANSWER" in
      y|Y|yes|YES) echo "已确认重启，随后将替换本项目连接。" ;;
      *) echo "已取消重启，保留现有连接。"; exit 1 ;;
    esac
  else
    echo "非交互环境无法确认重启，保留现有连接并退出。"
    exit 1
  fi
fi

echo "==> 开机前检查余额"
if USAGE=$(colab usage); then
  if BALANCE=$(printf '%s\n' "$USAGE" | runtime balance 2>/dev/null); then
    if runtime low-balance "$BALANCE"; then
      echo "⚠️ 当前余额仅 $BALANCE CU，低于 20 CU。"
      echo "可手动换账号: 先确认并释放当前账号的运行时，再执行 colab logout，然后 colab usage，在浏览器选择另一个账号。"
      if [ "$QWEN4_CONTINUE_LOW_BALANCE" = 1 ]; then
        echo "已显式确认继续使用当前账号。"
      elif [ -t 0 ] && [ -t 1 ]; then
        printf "是否继续用当前账号启动？[y/N]: "
        ANSWER=""
        IFS= read -r ANSWER || true
        case "$ANSWER" in y|Y|yes|YES) ;; *) echo "已取消，未启动新机器。"; exit 1 ;; esac
      else
        echo "非交互环境未确认继续，已取消启动。显式继续可设 QWEN4_CONTINUE_LOW_BALANCE=1。"
        exit 1
      fi
    fi
  else
    echo "⚠️ 无法确认余额，继续启动；请手动运行 colab usage。"
  fi
else
  echo "⚠️ 无法确认余额，继续启动；请检查授权与网络。"
fi

runtime stop-local
LOCAL_CLEANUP=1

pick_port() {
  local p=$1
  while [ "$p" -le 65535 ]; do
    if python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" "$p" 2>/dev/null; then
      echo "$p"
      return 0
    fi
    p=$((p + 1))
  done
  echo "没有可用本机端口" >&2
  return 1
}
MODEL_PORT=$(pick_port 8080)
CC_PORT=$(pick_port 4000)
if [ "$MODEL_PORT" != 8080 ]; then echo "⚠️ 8080 被占用, 模型接口改用端口 $MODEL_PORT"; fi
if [ "$CC_PORT" != 4000 ]; then echo "⚠️ 4000 被占用, Claude Code 接口改用端口 $CC_PORT"; fi

GPU=$(printenv GPU || printf L4)
echo "==> [1/5] 开 $GPU 机器 (会话名 qwen4, 抢不到每60秒重试, Ctrl+C 可取消)"
if colab status -s qwen4 >/dev/null 2>&1; then
  SESSION_SOURCE=reused
  echo "会话 qwen4 已存在, 直接复用 (如需换机器先双击「关闭Qwen4」)"
else
  SESSION_SOURCE=creating
  attempt=1
  until colab new -s qwen4 --gpu "$GPU"; do
    echo "第 $attempt 次没抢到 $GPU, 60 秒后重试... (请检查授权、余额和旧会话)"
    attempt=$((attempt + 1))
    sleep 60
  done
  SESSION_SOURCE=new
fi
save_state

echo "==> [2/5] 部署模型 (下载约36GB+编译, 首次约10-20分钟, 请耐心等)"
COLAB_ENV=()
for NAME in QWEN4_MODEL_REVISION QWEN4_LLAMA_COMMIT; do
  VALUE=$(printenv "$NAME" || true)
  if [ -n "$VALUE" ]; then COLAB_ENV+=(--env "$NAME=$VALUE"); fi
done
colab exec -s qwen4 --timeout 0 "${COLAB_ENV[@]}" -f "$PROJECT_DIR/Qwen4-35B-A3B-Colab.ipynb" < /dev/null &
ACTIVE_PID=$!
# wait is interruptible by a signal sent only to this shell PID.
wait "$ACTIVE_PID"
ACTIVE_PID=0

wait_ready() {
  local url=$1
  local label=$2
  local deadline=$(( $(runtime now) + 120 ))
  local remaining
  while true; do
    remaining=$(( deadline - $(runtime now) ))
    [ "$remaining" -gt 0 ] || { echo "❌ $label 就绪超时（120 秒）" >&2; return 1; }
    if curl --silent --show-error --fail --connect-timeout 2 --max-time "$(( remaining < 5 ? remaining : 5 ))" "$url" >/dev/null 2>&1; then
      echo "✅ $label 已就绪"
      return 0
    fi
    remaining=$(( deadline - $(runtime now) ))
    [ "$remaining" -gt 0 ] || { echo "❌ $label 就绪超时（120 秒）" >&2; return 1; }
    sleep "$(( remaining < 2 ? remaining : 2 ))"
  done
}

echo "==> [3/5] 开 SSH 隧道: 本机 127.0.0.1:$MODEL_PORT -> Colab 模型"
# Foreground SSH run in our background retains a reliable PID; no SSH -f fork.
nohup ssh -N -n -E "$PROJECT_DIR/ssh.log" \
  -o ControlMaster=no -o ControlPath=none -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
  -L "127.0.0.1:$MODEL_PORT:127.0.0.1:18080" colab-qwen4 \
  > "$PROJECT_DIR/ssh.log" 2>&1 < /dev/null &
SSH_PID=$!
save_state
wait_ready "http://127.0.0.1:$MODEL_PORT/health" "SSH 隧道与模型"
kill -0 "$SSH_PID" 2>/dev/null || failure 1 "SSH 隧道进程已退出，请查看 ssh.log"

echo "==> [4/5] 启动 LiteLLM 翻译层 (Claude Code 用, 端口 $CC_PORT)"
sed "s/127.0.0.1:8080/127.0.0.1:$MODEL_PORT/g" litellm-qwen4.yaml > litellm-qwen4.runtime.yaml
nohup litellm --config "$PROJECT_DIR/litellm-qwen4.runtime.yaml" --host 127.0.0.1 --port "$CC_PORT" \
  > "$PROJECT_DIR/litellm.log" 2>&1 < /dev/null &
LITELLM_PID=$!
save_state
wait_ready "http://127.0.0.1:$CC_PORT/health/liveliness" "LiteLLM"
kill -0 "$LITELLM_PID" 2>/dev/null || failure 1 "LiteLLM 进程已退出，请查看 litellm.log"

echo "==> [5/5] 发送测试消息验证模型能正常回复"
MODEL_OK=0
CC_OK=0
TEST="测试失败"
CC_TEST="测试失败"
if TEST=$(curl --silent --show-error --fail --connect-timeout 5 --max-time 120 \
  "http://127.0.0.1:$MODEL_PORT/v1/chat/completions" -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-uncensored","messages":[{"role":"user","content":"只回复两个字: 就绪"}],"max_tokens":512,"chat_template_kwargs":{"enable_thinking":false,"reasoning_effort":"off"}}' \
  | runtime reply openai); then
  MODEL_OK=1
fi
echo "==> 验证 Claude Code 链路 (LiteLLM /v1/messages)"
if CC_TEST=$(curl --silent --show-error --fail --connect-timeout 5 --max-time 120 \
  "http://127.0.0.1:$CC_PORT/v1/messages" \
  -H "Content-Type: application/json" -H "x-api-key: sk-qwen4-local" -H "anthropic-version: 2023-06-01" \
  -d '{"model":"qwen4-35b-a3b-uncensored","max_tokens":512,"thinking":{"type":"disabled"},"messages":[{"role":"user","content":"只回复两个字: 就绪"}]}' \
  | runtime reply anthropic); then
  CC_OK=1
fi

echo ""
echo "=================================================="
if [ "$MODEL_OK" = 1 ] && [ "$CC_OK" = 1 ]; then
  echo "✅ Qwen4 部署完成, 模型回复: $TEST / Claude Code 链路回复: $CC_TEST"
elif [ "$MODEL_OK" = 1 ]; then
  echo "⚠️ 模型正常 ($TEST), 但 Claude Code 链路 (LiteLLM) 验证失败, 看 litellm.log"
else
  echo "⚠️ 模型检查失败；请查看上方错误与 ssh.log / litellm.log"
fi
echo "=================================================="
echo ""
echo "在项目目录终端里粘贴这一行启动:"
echo " CLAUDE_CODE_MAX_OUTPUT_TOKENS=8192 MAX_THINKING_TOKENS=4096 ANTHROPIC_BASE_URL=http://127.0.0.1:$CC_PORT ANTHROPIC_AUTH_TOKEN=sk-qwen4-local claude --model qwen4-35b-a3b-uncensored"
echo " (Base URL = http://127.0.0.1:$CC_PORT, Model ID = qwen4-35b-a3b-uncensored, Key = sk-qwen4-local)"
echo ""
echo "Cursor / Continue / Cline / Goose 等:"
echo " Base URL = http://127.0.0.1:$MODEL_PORT/v1"
echo " Model ID = qwen4-35b-a3b-uncensored"
echo " API Key = dummy (随便填)"
echo ""
if [ "$MODEL_PORT" != 8080 ] || [ "$CC_PORT" != 4000 ]; then
  echo "⚠️ 注意: 本次端口与默认不同 (模型 $MODEL_PORT / Claude Code $CC_PORT), 请按上面实际端口改你的配置"
fi
if [ "$MODEL_OK" != 1 ] || [ "$CC_OK" != 1 ]; then
  echo "⚠️ 以上配置供排查；本次检查失败，尚未就绪。"
  failure 1 "部署链路检查失败"
fi
echo "当前状态:"
colab usage || true
echo ""
echo "用完双击「关闭Qwen4」释放机器, 停止消耗 CU"
