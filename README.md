# colab-qwen4-uncensored

在 Google Colab 部署 OpenUncensored 官方 Qwen4-35B-A3B-Uncensored Q4_K_M，通过私有 SSH 隧道接回 Mac，在 Claude Code 或 OpenAI 兼容工具中使用。

Run Qwen4 on Colab and connect it to your Mac through a private SSH tunnel.

## 架构

Claude Code → 本机 LiteLLM（默认 127.0.0.1:4000）→ 本机 SSH 转发（默认 127.0.0.1:8080）→ Colab llama-server（127.0.0.1:18080）。

OpenAI 兼容工具跳过 LiteLLM，连接 http://127.0.0.1:8080/v1。端口被占用时自动顺延，以启动时打印的配置卡片为准。所有接口显式绑定回环地址。

## 快速开始（macOS）

前置：[uv](https://docs.astral.sh/uv/)、Google 账号及可用 Colab GPU 额度。

~~~bash
git clone https://github.com/guihai24/colab-qwen4-uncensored.git
cd colab-qwen4-uncensored
bash setup-mac.sh
~~~

安装脚本配置 SSH 并通过 colab usage 触发账号授权。uv 工具目录需要在 PATH 中；如果安装后新终端找不到命令，执行 uv tool update-shell 后重新打开终端。

- 启动：双击 启动Qwen4.command，或执行 ./qwen4-up.sh。
- 使用：复制启动时的配置卡片；默认启动命令如下。
- 关闭：双击 关闭Qwen4.command，或执行 ./qwen4-down.sh。

~~~bash
CLAUDE_CODE_MAX_OUTPUT_TOKENS=8192 MAX_THINKING_TOKENS=4096 ANTHROPIC_BASE_URL=http://127.0.0.1:4000 ANTHROPIC_AUTH_TOKEN=sk-qwen4-local claude --model qwen4-35b-a3b-uncensored
~~~

默认 L4；如需尝试 A100：

~~~bash
GPU=A100 ./qwen4-up.sh
~~~

首次下载主模型与 MTP 文件合计约 36GB，并编译 llama.cpp，可能需要 10–20 分钟。MTP 默认关闭；相同运行时内可复用缓存。实际时间和显存占用取决于设备、下载速度和引擎版本。

## 失败、中断与关机

部署失败或收到 Ctrl+C / TERM 后，清理本项目的本地隧道和 LiteLLM，并返回非零。

- 本次新建会话、终端可交互：询问「保留机器重试 / 立即释放」，默认保留，缓存仍在机器上。
- 复用已有会话：只警告，不提供释放选项，以免影响同一运行时的其他任务。
- stdin 不是 TTY：不自动释放；打印计费警告和释放命令后返回非零。
- 模型或 Claude Code 链路检查失败：仍打印配置卡片供排查，最终返回非零。
- 释放请求失败：明确报错，不显示已关机。

**保留机器会继续消耗 CU。关闭窗口、停止本地隧道、模型进程退出，都不会释放 Colab 运行时。** 用完请执行：

~~~bash
colab stop -s qwen4
colab usage
~~~

SSH 建立后轮询模型 /health；LiteLLM 启动后轮询 /health/liveliness。本地每项就绪轮询最多 120 秒；Notebook 中模型冷加载单独允许 600 秒，生成测试请求最多 120 秒，均有连接超时。长时间下载和编译允许持续执行，可用 Ctrl+C 取消。

## 重复启动和状态

部署成功后再次启动，如果发现本项目 SSH 或 LiteLLM 仍在运行，会先警告现有任务可能被中断，并询问是否重启，默认取消。拒绝、直接回车或非交互启动均保留现有连接和状态；只有明确确认后才清理并重新部署。状态文件缺失时也按本项目绝对路径检测运行进程。

.qwen4-up.lock 原子锁及持久 .qwen4-lock.guard 元数据互斥防止本目录内重复启动及启停竞争。正常、失败和可捕获的中断都会释放锁。SIGKILL 或断电留下的锁会明确提示，不会强行抢占。

确认没有启动进程后，可以清理已失效的锁：

~~~bash
python3 scripts/qwen4_runtime.py unlock-stale
~~~

该命令拒绝移除仍由存活进程持有的锁。.qwen4-state 记录会话来源、实际端口、SSH/LiteLLM PID 和进程启动时间；清理校验本项目绝对路径及进程身份，避免误杀同名项目。状态缺失时仅按本项目绝对路径兜底。锁和状态不进入版本管理。

不同目录的副本仍使用同一个远端会话名 qwen4；不要同时用多个副本操作同一账号的该会话。

## 余额预警与手动换账号

开机前读取 colab usage。余额低于 20 CU 时提醒，并询问是否继续；解析失败只提醒，不阻塞。

非交互环境遇到低余额默认取消。明确确认继续时可以使用：

~~~bash
QWEN4_CONTINUE_LOW_BALANCE=1 ./qwen4-up.sh
~~~

个人临时使用需要切换另一个账号时：

1. 确认当前账号的任务已结束，执行 colab stop -s qwen4，并检查 colab usage。
2. 执行 colab logout 清除当前 CLI 授权缓存。登出本身不会停止运行时。
3. 执行 colab usage，在浏览器重新授权并手动选择另一个账号。
4. 重新启动项目。

不预存多账号凭据，不自动轮换，不池化额度。不要程序化轮换账号、转售或共享额度。

## 版本与验证范围

本机检查基线及安装下限：

| 组件 | 下限 | 本地检查范围 |
|---|---|---|
| google-colab-cli | 0.8.1 | exec 参数、usage 输出、logout 行为的接口检查 |
| LiteLLM | 1.113.3 | 配置校验、OpenAI → Anthropic 回复转换 |

安装使用 >= 下限，可能获得更新版本；此表不代表所有更新版本或真实 GPU 链路均已通过验收。

**TODO：尚未确认经过真实 GPU 验收的 llama.cpp commit 和模型 revision，不能宣称已经固定到已验证版本。** 默认仍使用上游当前版本，并在 Notebook 打印提醒。拿到验收过的 40 位 SHA 后，可显式指定：

~~~bash
QWEN4_LLAMA_COMMIT=<40位commit> QWEN4_MODEL_REVISION=<40位revision> ./qwen4-up.sh
~~~

启动脚本将这两个值传入远端 Notebook。引擎 checkout 到指定 commit，构建缓存按 commit 检查；模型 snapshot_download 使用指定 revision。浏览器运行 Notebook 时也可以直接设置对应配置变量。

## 隔离验收

~~~bash
python3 -m unittest discover -s tests -v
~~~

测试执行真实项目脚本，替换 colab/ssh/curl/litellm；使用虚拟时间覆盖慢启动和超时，用临时目录及 PTY 检查交互。不会分配真实 GPU、登录、登出或安装软件。进程归属测试需要本机允许 ps，以及停止测试自己创建的进程。

验收记录见 [docs/validation.md](docs/validation.md)。真实 L4/A100 显存、推理性能、流式回复、工具调用往返尚未验证。

## 踩坑记录与 Claude Code 配置

1. **Colab 的 8080 端口冲突。** 系统 node 服务可能已占用运行时的 8080；模型服务使用 18080，通过 SSH 转发回 Mac 默认 8080，不能把两端端口混为一谈。
2. **UD 量化版的显存问题。** UD-Q4_K_XL 曾在 L4 上显存溢出，默认采用 OpenUncensored 官方 Q4_K_M。64K 上下文仍可能紧张，保留 --fit 自动调整，不要据文件体积判断一定能完全放入显存。
3. **LiteLLM Responses API 的兼容性问题。** 此链路曾在工具结果回传时遇到 400 item['content'] is not an array。保留 use_chat_completions_url_for_anthropic_messages: true，使用 Chat Completions 翻译路径。
4. **effort 取值限制。** 研发反馈当前模型链路已验证 low / high / xhigh 可用，/effort medium 会报错。使用这些已验证值；这是当前模型和引擎组合的限制，不代表所有 LiteLLM 或 llama.cpp 版本。升级后需重新确认。
5. **输出和思考预算。** 使用配置卡片中的 CLAUDE_CODE_MAX_OUTPUT_TOKENS=8192 和 MAX_THINKING_TOKENS=4096，避免沿用过大的客户端预算。启动前缀只对本次 Claude Code 进程生效；服务端同时保留 4096 思考预算。模型正文为空时应检查 reasoning 是否耗尽输出预算。
6. **冷加载和闲置计费。** Notebook 给模型加载 600 秒，本地连接检查仍为 120 秒。保留运行时可重试复用缓存，但仍消耗 CU，关闭终端不会释放机器。

## 模型、成本和使用说明

- 模型：[OpenUncensored/Qwen4-35B-A3B-Uncensored](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored)。
- 推理引擎：[llama.cpp](https://github.com/ggml-org/llama.cpp)。
- 默认上下文 65536，思考预算 4096；64K 在 L4 上显存可能紧张，--fit 自动调整放置，实际性能需验证。
- CU 按运行时使用情况消耗，闲置也可能计费。费用、账号权益及余额以 Colab 实际显示为准。
- 仅供个人自用，遵守 [Colab 服务条款](https://research.google.com/colaboratory/faq.html)，不要对外提供服务或共享额度。

## License

MIT（脚本与配置）。模型与推理引擎遵循各自许可证。
