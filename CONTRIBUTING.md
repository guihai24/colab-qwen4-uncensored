# 贡献说明

欢迎通过 [Issues](https://github.com/guihai24/colab-qwen4-uncensored/issues) 报告问题，或提交 Pull Request。

## 报告问题

请提供 macOS、Python、Colab CLI、LiteLLM 版本，启动或关机步骤，以及脱敏后的错误信息。说明是否复用会话、是否可交互、实际端口和脚本退出码。

不要提交账号、邮箱、授权缓存、SSH 私钥或真实 API key。安全问题按 [SECURITY.md](SECURITY.md) 处理。

## 修改与验证

保持 macOS Bash 3.2 兼容、默认端口及自动顺延、双击启动和配置卡片格式。修改进程清理、锁或失败处理时，保留项目归属校验和明确计费提示。

运行现有隔离测试，不需要真实 Colab GPU：

```bash
python3 -m unittest discover -s tests -v
```

检查脚本语法：

```bash
bash -n setup-mac.sh qwen4-up.sh qwen4-down.sh 启动Qwen4.command 关闭Qwen4.command
```

Notebook 必须是合法 JSON，代码语法有效，且无运行输出或 execution_count。配置 YAML 必须合法。文档修改需同步中文和英文的参数、默认值及验证边界。

## Pull Request

说明具体问题、修改后行为、验证命令和未验证范围。新增回归测试应覆盖实际故障。真实 GPU 验收可另附设备、引擎 commit、模型 revision 和结果；请明确区分实机结果与隔离模拟。
