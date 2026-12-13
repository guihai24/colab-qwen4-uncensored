# Agent 工作约定

这是 macOS Bash CLI 与 Colab Notebook 项目，主语言为中文。README 是用户入口，不要把隔离模拟写成真实 GPU 验收。

## 入口与结构

- `setup-mac.sh`：安装 CLI、配置 SSH、触发浏览器授权。
- `qwen4-up.sh` / `qwen4-down.sh`：部署与释放运行时。
- `scripts/qwen4_runtime.py`：锁、状态、进程归属、余额及正文解析。
- `Qwen4-35B-A3B-Colab.ipynb`：远端下载、编译、模型服务与对话。
- `litellm-qwen4.yaml`：Anthropic 到 OpenAI 的本地协议转换。
- `tests/test_workflow.py`：隔离测试，不能当成部署入口。

## 保持的行为

保持 Bash 3.2 兼容、回环绑定、端口 8080/4000 顺延、远端 18080、配置卡片和双击启停。重启已有连接默认取消；失败不能静默返回成功，不能自动释放复用会话。

按项目路径、PID 和启动时间验证进程身份。不得用宽泛进程名杀掉其他项目。余额检查不得程序化轮换账号或池化额度。

不要修改或提交个人授权、SSH 私钥、账号、真实 key、运行状态、锁、日志和 runtime YAML。保留公开占位 key。模型 revision 和 llama.cpp commit 只填写有实机证据的 SHA。

## 验证

```bash
python3 -m unittest discover -s tests -v
```

```bash
bash -n setup-mac.sh qwen4-up.sh qwen4-down.sh 启动Qwen4.command 关闭Qwen4.command
```

使用 stub 验证，不启动真实 GPU，不登录、登出或切换真实账号。测试需要读取进程信息并停止测试自建进程。Notebook 保持合法 JSON、有效 Python 语法和空运行输出；YAML 必须可解析。

说明已验证及未验证的范围。文档同步 `README.md`、`README.en.md`；逐项实施证据见 `docs/validation.md`。
