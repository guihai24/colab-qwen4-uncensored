# colab-qwen4-uncensored

Turn subscription credits into an Uncensored development assistant.<br />
Run an Uncensored model in Claude Code using the Colab GPU credits included with Google AI Pro.

[![Model Uncensored](https://img.shields.io/badge/Model-Uncensored-2563EB?style=flat&logo=huggingface&logoColor=white)](#why-an-uncensored-model)
[![Credits Colab](https://img.shields.io/badge/Credits-Colab-0891B2?style=flat&logo=googlecolab&logoColor=white)](#put-your-google-subscriptions-colab-credits-to-work)
[![Client Claude Code](https://img.shields.io/badge/Client-Claude_Code-2563EB?style=flat&logo=anthropic&logoColor=white)](#quickstart)
[![License MIT](https://img.shields.io/badge/License-MIT-059669?style=flat&logo=opensourceinitiative&logoColor=white)](LICENSE)

[Who it is for](#who-it-is-for) · [Quickstart](#quickstart) · [Common operations](#common-operations) · [Known pitfalls](#known-pitfalls) · [Use boundaries and disclaimer](#use-boundaries-and-disclaimer) · [中文](README.md)

![Qwen4 startup configuration screenshot, Chinese UI: model and Claude Code response checks plus client settings; isolated simulation](docs/assets/qwen4-startup.jpg)

*Startup output preview: the actual script's configuration card, presented on a local page and captured as a screenshot. External services are stubbed; no GPU was allocated. Real inference awaits hardware validation.*

> [!IMPORTANT]
> This project is for lawful personal development and research. Do not abuse Google resources or use it for unlawful activities. Read the [use boundaries and disclaimer](#use-boundaries-and-disclaimer) before use.

## Put your Google subscription's Colab credits to work

You may already use Gemini through Google AI Pro without using the Colab compute credits that come with it. Google's [current plan page](https://one.google.com/about/google-ai-plans/) lists 200 CU per month for AI Pro, usable on Colab GPU runtimes. Actual benefits and balance depend on your region, plan and account.

Running your own model with those credits usually means managing downloads, compilation, model serving, SSH forwarding and client settings. This project connects those steps into a Mac double-click workflow: **the GPU runs in Colab; development stays in Claude Code.** Your Mac does not need to hold the full model, and you do not need to buy a separate GPU.

Runtimes consume credits, and Colab determines GPU availability and types. Check your balance before starting and release the runtime afterward, so existing compute credits serve actual development work.

## Why an Uncensored model

Some development tasks involve security testing, sensitive-word tests and business edge cases. Even when the task is building or testing software, a conventional model may refuse or interrupt the collaboration. Repeatedly explaining context or rewriting prompts can leave you without an answer you can iterate on.

This project uses [OpenUncensored/Qwen4-35B-A3B-Uncensored](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored), a refusal-reduced variant. Its author applies directional ablation to the original Qwen4 weights to reduce refusal tendencies. The aim is to make these requirements easier to discuss and turn into code, prototypes and tests. The project connects it to Claude Code and provides an OpenAI-compatible interface for other development tools.

Uncensored describes a change to model weights. The model can still refuse or produce incorrect answers, and generated code needs testing. The author has not measured refusal rates after four-bit quantization. This project uses official Q4_K_M; results for the original weights are not measurements of this Colab chain.

## Who it is for

| You are | Common friction | What this project provides |
|---|---|---|
| An independent developer with Google AI Pro | Idle Colab credits; the full model is difficult to run on your Mac | Use existing CU to run the model from local coding tools |
| A security researcher or test-tool developer | Refusals during vulnerability reproduction or attack-input testing in owned or authorized environments | Collaborate on test code with a refusal-reduced model, then validate it yourself |
| A moderation, risk-control or business test-tool developer | Edge-case datasets, sensitive-word regression tests or business boundary cases are difficult to discuss | Build prototypes and test workflows with your own model |

Other sources of Colab CU also work. The current scope is personal development and experimentation; teams requiring production stability or a managed service should evaluate the real hardware chain first.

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
flowchart TD
    CC["Claude Code"] -->|Anthropic| L["Mac LiteLLM 4000"]
    O["OpenAI tools"] -->|OpenAI| T["Mac SSH 8080"]
    L -->|OpenAI| T
    T -->|Private tunnel| M["Colab model 18080"]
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

Temporary personal switching is limited to accounts you lawfully hold and must comply with platform rules; do not use it to evade quota or abuse-prevention limits. Finish current work and release the runtime before logging out. Select the other account during browser authorization:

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

## Use boundaries and disclaimer

**Lawful use.** This project is intended for lawful personal software development, learning and research. Uncensored describes the model's refusal-reduced characteristics; it does not authorize unlawful use or guarantee lawful, safe or accurate output. Security testing must stay within systems you own or an explicitly authorized scope.

**No resource abuse.** Do not abuse Google resources through bulk account registration, false identities, automated account rotation, pooled/resold/shared credits, or evasion of quota, billing or abuse-prevention limits. Included or promotional CU are not unlimited usage rights. Google's actual account, region, plan, GPU availability and usage rules apply.

**No unlawful activities.** Do not use this project for unauthorized intrusion, malicious attacks, malware abuse, fraud, information theft, privacy or intellectual-property violations, or creating and distributing other unlawful content. Follow the laws applicable where you are and where your activities take place, as well as third-party service terms.

**User responsibilities.** Verify account authorization and the source of input data, review generated content, and bear the responsibilities legally attributable to your deployment, public-service operation, resource consumption and other actions. Closing local connections does not release a Colab runtime. Actively assess and manage ongoing billing, account restrictions, data and output risks.

**Independent project and liability limits.** This is an unofficial integration tool. References to Google, Colab, Qwen or OpenUncensored do not imply third-party authorization, recommendation or endorsement. To the extent permitted by applicable law, the software is provided “as is” under the [MIT license](LICENSE), without warranties of availability, fitness or output correctness. Liability is determined by applicable law and the license; legally non-excludable liability is not excluded.

This statement does not replace [Google's terms](https://policies.google.com/terms), [Colab's terms and restriction guidance](https://research.google.com/colaboratory/faq.html), or model/engine licenses, and does not modify this project's MIT software license. It states usage boundaries and is not legal advice. Its legal effect depends on applicable law and the specific facts.

## Documentation and license

| Goal | Entry |
|---|---|
| Itemized simulations and unverified scope | [Validation record, Chinese](docs/validation.md) |
| Run directly in Colab | [Notebook](https://colab.research.google.com/github/guihai24/colab-qwen4-uncensored/blob/main/Qwen4-35B-A3B-Colab.ipynb) |
| Contribute or report a bug | [Contributing, Chinese](CONTRIBUTING.md) · [Issues](https://github.com/guihai24/colab-qwen4-uncensored/issues) |
| Credential handling and vulnerability reports | [Security notes, Chinese](SECURITY.md) |

Scripts and configuration use [MIT](LICENSE). The [model](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored) and [llama.cpp](https://github.com/ggml-org/llama.cpp) retain their own licenses. Personal use only; Colab's actual billing, account benefits and balance apply. Follow [Colab's terms and restrictions](https://research.google.com/colaboratory/faq.html); do not offer public services or share credits.

<!-- AI-CONTEXT: macOS CLI deployment; entry=setup-mac.sh,qwen4-up.sh,qwen4-down.sh; test=python3 -m unittest discover -s tests -v; remote=Qwen4-35B-A3B-Colab.ipynb; no real GPU validation; see AGENTS.md. -->
