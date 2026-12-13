# colab-qwen4-uncensored

把订阅额度变成去拒答开发助手。<br />
用 Google AI Pro 附带的 Colab GPU 额度，在 Claude Code 里运行 Uncensored 模型。

[![Model Uncensored](https://img.shields.io/badge/Model-Uncensored-2563EB?style=flat&logo=huggingface&logoColor=white)](#为什么选-uncensored-模型)
[![Credits Colab](https://img.shields.io/badge/Credits-Colab-0891B2?style=flat&logo=googlecolab&logoColor=white)](#把-google-订阅里的-colab-额度用起来)
[![Client Claude Code](https://img.shields.io/badge/Client-Claude_Code-2563EB?style=flat&logo=anthropic&logoColor=white)](#快速开始)
[![License MIT](https://img.shields.io/badge/License-MIT-059669?style=flat&logo=opensourceinitiative&logoColor=white)](LICENSE)

[适合谁](#适合谁) · [快速开始](#快速开始) · [常用操作](#常用操作) · [踩坑记录](#踩坑记录) · [使用边界与免责声明](#使用边界与免责声明) · [English](README.en.md)

![Qwen4 启动配置卡片截图：模型与 Claude Code 链路检查完成，显示启动命令与 OpenAI 配置；隔离模拟](docs/assets/qwen4-startup.jpg)

*启动输出效果图：实际启动脚本的配置卡片，经本地页面呈现后截图；外部服务使用 stub，未分配 GPU。真实推理效果待实机验收。*

> [!IMPORTANT]
> 本项目面向合法的个人开发与研究。禁止滥用 Google 资源或用于违法活动；使用前请阅读 [使用边界与免责声明](#使用边界与免责声明)。

## 把 Google 订阅里的 Colab 额度用起来

你已经订阅 Google AI Pro，可能每天都在用 Gemini，却还没有把附带的 Colab 计算额度用于开发。Google [当前套餐说明](https://one.google.com/about/google-ai-plans/)列出 AI Pro 每月 200 CU，可用于 Colab GPU 运行时；具体权益与可用余额以你的地区、套餐和账号为准。

想用这部分算力跑自己的模型，通常还要自己完成下载、编译、服务启动、SSH 转发和客户端配置。这个项目把这些步骤接成一套 Mac 双击启停的流程：**GPU 在 Colab，开发仍在你熟悉的 Claude Code 里。** 不要求 Mac 本地容纳完整模型，也不需要单独购买显卡。

额度会随运行时使用而消耗，GPU 类型和可用性由 Colab 决定。启动前检查余额，用完释放机器，让这部分已有算力用于实际开发任务。

## 为什么选 Uncensored 模型

有些代码或产品需求会接触安全测试、敏感词测试和业务边界用例。即使任务本身是开发和测试，常规模型也可能直接拒答或中断协作，导致你反复解释背景、改写提示词，仍拿不到可继续迭代的结果。

这里选择 [OpenUncensored/Qwen4-35B-A3B-Uncensored](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored)，即常说的 **免审核 / 去拒答版本**。作者对原始 Qwen4 做了拒答方向消融，目标是减少拒答倾向，让这类需求更容易进入实际的代码、原型和测试迭代。项目把它接入 Claude Code，也提供 OpenAI 兼容接口供其他开发工具使用。

“去拒答”描述的是模型权重的改造。它仍可能拒答、答错，生成的代码仍需测试；作者尚未测量四位量化后的拒答率。本项目使用官方 Q4_K_M，不能把作者原始权重的结果当作这条 Colab 链路的实测表现。

## 适合谁

| 你是谁 | 常见卡点 | 这个项目提供什么 |
|---|---|---|
| 已订阅 Google AI Pro 的独立开发者 | Colab 额度闲置，Mac 难以本地运行完整模型 | 用已有 CU 跑模型，继续在本地工具里开发 |
| 安全研究与测试工具开发者 | 自有或获授权环境的漏洞复现、攻击输入测试被模型拒答 | 用去拒答模型协作编写测试代码，再自行验证 |
| 审核、风控或业务测试工具开发者 | 边界语料、敏感词回归、业务边界用例难以展开 | 用自己的模型完成产品原型和测试迭代 |

已有其他来源的 Colab CU 也可使用。当前定位是个人开发与实验；需要生产级稳定性和托管服务的团队，应先完成实机评估。

## 快速开始

- macOS，已安装 Git、Python 3 和 uv。
- Google 账号与可用 Colab GPU 额度。
- 使用 Claude Code 时，先安装其 CLI。

[uv 安装说明](https://docs.astral.sh/uv/getting-started/installation/) · [Colab 使用说明](https://research.google.com/colaboratory/faq.html)

### 方式一：交给 AI Agent 配置

复制给能操作本机终端的 Agent：

```text
帮我配置 https://github.com/guihai24/colab-qwen4-uncensored，先检查 macOS、Git、Python 3、uv 和 PATH。
阅读 README、setup-mac.sh 与 qwen4-up.sh，再运行安装脚本；浏览器授权由我完成，不读取或展示凭据。
保留回环绑定、端口顺延和输出/思考上限；先运行隔离测试，不分配真实 GPU 或自动切换账号。
把双击启动、实际配置卡片、两条链路检查和用完释放运行时的步骤交给我。
```

### 方式二：手动安装

```bash
git clone https://github.com/guihai24/colab-qwen4-uncensored.git
cd colab-qwen4-uncensored
bash setup-mac.sh
```

脚本安装 Colab CLI、LiteLLM，配置 SSH，并通过 `colab usage` 打开浏览器授权。安装结束会打印「安装完成」。若新终端找不到命令：

```bash
uv tool update-shell
```

重新打开终端，再双击 `启动Qwen4.command`，或执行：

```bash
./qwen4-up.sh
```

默认申请 L4，已有 `qwen4` 会话则复用。首次下载主模型与 MTP 文件合计约 36GB，还需编译 llama.cpp；脚本提示约 10–20 分钟，实际时间待 GPU 验收。MTP 默认关闭，同一运行时内可复用缓存。

两项回复检查都通过才返回 0，并打印「Qwen4 部署完成」。失败时仍打印配置卡片供排查，随后返回非零。

> [!IMPORTANT]
> 保留 Colab 运行时仍消耗 CU。关闭终端、停止隧道或模型进程都不会释放机器；用完双击 `关闭Qwen4.command`。

复制启动时配置卡片中的命令。默认端口下，Claude Code 使用：

```bash
CLAUDE_CODE_MAX_OUTPUT_TOKENS=8192 MAX_THINKING_TOKENS=4096 ANTHROPIC_BASE_URL=http://127.0.0.1:4000 ANTHROPIC_AUTH_TOKEN=sk-qwen4-local claude --model qwen4-35b-a3b-uncensored
```

OpenAI 兼容工具使用以下配置；端口被占用时自动顺延，必须以本次卡片为准：

```text
Base URL: http://127.0.0.1:8080/v1
Model ID: qwen4-35b-a3b-uncensored
API Key: dummy
```

## 常用操作

启动并尝试 A100（可用性取决于 Colab）：

```bash
GPU=A100 ./qwen4-up.sh
```

关机并释放运行时，也可双击 `关闭Qwen4.command`：

```bash
./qwen4-down.sh
```

查询余额；需要直接释放时使用官方命令：

```bash
colab usage
colab stop -s qwen4
colab usage
```

查看本地日志：

```bash
tail -n 50 ssh.log litellm.log
```

## 架构与默认配置

```mermaid
flowchart TD
    CC["Claude Code"] -->|Anthropic| L["Mac LiteLLM 4000"]
    O["OpenAI 兼容工具"] -->|OpenAI| T["Mac SSH 8080"]
    L -->|OpenAI| T
    T -->|私有隧道| M["Colab 模型 18080"]
```

| 配置 | 默认值 |
|---|---|
| 模型 / 量化 | Qwen4-35B-A3B-Uncensored / 官方 Q4_K_M |
| 本地 / 远端监听 | 全部绑定 `127.0.0.1` |
| 本地端口 | 模型 8080、LiteLLM 4000，占用时递增 |
| 远端模型端口 | 18080 |
| 上下文 / 服务端思考预算 | 65536 / 4096 tokens |
| 客户端输出 / 思考上限 | 8192 / 4096 tokens |
| 就绪期限 | Notebook 冷加载 600 秒；本地每项探活 120 秒 |

启动测试关闭思考，使用 512 tokens，连接与请求均设超时。解析会拼接 text 块；纯 thinking 或空正文判失败。

## 失败、重启与账号

- 新建会话部署失败或中断：终端可交互时询问保留或释放，默认保留。
- 复用会话失败：只警告；非交互失败：保留机器，打印释放命令并非零退出。
- 再次启动检测到本项目连接：明确确认才重启，回车或非交互默认取消。
- 余额低于 20 CU：询问是否继续；无法解析余额时提示并继续。

<details>
<summary>状态管理、残留锁与手动换账号</summary>

`.qwen4-up.lock` 和持久 `.qwen4-lock.guard` 防止本目录内并发启停。正常、异常及可捕获中断会释放锁；SIGKILL 或断电的残留锁不会被强行抢占。

确认启动进程已结束后，可恢复失效锁；命令拒绝移除仍由存活进程持有的锁：

```bash
python3 scripts/qwen4_runtime.py unlock-stale
```

`.qwen4-state` 保存会话来源、实际端口、PID 和进程启动时间。清理按项目绝对路径与进程身份校验；状态缺失时仍只匹配本项目路径。状态、锁、日志和 runtime 配置均被 Git 忽略。

不同目录的副本共用远端会话名 `qwen4`，不要同时操作同一账号的该会话。

非交互低余额默认取消。确实需要继续时，可显式设置：

```bash
QWEN4_CONTINUE_LOW_BALANCE=1 ./qwen4-up.sh
```

个人临时切换账号仅限本人合法持有的账号，须遵守平台规则，不得用于规避额度或风控限制。先结束当前任务并释放运行时，再登出，随后在浏览器授权时选择另一个账号：

```bash
colab stop -s qwen4
colab usage
colab logout
colab usage
```

登出不会停止运行时。不预存多账号凭据、不自动轮换、不池化额度。

</details>

## 踩坑记录

| 问题 | 处理方式 |
|---|---|
| 8080 冲突 | Colab 系统 node 可能占用 8080，远端模型用 18080；Mac 默认转发到 8080。 |
| UD 量化显存溢出 | UD-Q4_K_XL 曾在 L4 溢出，改用官方 Q4_K_M；64K 上下文仍可能紧张，保留 `--fit`。 |
| Responses API 报错 | 曾出现 `400 item['content'] is not an array`；保留 Chat Completions 翻译配置。 |
| effort 取值 | 研发在当前链路验证了 low / high / xhigh；`/effort medium` 报错，升级后需复验。 |
| 输出与思考预算 | 保留启动命令的 8192 / 4096 上限；正文为空时检查 reasoning 是否耗尽预算。 |
| 冷加载与计费 | 冷加载允许 600 秒；保留运行时可复用缓存，但仍消耗 CU。 |

最常见的三步排障：先按卡片核对端口，再查看本地日志，最后确认 CU 和远端服务状态。Responses API 的绕行配置在 [litellm-qwen4.yaml](litellm-qwen4.yaml) 中。

## 验证范围

```bash
python3 -m unittest discover -s tests -v
```

40 项隔离测试通过，覆盖失败与中断、就绪超时、端口顺延、重复启动、进程归属、余额预警、正文解析和 Notebook 历史回滚。测试替换 colab/ssh/curl/litellm，使用临时目录、PTY 与虚拟时间；需要允许 `ps` 及停止测试自建进程。

本机检查基线与安装下限为 `google-colab-cli>=0.8.1`、`litellm[proxy]>=1.113.3`。安装可能获得更新版本，不能据此认定所有版本兼容。尚无 GitHub CI 徽章或真实 GPU 性能承诺。

> [!NOTE]
> TODO：固定经过 GPU 验收的 llama.cpp commit 和模型 revision；完成真实 L4/A100 启停、显存、流式回复与工具调用验收。目前默认使用上游当前版本。

<details>
<summary>指定版本与 Notebook 配置</summary>

拿到验收过的 40 位 SHA 后，替换示例占位符；不要直接复制尖括号值执行：

```bash
QWEN4_LLAMA_COMMIT='<40位commit>' QWEN4_MODEL_REVISION='<40位revision>' ./qwen4-up.sh
```

脚本把值传入 Notebook：引擎 checkout 指定 commit，构建缓存按 commit 校验；模型 `snapshot_download` 指定 revision。直接运行 Notebook 时可设置对应配置变量；`chat()` 失败或空回复会回滚本轮用户消息，`reset()` 清空历史。

</details>

## 使用边界与免责声明

**合法用途。** 本项目面向合法的个人软件开发、学习和研究。Uncensored / “免审核”仅描述模型的去拒答特性，不授予违法使用的权限，也不保证输出合法、安全或准确。安全测试须在自有或明确获授权的范围内进行。

**禁止资源滥用。** 不得通过批量注册、虚假身份、自动化轮换账号、池化/转售/共享额度，或规避额度、计费及风控限制等方式滥用 Google 资源。订阅附带或赠送的 CU 不等于无限使用权；账号、地区、套餐、GPU 可用性与使用限制均以 Google 的实际规则为准。

**禁止违法活动。** 不得用于未经授权的入侵、恶意攻击、恶意软件滥用、诈骗、窃取信息、侵犯隐私或知识产权，以及制作、传播其他违法内容。使用者应遵守所在及使用涉及地区的适用法律和第三方服务条款。

**使用者责任。** 使用者应自行核实账号授权与输入数据来源，审查生成内容，并对部署、对外提供服务、资源消耗等行为承担依法应由其承担的责任。关闭本地连接不会释放 Colab 运行时；持续计费、账号限制、数据或输出风险需由使用者主动评估和管理。

**独立项目与责任限制。** 本项目是非官方集成工具，提及 Google、Colab、Qwen 或 OpenUncensored 不代表第三方授权、推荐或背书。在适用法律允许的范围内，软件按 [MIT 许可证](LICENSE)以“现状”提供，不作可用性、适用性或输出正确性等保证；责任范围依据适用法律及许可证确定，不排除依法不能排除的责任。

本声明不替代 [Google 条款](https://policies.google.com/terms)、[Colab 的条款与限制说明](https://research.google.com/colaboratory/faq.html)或模型/引擎许可证，也不修改本项目的 MIT 软件许可。它用于明确使用边界，不构成法律意见；是否具有免责效力取决于适用法律与具体事实。

## 文档与许可

| 目标 | 入口 |
|---|---|
| 查看逐项模拟结果与未验收范围 | [验收记录](docs/validation.md) |
| 直接在 Colab 运行 | [Notebook](https://colab.research.google.com/github/guihai24/colab-qwen4-uncensored/blob/main/Qwen4-35B-A3B-Colab.ipynb) |
| 提交改进与报告问题 | [贡献说明](CONTRIBUTING.md) · [Issues](https://github.com/guihai24/colab-qwen4-uncensored/issues) |
| 了解凭据与漏洞报告边界 | [安全说明](SECURITY.md) |

脚本与配置采用 [MIT](LICENSE)。[模型](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored) 和 [llama.cpp](https://github.com/ggml-org/llama.cpp) 遵循各自许可证。仅供个人自用；费用、账号权益和余额以 Colab 显示为准，遵守 [Colab 使用条款与限制](https://research.google.com/colaboratory/faq.html)，不要对外提供服务或共享额度。

<!-- AI-CONTEXT: macOS CLI deployment; entry=setup-mac.sh,qwen4-up.sh,qwen4-down.sh; test=python3 -m unittest discover -s tests -v; remote=Qwen4-35B-A3B-Colab.ipynb; no real GPU validation; see AGENTS.md. -->
