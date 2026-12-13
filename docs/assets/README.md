# README 效果图来源

`qwen4-startup.jpg` 展示实际 `qwen4-up.sh` 生成的配置卡片。用已有 `tests/test_workflow.py` 的 `WorkflowTests` 夹具运行成功路径，colab/ssh/curl/litellm 全部被 stub 替代，未分配真实 GPU、登录账号或安装依赖。

截取部署完成到客户端配置的输出，去掉虚构的测试余额；在仅监听回环地址的本地 HTML 页面中呈现后，通过浏览器截图保存。页面加上舞台边框和“隔离模拟”标记，图片本身也标明未运行 GPU。它是启动输出效果图，不是原生终端或真实模型推理的实机截图。

模型作者关于去拒答方向消融及四位量化尚未测量拒答率的说明见模型卡片。README 的 Google AI Pro 每月 200 CU 信息于 2026-12-13 对照 Google 官方套餐页面核实，具体权益以用户账号为准。
