#!/bin/bash
cd "$(dirname "$0")"
bash ./qwen4-up.sh
status=$?
echo ""
if [ "$status" = 0 ]; then
  echo "按回车关闭窗口 (模型继续在后台运行, 用完双击「关闭Qwen4」)"
else
  echo "本次启动未成功，请按上方提示检查机器是否仍计费。按回车关闭窗口"
fi
read || true
exit "$status"
