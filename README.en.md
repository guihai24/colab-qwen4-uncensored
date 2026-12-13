# colab-qwen4-uncensored

Connect a Colab model to Claude Code through a private tunnel.<br />
Double-click on Mac · Official OpenUncensored Q4_K_M · OpenAI / Anthropic compatibility

[![Model Q4_K_M](https://img.shields.io/badge/Model-Q4__K__M-2563EB?style=flat&logo=huggingface&logoColor=white)](#architecture-and-defaults)
[![Tunnel SSH](https://img.shields.io/badge/Tunnel-SSH-0891B2?style=flat&logo=gnubash&logoColor=white)](#architecture-and-defaults)
[![Client macOS](https://img.shields.io/badge/Client-macOS-2563EB?style=flat&logo=apple&logoColor=white)](#quickstart)
[![License MIT](https://img.shields.io/badge/License-MIT-059669?style=flat&logo=opensourceinitiative&logoColor=white)](LICENSE)

[Quickstart](#quickstart) · [Common operations](#common-operations) · [Known pitfalls](#known-pitfalls) · [Validation scope](#validation-scope) · [中文](README.md)

Actual isolated test output. External services are stubbed; no GPU is allocated:

```text
Ran 40 tests in 48.037s

OK
```

## What it handles

| Operation | Manual Notebook, SSH and proxy setup | This project |
|---|---|---|
| Start | Deploy, forward ports and translate protocols separately | Double-click and copy the configuration card |
| Check | Inspect services and responses manually | Bounded readiness checks and two response checks |
| Restart | Identify and stop old processes yourself | Project-scoped process checks; cancel by default |
| Release | Locate the remote runtime separately | Double-click; report release failures and balance |

- Fits personal, temporary Colab GPU use from Mac coding tools.
- Unsuitable for public hosting or automatic quota rotation.

This setup does not provide unattended high availability.

## Quickstart

- macOS with Git, Python 3 and uv.
- Google account with available Colab GPU credits.
- Claude Code CLI, if using Claude Code.

[Install uv](https://docs.astral.sh/uv/getting-started/installation/) · [Colab FAQ](https://research.google.com/colaboratory/faq.html)

### Option 1: Ask an AI Agent to configure it

Copy this prompt to an Agent with local terminal access:

```text
Configure https://github.com/guihai24/colab-qwen4-uncensored; check macOS, Git, Python 3, uv and PATH first.
Read README, setup-mac.sh and qwen4-up.sh, then run setup; I will handle browser authorization. Do not read or expose credentials.
Keep loopback binding, port increments and output/thinking limits. Run isolated tests first; do not allocate a real GPU or switch accounts.
Give me the double-click steps, actual configuration card, both response checks and runtime release instructions.
```

### Option 2: Install manually

```bash
git clone https://github.com/guihai24/colab-qwen4-uncensored.git
cd colab-qwen4-uncensored
bash setup-mac.sh
```

Setup installs Colab CLI and LiteLLM, configures SSH and opens browser authorization through `colab usage`. It prints “安装完成” when done. If a new terminal cannot find the commands:

```bash
uv tool update-shell
```

Reopen the terminal, then double-click `启动Qwen4.command`, or run:

```bash
./qwen4-up.sh
```

L4 is the default; an existing `qwen4` session is reused. The first run downloads about 36 GB of model and MTP files and builds llama.cpp. The script estimates 10–20 minutes; actual timing awaits GPU validation. MTP is disabled by default. Caches can be reused within the same runtime.

Both response checks must pass for exit code 0 and “Qwen4 部署完成”. Failed checks still print the configuration card for diagnosis, then exit nonzero.

> [!IMPORTANT]
> Keeping the Colab runtime consumes CU. Closing the terminal, tunnel or model process does not release it. Double-click `关闭Qwen4.command` when done.

Copy the command from the startup card. With default ports, Claude Code uses:

```bash
CLAUDE_CODE_MAX_OUTPUT_TOKENS=8192 MAX_THINKING_TOKENS=4096 ANTHROPIC_BASE_URL=http://127.0.0.1:4000 ANTHROPIC_AUTH_TOKEN=sk-qwen4-local claude --model qwen4-35b-a3b-uncensored
```

OpenAI-compatible tools use this configuration. Busy local ports increment automatically; use the actual startup card:

```text
Base URL: http://127.0.0.1:8080/v1
Model ID: qwen4-35b-a3b-uncensored
API Key: dummy
```

## Common operations

Try A100, subject to Colab availability:

```bash
GPU=A100 ./qwen4-up.sh
```

Stop and release the runtime, or double-click `关闭Qwen4.command`:

```bash
./qwen4-down.sh
```

Check balance; use the official command if direct release is needed:

```bash
colab usage
colab stop -s qwen4
colab usage
```

Read local logs:

```bash
tail -n 50 ssh.log litellm.log
```

## Architecture and defaults

```mermaid
flowchart LR
    CC["Claude Code"] -->|Anthropic| L["LiteLLM · Mac 4000"]
    O["OpenAI tools"] -->|OpenAI| T["SSH · Mac 8080"]
    L -->|OpenAI| T
    T -->|Private tunnel| M["llama-server · Colab 18080"]
```

| Setting | Default |
|---|---|
| Model / quantization | Qwen4-35B-A3B-Uncensored / official Q4_K_M |
| Local / remote binding | `127.0.0.1` throughout |
| Local ports | Model 8080, LiteLLM 4000; increment when busy |
| Remote model port | 18080 |
| Context / server thinking budget | 65536 / 4096 tokens |
| Client output / thinking limits | 8192 / 4096 tokens |
| Readiness deadlines | Notebook cold load 600 s; each local check 120 s |

Startup test requests disable thinking and use 512 tokens, with connection and request timeouts. Parsing joins text blocks; thinking-only or empty content fails.

## Failures, restarts and accounts

| Situation | Behavior |
|---|---|
| New session failure or interruption | Interactive choice to keep or release; keep is the default. |
| Reused session / noninteractive failure | Warn only for reused sessions. Noninteractive failures keep the runtime, print the release command and exit nonzero. |
| Existing project connections | Explicit confirmation to restart; Enter or noninteractive use cancels. |
| Balance below 20 CU | Ask whether to continue. Unparseable balance warns and proceeds. |

<details>
<summary>State management, stale locks and manual account switching</summary>

`.qwen4-up.lock` and persistent `.qwen4-lock.guard` serialize start/stop operations in this directory. Normal exits, failures and catchable signals release the lock. SIGKILL or power-loss remnants are not forcibly taken over.

After confirming the startup process has exited, recover a stale lock. This command refuses to remove a lock held by a live process:

```bash
python3 scripts/qwen4_runtime.py unlock-stale
```

`.qwen4-state` stores session origin, actual ports, PIDs and process start times. Cleanup verifies the project path and process identity. Missing-state fallback still matches only this project path. Git ignores state, locks, logs and runtime configuration.

Copies in different directories share the remote session name `qwen4`; do not operate them concurrently on the same account.

Noninteractive low-balance startup cancels by default. To explicitly continue:

```bash
QWEN4_CONTINUE_LOW_BALANCE=1 ./qwen4-up.sh
```

For temporary personal account switching, finish current work and release the runtime before logging out. Select the other account during browser authorization:

```bash
colab stop -s qwen4
colab usage
colab logout
colab usage
```

Logout does not stop the runtime. Do not pre-store multiple credentials, automate rotation or pool credits.

</details>

## Known pitfalls

| Problem | Handling |
|---|---|
| Port 8080 conflict | Colab's system node service may occupy 8080. The remote model uses 18080; Mac forwarding defaults to 8080. |
| UD quantization exceeds VRAM | UD-Q4_K_XL previously overflowed L4 VRAM. Use official Q4_K_M; 64K context can still be tight. Keep `--fit`. |
| Responses API error | The chain previously returned `400 item['content'] is not an array`. Keep Chat Completions translation enabled. |
| effort values | The team verified low / high / xhigh on the current chain; `/effort medium` failed. Recheck after upgrades. |
| Output and thinking budgets | Keep the startup command's 8192 / 4096 limits. Empty content may mean reasoning consumed the budget. |
| Cold load and billing | Cold loading allows 600 s. Keeping the runtime preserves caches and still consumes CU. |

For initial diagnosis, check the actual card's ports, inspect local logs, then confirm CU and remote service status. The Responses API workaround is in [litellm-qwen4.yaml](litellm-qwen4.yaml).

## Validation scope

```bash
python3 -m unittest discover -s tests -v
```

40 isolated tests passed, covering failures, signals, readiness deadlines, port increments, restarts, process ownership, balance warnings, parsing and Notebook history rollback. They stub colab/ssh/curl/litellm and use temporary directories, PTYs and virtual time. Tests need permission to run `ps` and stop their own processes.

Local check baselines and installation floors are `google-colab-cli>=0.8.1` and `litellm[proxy]>=1.113.3`. Installation may select newer versions; compatibility with all versions is not established. There is no GitHub CI badge or real GPU performance claim.

> [!NOTE]
> TODO: Pin GPU-validated llama.cpp and model SHAs, then validate real L4/A100 lifecycle, VRAM, streaming and tool round trips. Defaults currently use upstream versions.

<details>
<summary>Pin versions and configure the Notebook</summary>

Once validated 40-character SHAs are available, replace these placeholders before running:

```bash
QWEN4_LLAMA_COMMIT='<40-character-commit>' QWEN4_MODEL_REVISION='<40-character-revision>' ./qwen4-up.sh
```

The script forwards the values to the Notebook. The engine checks out the commit and verifies build cache identity; model `snapshot_download` uses the revision. When running the Notebook directly, set its configuration variables. Failed or empty `chat()` replies roll back the current user message; `reset()` clears history.

</details>

## Documentation and license

| Goal | Entry |
|---|---|
| Itemized simulations and unverified scope | [Validation record, Chinese](docs/validation.md) |
| Run directly in Colab | [Notebook](https://colab.research.google.com/github/guihai24/colab-qwen4-uncensored/blob/main/Qwen4-35B-A3B-Colab.ipynb) |
| Contribute or report a bug | [Contributing, Chinese](CONTRIBUTING.md) · [Issues](https://github.com/guihai24/colab-qwen4-uncensored/issues) |
| Credential handling and vulnerability reports | [Security notes, Chinese](SECURITY.md) |

Scripts and configuration use [MIT](LICENSE). The [model](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored) and [llama.cpp](https://github.com/ggml-org/llama.cpp) retain their own licenses. Personal use only; Colab's actual billing, account benefits and balance apply. Follow [Colab's terms and restrictions](https://research.google.com/colaboratory/faq.html); do not offer public services or share credits.

<!-- AI-CONTEXT: macOS CLI deployment; entry=setup-mac.sh,qwen4-up.sh,qwen4-down.sh; test=python3 -m unittest discover -s tests -v; remote=Qwen4-35B-A3B-Colab.ipynb; no real GPU validation; see AGENTS.md. -->
