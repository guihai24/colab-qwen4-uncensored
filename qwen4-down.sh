#!/bin/bash
# Explicit user-requested shutdown; do not race a deployment in this checkout.
set -u
cd "$(dirname "$0")" || exit 1
PROJECT_DIR=$(pwd -P)
runtime() { python3 "$PROJECT_DIR/scripts/qwen4_runtime.py" "$@"; }
runtime lock "$$" || exit 1
trap 'runtime unlock "$$" || true' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
LOCAL_STATUS=0
runtime stop-local || { echo "⚠️ 本地进程清理失败，请检查日志"; LOCAL_STATUS=1; }
if colab stop -s qwen4; then
  runtime remove-state || LOCAL_STATUS=1
  echo "==> 当前额度:"
  colab usage || true
  echo "✅ 已关机, 不再消耗 CU"
  exit "$LOCAL_STATUS"
else
  echo "❌ 释放机器失败! 机器可能还在运行并持续计费（消耗 CU）"
  echo "   请手动执行: colab stop -s qwen4, 并用 colab usage 检查"
  colab usage || true
  exit 1
fi
