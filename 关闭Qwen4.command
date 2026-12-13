#!/bin/bash
cd "$(dirname "$0")"
bash ./qwen4-down.sh
status=$?
echo ""
echo "按回车关闭窗口"
read || true
exit "$status"
