# 第二轮修复 Implementation Plan

> For agentic workers: use executing-plans to implement this plan task-by-task in the current workspace. The user has authorized implementation and isolated validation.

**Goal:** 修复启停、链路检查、资源归属和 Notebook 异常处理，并提供可重复的隔离验收。

**Architecture:** Bash 负责用户交互和部署顺序；scripts/qwen4_runtime.py 负责锁、JSON 状态、进程归属、响应及余额解析；测试替换云端命令，执行真实项目脚本。

**Tech Stack:** macOS Bash 3.2、Python 标准库、unittest、Colab CLI、OpenSSH、LiteLLM。

## Global Constraints

- 不启动真实 GPU，不执行真实账号授权、登出或安装。
- 新建会话失败默认保留；复用会话、非交互环境不自动释放。
- 固定本机端口默认值 8080/4000，保留自动顺延和配置卡片。
- 保留 sk-qwen4-local / dummy，不引入账号信息。
- 无法确认经过 GPU 验收的 commit/revision 时明确留下 TODO。
- 当前目录没有 Git 元数据，不创建提交或工作树。

## Task 1: 隔离回归与验收测试

**Files:** tests/test_workflow.py

- [x] 创建 stub colab/ssh/curl/litellm 和受控时间/端口探测。
- [x] 对失败返回码、thinking 响应、就绪超时、锁、状态、余额及 Notebook 历史写行为断言。
- [x] 在修改生产代码前运行，确认失败来自尚未实现的行为。

## Task 2: 启停与资源生命周期

**Files:** scripts/qwen4_runtime.py、qwen4-up.sh、qwen4-down.sh、.gitignore、两个 .command 文件。

- [x] 原子启动锁，残留锁提示；退出仅删除自己的锁。
- [x] PID、进程启动时间、项目路径校验，原子写 JSON 状态；按项目路径作受限兜底。
- [x] ERR/INT/TERM 失败处理、保留/释放交互、非交互退出码。
- [x] 显式 SSH 绑定与转发失败退出，有期限轮询及请求超时。
- [x] 两项检查结果及配置卡片正确输出，失败返回非零。
- [x] 余额预警与明确的手动换账号说明。

## Task 3: Notebook、依赖与说明

**Files:** Qwen4-35B-A3B-Colab.ipynb、setup-mac.sh、README.md。

- [x] 修正文档；请求异常/空正文不污染历史。
- [x] 配置模型/引擎 revision 接口，未完成的 GPU 验证明确标注 TODO。
- [x] 本机已检查版本作为 CLI 下限，并明确验证范围。

## Task 4: 交付验证

- [x] python3 -m unittest discover -s tests -v
- [x] 所有 shell 文件 bash -n。
- [x] Notebook JSON/格式/Python 语法、无运行输出；YAML 和 LiteLLM 配置检查。
- [x] 更新验收记录，列出九项结果和未验证事项。

验收完成：34 项隔离测试通过；独立复审反馈已修复。版本 SHA 依用户要求明确保留 TODO，详细结果见 docs/validation.md。
