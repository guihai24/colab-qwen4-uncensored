#!/usr/bin/env python3
"""Local workflow state and response handling. Never allocates cloud resources."""
import json
import fcntl
from functools import wraps
import math
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".qwen4-state"
LOCK = ROOT / ".qwen4-up.lock"


def serialise_lock(function):
    """Serialize metadata changes using a persistent OS lock, including recovery."""
    @wraps(function)
    def guarded(*args, **kwargs):
        fd = os.open(ROOT / ".qwen4-lock.guard", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "r+") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            return function(*args, **kwargs)
    return guarded


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, ensure_ascii=False)
            stream.write("\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_json(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def ps(pid, field):
    result = subprocess.run(["ps", "-p", str(pid), "-o", field + "="],
                            capture_output=True, text=True, timeout=5)
    if result.returncode and "permitted" in result.stderr:
        raise RuntimeError("无法读取本机进程信息，未执行进程清理")
    return result.stdout.strip()


def alive(pid):
    if not isinstance(pid, int) or pid <= 1:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


@serialise_lock
def acquire_lock(pid):
    try:
        LOCK.mkdir(mode=0o700)
    except FileExistsError:
        owner = read_json(LOCK / "owner.json")
        owner_pid = owner.get("pid")
        if alive(owner_pid) and (not owner.get("started") or ps(owner_pid, "lstart") == owner["started"]):
            raise RuntimeError("已有启动/关闭操作正在运行，请勿连续双击。")
        # Do not steal a just-created directory while its owner is writing.
        if not owner and time.time() - LOCK.stat().st_mtime < 5:
            raise RuntimeError("已有启动/关闭操作正在初始化锁，请稍后重试。")
        raise RuntimeError("发现残留启动锁。确认没有正在启动后执行: "
                           "python3 scripts/qwen4_runtime.py unlock-stale")
    try:
        atomic_json(LOCK / "owner.json", {"pid": pid, "started": ps(pid, "lstart")})
    except Exception:
        LOCK.rmdir()
        raise


@serialise_lock
def release_lock(pid):
    if LOCK.is_symlink():
        return
    owner = read_json(LOCK / "owner.json")
    if owner.get("pid") == pid:
        (LOCK / "owner.json").unlink(missing_ok=True)
        LOCK.rmdir()


@serialise_lock
def unlock_stale():
    if not LOCK.exists():
        return
    if LOCK.is_symlink():
        raise RuntimeError("锁目录是符号链接，拒绝删除")
    owner = read_json(LOCK / "owner.json")
    pid = owner.get("pid")
    if alive(pid) and (not owner.get("started") or ps(pid, "lstart") == owner["started"]):
        raise RuntimeError("锁的进程仍存活，拒绝删除")
    if not owner and time.time() - LOCK.stat().st_mtime < 5:
        raise RuntimeError("锁刚刚创建，请稍后重试")
    (LOCK / "owner.json").unlink(missing_ok=True)
    LOCK.rmdir()
    print("已清除残留锁")


def load_state():
    state = read_json(STATE)
    return state if state.get("project") == str(ROOT) else {}


def save_state(source, model_port, cc_port, ssh_pid, litellm_pid):
    value = {"project": str(ROOT), "session": "qwen4", "session_source": source,
             "model_port": int(model_port), "cc_port": int(cc_port)}
    for kind, pid in (("ssh", ssh_pid), ("litellm", litellm_pid)):
        pid = int(pid)
        value[kind] = {"pid": pid, "started": ps(pid, "lstart") if pid else ""}
    atomic_json(STATE, value)


def owned_command(pid, kind):
    command = ps(pid, "command")
    try:
        args = shlex.split(command)
    except ValueError:
        return False
    names = [Path(arg).name for arg in args]
    if kind == "ssh":
        return ("ssh" in names and "-E" in args and
                args[args.index("-E") + 1:args.index("-E") + 2] == [str(ROOT / "ssh.log")] and
                args[-1:] == ["colab-qwen4"])
    return ("litellm" in names and "--config" in args and
            args[args.index("--config") + 1:args.index("--config") + 2] ==
            [str(ROOT / "litellm-qwen4.runtime.yaml")])


def terminate_owned(pid, kind, started=None):
    if not alive(pid):
        return
    if started and ps(pid, "lstart") != started:
        print(f"跳过已被复用的 PID {pid}", file=sys.stderr)
        return
    if not owned_command(pid, kind):
        print(f"跳过不属于本项目的 PID {pid}", file=sys.stderr)
        return
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if not alive(pid) or not owned_command(pid, kind):
            return
        time.sleep(.05)
    if owned_command(pid, kind) and (not started or ps(pid, "lstart") == started):
        os.kill(pid, signal.SIGKILL)


def stop_child(pid, parent):
    """Forward cancellation only to the caller's still-owned Colab child."""
    def belongs():
        if not alive(pid) or ps(pid, "ppid") != str(parent):
            return False
        return "colab" in [Path(arg).name for arg in shlex.split(ps(pid, "command"))]
    if not belongs():
        return
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if not belongs():
            return
        time.sleep(.05)
    if belongs():
        os.kill(pid, signal.SIGKILL)


def local_processes():
    """Inspect the same ownership rules used for cleanup, without changing state."""
    state = load_state()
    seen = set()
    for kind in ("litellm", "ssh"):
        record = state.get(kind, {})
        if not isinstance(record, dict):
            continue
        pid = record.get("pid")
        if isinstance(pid, int) and pid > 1:
            seen.add(pid)
            started = record.get("started")
            if alive(pid) and (not started or ps(pid, "lstart") == started) and owned_command(pid, kind):
                yield pid, kind, started
    # Fallback uses exact absolute project paths, never a global process-name match.
    listing = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True,
                             text=True, timeout=5)
    if listing.returncode:
        raise RuntimeError("无法枚举本机进程，未执行兜底清理")
    for line in listing.stdout.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        pid = int(parts[0])
        if pid in seen or pid in (os.getpid(), os.getppid()):
            continue
        if str(ROOT / "litellm-qwen4.runtime.yaml") in parts[1]:
            if owned_command(pid, "litellm"):
                yield pid, "litellm", None
        elif str(ROOT / "ssh.log") in parts[1]:
            if owned_command(pid, "ssh"):
                yield pid, "ssh", None


def stop_local():
    for pid, kind, started in local_processes():
        terminate_owned(pid, kind, started)
    state = load_state()
    if state:
        state["ssh"] = state["litellm"] = {"pid": 0, "started": ""}
        atomic_json(STATE, state)


def parse_reply(protocol):
    data = json.load(sys.stdin)
    if not isinstance(data, dict) or data.get("error"):
        raise ValueError("接口返回错误: " + str(data.get("error") if isinstance(data, dict) else data))
    if protocol == "anthropic":
        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise ValueError("Anthropic 回复缺少 content 数组")
        reply = "".join(block["text"] for block in blocks
                        if isinstance(block, dict) and block.get("type") == "text"
                        and isinstance(block.get("text"), str))
    else:
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("OpenAI 回复缺少 choices")
        message = choices[0].get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str):
            reply = content
        elif isinstance(content, list):
            reply = "".join(b["text"] for b in content if isinstance(b, dict)
                            and b.get("type") == "text" and isinstance(b.get("text"), str))
        else:
            reply = ""
    if not reply.strip():
        raise ValueError("回复正文为空；可能是思考消耗了输出预算，请检查日志或提高 max_tokens")
    print(reply.strip())


def parse_balance():
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", sys.stdin.read())
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if isinstance(value, dict):
        raw = value.get("paidComputeUnitsBalance", value.get("paid_compute_units_balance"))
    else:
        match = re.search(r"(?im)^\s*(?:Current balance|余额|当前余额)\s*[:：]\s*"
                          r"([0-9]+(?:\.[0-9]+)?)\s*(?:compute units|CU)?\s*$", text)
        raw = match.group(1) if match else None
    if isinstance(raw, bool):
        raise ValueError("无法确认余额")
    balance = float(raw)
    if not math.isfinite(balance) or balance < 0:
        raise ValueError("余额无效")
    print(format(balance, "g"))


def main():
    action, *args = sys.argv[1:]
    if action == "now":
        print(int(time.monotonic()))
    elif action == "lock":
        acquire_lock(int(args[0]))
    elif action == "unlock":
        release_lock(int(args[0]))
    elif action == "unlock-stale":
        unlock_stale()
    elif action == "save":
        save_state(*args)
    elif action == "stop-local":
        stop_local()
    elif action == "active-local":
        print("; ".join(f"{kind} PID {pid}" for pid, kind, _ in local_processes()))
    elif action == "stop-child":
        stop_child(int(args[0]), int(args[1]))
    elif action == "remove-state":
        STATE.unlink(missing_ok=True)
    elif action == "reply":
        parse_reply(args[0])
    elif action == "balance":
        parse_balance()
    elif action == "low-balance":
        sys.exit(0 if float(args[0]) < 20 else 1)
    else:
        raise ValueError("未知操作")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, IndexError, TypeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
