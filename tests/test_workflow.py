"""Exercise real workflow scripts with external services replaced; no GPU or login."""
import ast
import fcntl
import json
import os
import pathlib
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest

PROJECT = pathlib.Path(__file__).resolve().parents[1]
STUB = r'''
import json, os, pathlib, subprocess, sys, time
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
root = pathlib.Path(os.environ["STUB_ROOT"])
mode = os.environ.get("STUB_MODE", "ok")
with (root / "calls").open("a") as out:
    out.write(json.dumps([name, *args]) + "\n")
clock = root / "clock"
if name == "python3":
    if len(args) > 1 and args[0] == "-c" and "import socket" in args[1]:
        sys.exit(1 if mode == "ports_busy" and args[-1] in ("8080", "4000") else 0)
    if len(args) > 1 and args[0].endswith("qwen4_runtime.py") and args[1] == "now":
        print(int(float(clock.read_text())))
        sys.exit(0)
    os.execv(os.environ["REAL_PYTHON"], [os.environ["REAL_PYTHON"], *args])
if name == "sleep":
    clock.write_text(str(float(clock.read_text()) + float(args[0])))
    time.sleep(.005)
    sys.exit(0)
if name == "colab":
    if args[0] == "usage":
        if mode == "usage_bad":
            print("unexpected service output")
        else:
            print("Current balance: " + ("15.00" if mode.startswith("low_") else "75.00") + " compute units")
            print("Usage rate: 2.73/hr")
        sys.exit(0)
    if args[0] == "status":
        sys.exit(0 if mode == "reuse_fail" else 1)
    if args[0] == "exec":
        if mode in ("new_fail", "reuse_fail", "release_fail"):
            sys.exit(22)
        if mode == "blocking":
            (root / "ready").touch()
            while not (root / "continue").exists():
                time.sleep(.02)
        sys.exit(0)
    if args[0] == "stop":
        sys.exit(42 if mode == "release_fail" else 0)
    sys.exit(0)
if name in ("ssh", "litellm"):
    if name == "ssh" and "-fN" in args:
        sys.exit(0)
    if mode == "proxy_crash" and name == "litellm":
        sys.exit(31)
    (root / (name + ".pid")).write_text(str(os.getpid()))
    while True:
        time.sleep(1)
if name == "curl":
    url = next((v for v in args if v.startswith("http")), "")
    if url.endswith("/health") or url.endswith("/health/liveliness"):
        if mode == "never_ready" or (mode == "slow_ready" and float(clock.read_text()) < 30):
            sys.exit(28)
        print('{"status":"ok"}')
        sys.exit(0)
    if mode == "model_fail" and url.endswith("/chat/completions"):
        print('{"error":{"message":"model unavailable"}}')
        sys.exit(0)
    if mode == "proxy_fail" and url.endswith("/messages"):
        print('{"error":{"message":"proxy unavailable"}}')
        sys.exit(0)
    if url.endswith("/messages"):
        blocks = [{"type":"thinking","thinking":"brief reasoning","signature":""}]
        if mode != "thinking_only":
            blocks += [{"type":"text","text":"就"},{"type":"text","text":"绪"}]
        print(json.dumps({"type":"message","role":"assistant","model":"qwen4-35b-a3b-uncensored",
                          "content":blocks,"stop_reason":"end_turn","usage":{"input_tokens":3,"output_tokens":4}}))
    else:
        print(json.dumps({"choices":[{"index":0,"message":{"role":"assistant","content":"就绪"},
                                     "finish_reason":"stop"}],"usage":{"completion_tokens":2}}))
    sys.exit(0)
if name in ("uv", "xattr"):
    if name == "uv" and args == ["tool", "dir", "--bin"]:
        print(pathlib.Path(sys.argv[0]).parent)
    sys.exit(0)
if name == "ssh-keygen":
    path = pathlib.Path(args[args.index("-f")+1])
    path.write_text("fixture key")
    sys.exit(0)
if name == "pkill":
    sys.exit(1)
sys.exit(0)
'''

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="qwen4-tests-")
        self.root = pathlib.Path(self.tmp.name)
        self.work = self.root / "project"
        shutil.copytree(PROJECT, self.work, ignore=shutil.ignore_patterns("__pycache__", ".qwen4*", "*.log"))
        self.bin = self.root / "bin"
        self.bin.mkdir()
        stub = self.bin / "stub"
        stub.write_text("#!" + sys.executable + "\n" + STUB)
        stub.chmod(0o755)
        for name in ("colab", "ssh", "curl", "litellm", "sleep", "python3", "uv", "xattr", "ssh-keygen", "pkill"):
            (self.bin / name).symlink_to(stub)
        (self.root / "clock").write_text("0")
        self.env = os.environ.copy()
        self.env.update(PATH=str(self.bin) + os.pathsep + self.env["PATH"],
                        STUB_ROOT=str(self.root), REAL_PYTHON=sys.executable)
        self.children = []

    def tearDown(self):
        for p in self.children:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
        for name in ("ssh", "litellm"):
            path = self.root / (name + ".pid")
            if path.exists():
                try:
                    os.kill(int(path.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.tmp.cleanup()

    def calls(self):
        path = self.root / "calls"
        return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []

    def start(self, mode="ok", script="qwen4-up.sh", **kwargs):
        env = {**self.env, "STUB_MODE":mode}
        p = subprocess.Popen(["/bin/bash", str(self.work / script)], cwd=self.work, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, start_new_session=True, **kwargs)
        self.children.append(p)
        return p

    def run_script(self, mode="ok", script="qwen4-up.sh"):
        p = self.start(mode, script)
        out, _ = p.communicate(timeout=12)
        return p.returncode, out

    def run_tty(self, mode, reply):
        master, slave = pty.openpty()
        p = subprocess.Popen(["/bin/bash", str(self.work / "qwen4-up.sh")], cwd=self.work,
                             env={**self.env, "STUB_MODE":mode}, stdin=slave, stdout=slave, stderr=slave,
                             start_new_session=True)
        self.children.append(p)
        os.close(slave)
        output = b""
        sent = False
        deadline = time.monotonic() + 12
        try:
            while time.monotonic() < deadline:
                if select.select([master], [], [], .05)[0]:
                    try:
                        part = os.read(master, 65536)
                    except OSError:
                        break
                    if not part:
                        break
                    output += part
                    if not sent and ("保留机器" in output.decode(errors="replace") or "是否继续" in output.decode(errors="replace")):
                        os.write(master, reply.encode())
                        sent = True
                if p.poll() is not None:
                    break
            p.wait(timeout=2)
            return p.returncode, output.decode(errors="replace"), sent
        finally:
            os.close(master)

    def test_model_check_failure_returns_nonzero_with_card(self):
        code, out = self.run_script("model_fail")
        self.assertNotEqual(code, 0)
        self.assertIn("ANTHROPIC_BASE_URL=", out)

    def test_proxy_check_failure_returns_nonzero_with_card(self):
        code, out = self.run_script("proxy_fail")
        self.assertNotEqual(code, 0)
        self.assertIn("ANTHROPIC_BASE_URL=", out)

    def test_thinking_then_text_is_accepted_and_test_disables_thinking(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        self.assertIn("部署完成", out)
        cc = next(c for c in self.calls() if c[0] == "curl" and any(v.endswith("/messages") for v in c))
        body = json.loads(cc[cc.index("-d")+1])
        self.assertEqual(body["thinking"], {"type":"disabled"})
        self.assertGreaterEqual(body["max_tokens"], 512)

    def test_thinking_only_is_failure(self):
        code, out = self.run_script("thinking_only")
        self.assertNotEqual(code, 0)
        self.assertNotIn("✅ Qwen4 部署完成", out)

    def test_noninteractive_failure_keeps_session_and_unlocks(self):
        code, out = self.run_script("new_fail")
        self.assertNotEqual(code, 0)
        self.assertIn("计费", out)
        self.assertIn("colab stop -s qwen4", out)
        self.assertFalse(any(c[:2] == ["colab","stop"] for c in self.calls()))
        self.assertFalse((self.work / ".qwen4-up.lock").exists())

    def test_new_failure_tty_can_release(self):
        code, out, sent = self.run_tty("new_fail", "2\n")
        self.assertTrue(sent, out)
        self.assertNotEqual(code, 0)
        self.assertTrue(any(c[:2] == ["colab","stop"] for c in self.calls()))

    def test_new_failure_tty_defaults_to_keep(self):
        code, out, sent = self.run_tty("new_fail", "\n")
        self.assertTrue(sent, out)
        self.assertNotEqual(code, 0)
        self.assertFalse(any(c[:2] == ["colab","stop"] for c in self.calls()))

    def test_reused_session_failure_never_offers_release(self):
        code, out, sent = self.run_tty("reuse_fail", "2\n")
        self.assertNotEqual(code, 0)
        self.assertFalse(sent, out)
        self.assertIn("复用", out)
        self.assertFalse(any(c[:2] == ["colab","stop"] for c in self.calls()))

    def test_release_failure_is_reported(self):
        code, out, sent = self.run_tty("release_fail", "2\n")
        self.assertTrue(sent, out)
        self.assertNotEqual(code, 0)
        self.assertIn("释放机器失败", out)

    def test_signal_warns_and_releases_lock(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=sig):
                (self.root / "ready").unlink(missing_ok=True)
                p = self.start("blocking")
                deadline = time.monotonic() + 5
                while not (self.root / "ready").exists() and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue((self.root / "ready").exists())
                os.killpg(p.pid, sig)
                out, _ = p.communicate(timeout=5)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("计费", out)
                self.assertFalse((self.work / ".qwen4-up.lock").exists())

    def test_term_to_shell_pid_interrupts_long_deployment(self):
        p = self.start("blocking")
        deadline = time.monotonic() + 5
        while not (self.root / "ready").exists() and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue((self.root / "ready").exists())
        p.send_signal(signal.SIGTERM)
        try:
            out, _ = p.communicate(timeout=4)
        except subprocess.TimeoutExpired:
            self.fail("TERM sent only to shell PID did not interrupt deployment")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("计费", out)
        self.assertFalse((self.work / ".qwen4-up.lock").exists())

    def test_slow_startup_gets_ready_after_thirty_virtual_seconds(self):
        code, out = self.run_script("slow_ready")
        self.assertEqual(code, 0, out)
        self.assertGreaterEqual(float((self.root / "clock").read_text()), 30)

    def test_never_ready_times_out(self):
        code, out = self.run_script("never_ready")
        self.assertNotEqual(code, 0)
        self.assertIn("超时", out)
        self.assertLessEqual(float((self.root / "clock").read_text()), 122)
        self.assertFalse((self.work / ".qwen4-up.lock").exists())

    def test_all_curl_calls_have_time_limits_and_ssh_binds_loopback(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        for c in self.calls():
            if c[0] == "curl":
                self.assertIn("--connect-timeout", c)
                self.assertIn("--max-time", c)
        ssh = next(c for c in self.calls() if c[0] == "ssh")
        self.assertIn("127.0.0.1:8080:127.0.0.1:18080", ssh)
        self.assertIn("ExitOnForwardFailure=yes", ssh)

    def test_second_start_is_rejected_without_disturbing_first(self):
        first = self.start("blocking")
        deadline = time.monotonic() + 5
        while not (self.root / "ready").exists() and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue((self.root / "ready").exists())
        code, out = self.run_script()
        self.assertNotEqual(code, 0)
        self.assertIn("启动", out)
        self.assertIsNone(first.poll())
        self.assertTrue((self.work / ".qwen4-up.lock").exists())
        (self.root / "continue").touch()
        out, _ = first.communicate(timeout=10)
        self.assertEqual(first.returncode, 0, out)

    def test_stale_lock_is_identified(self):
        lock = self.work / ".qwen4-up.lock"
        lock.mkdir()
        (lock / "owner.json").write_text(json.dumps({"pid":99999999,"started":"old"}))
        code, out = self.run_script()
        self.assertNotEqual(code, 0)
        self.assertIn("残留", out)

    def test_stale_unlock_serializes_with_new_lock_owner(self):
        lock = self.work / ".qwen4-up.lock"
        lock.mkdir()
        (lock / "owner.json").write_text(json.dumps({"pid":99999999,"started":"old"}))
        with (self.work / ".qwen4-lock.guard").open("w") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            p = subprocess.Popen([sys.executable, str(self.work / "scripts/qwen4_runtime.py"), "unlock-stale"],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            self.children.append(p)
            time.sleep(.2)
            self.assertIsNone(p.poll(), "stale unlock ignored the mutation guard")
            (lock / "owner.json").write_text(json.dumps({"pid":os.getpid(),"started":""}))
            fcntl.flock(guard, fcntl.LOCK_UN)
        out, _ = p.communicate(timeout=3)
        self.assertNotEqual(p.returncode, 0, out)
        self.assertTrue((lock / "owner.json").exists())

    def test_success_records_pids_and_ports_and_down_stops_owned_processes(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        state = json.loads((self.work / ".qwen4-state").read_text())
        self.assertEqual(state["model_port"], 8080)
        self.assertEqual(state["cc_port"], 4000)
        for kind in ("ssh", "litellm"):
            self.assertEqual(state[kind]["pid"], int((self.root / (kind+".pid")).read_text()))
        code, out = self.run_script(script="qwen4-down.sh")
        self.assertEqual(code, 0, out)
        self.assertIn("已关机", out)
        for kind in ("ssh", "litellm"):
            result = subprocess.run(["ps", "-p", str(state[kind]["pid"]), "-o", "state="], capture_output=True, text=True)
            self.assertTrue(result.returncode != 0 or "Z" in result.stdout, result.stdout)

    def test_missing_state_fallback_stops_only_this_project(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        pids = [int((self.root / (kind + ".pid")).read_text()) for kind in ("ssh", "litellm")]
        (self.work / ".qwen4-state").unlink()
        outsider = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)",
                                     "litellm", "--config", str(self.root / "another-project" / "litellm-qwen4.runtime.yaml")],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        self.children.append(outsider)
        code, out = self.run_script(script="qwen4-down.sh")
        self.assertEqual(code, 0, out)
        self.assertIsNone(outsider.poll())
        for pid in pids:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "state="], capture_output=True, text=True)
            self.assertTrue(result.returncode != 0 or "Z" in result.stdout, result.stdout)

    def test_unrelated_pid_in_state_is_not_terminated(self):
        outsider = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        self.children.append(outsider)
        state = {"project":str(self.work.resolve()), "ssh":{"pid":outsider.pid,"started":"reused PID"},
                 "litellm":{"pid":0,"started":""}}
        (self.work / ".qwen4-state").write_text(json.dumps(state))
        code, out = self.run_script(script="qwen4-down.sh")
        self.assertEqual(code, 0, out)
        self.assertIsNone(outsider.poll())

    def test_automatic_port_increment_is_preserved(self):
        code, out = self.run_script("ports_busy")
        self.assertEqual(code, 0, out)
        self.assertIn("127.0.0.1:4001", out)
        self.assertIn("127.0.0.1:8081/v1", out)

    def test_printed_claude_command_sets_output_and_thinking_limits(self):
        code, out = self.run_script("ports_busy")
        self.assertEqual(code, 0, out)
        launcher = self.bin / "claude"
        launcher.write_text("#!" + sys.executable + "\nimport json,os\nprint(json.dumps({k:os.environ.get(k) for k in ('CLAUDE_CODE_MAX_OUTPUT_TOKENS','MAX_THINKING_TOKENS','ANTHROPIC_BASE_URL')}))\n")
        launcher.chmod(0o755)
        command = next(line.strip() for line in out.splitlines() if "claude --model" in line)
        result = subprocess.run(["/bin/bash", "-c", command], env=self.env, capture_output=True, text=True, check=True)
        values = json.loads(result.stdout)
        self.assertEqual(values["CLAUDE_CODE_MAX_OUTPUT_TOKENS"], "8192")
        self.assertEqual(values["MAX_THINKING_TOKENS"], "4096")
        self.assertEqual(values["ANTHROPIC_BASE_URL"], "http://127.0.0.1:4001")

    def assert_processes_running(self, pids):
        for pid in pids:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "state="], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            self.assertNotIn("Z", result.stdout)

    def test_second_completed_start_noninteractive_preserves_connections(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        saved = (self.work / ".qwen4-state").read_bytes()
        pids = [int((self.root / (kind + ".pid")).read_text()) for kind in ("ssh", "litellm")]
        calls_before = len(self.calls())
        code, out = self.run_script()
        self.assertNotEqual(code, 0, out)
        self.assertIn("正在运行", out)
        self.assert_processes_running(pids)
        self.assertEqual((self.work / ".qwen4-state").read_bytes(), saved)
        self.assertFalse(any(c[:2] == ["colab", "exec"] for c in self.calls()[calls_before:]))

    def test_second_completed_start_tty_defaults_to_cancel(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        pids = [int((self.root / (kind + ".pid")).read_text()) for kind in ("ssh", "litellm")]
        for answer in ("\n", "n\n"):
            with self.subTest(answer=answer):
                code, out, sent = self.run_tty("ok", answer)
                self.assertTrue(sent, out)
                self.assertNotEqual(code, 0, out)
                self.assert_processes_running(pids)
                self.assertFalse((self.work / ".qwen4-up.lock").exists())

    def test_second_completed_start_tty_confirmation_replaces_connections(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        pids = [int((self.root / (kind + ".pid")).read_text()) for kind in ("ssh", "litellm")]
        code, out, sent = self.run_tty("ok", "y\n")
        self.assertTrue(sent, out)
        self.assertEqual(code, 0, out)
        new_pids = [int((self.root / (kind + ".pid")).read_text()) for kind in ("ssh", "litellm")]
        self.assertTrue(all(old != new for old, new in zip(pids, new_pids)))
        self.assert_processes_running(new_pids)
        for pid in pids:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "state="], capture_output=True, text=True)
            self.assertTrue(result.returncode != 0 or "Z" in result.stdout, result.stdout)

    def test_restart_without_state_still_preserves_connections(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        pids = [int((self.root / (kind + ".pid")).read_text()) for kind in ("ssh", "litellm")]
        (self.work / ".qwen4-state").unlink()
        code, out = self.run_script()
        self.assertNotEqual(code, 0, out)
        self.assert_processes_running(pids)
        self.assertFalse((self.work / ".qwen4-state").exists())

    def test_low_balance_tty_can_decline_before_allocating(self):
        code, out, sent = self.run_tty("low_balance", "n\n")
        self.assertTrue(sent, out)
        self.assertNotEqual(code, 0)
        self.assertIn("15", out)
        self.assertIn("colab logout", out)
        self.assertFalse(any(c[:2] == ["colab","new"] for c in self.calls()))

    def test_low_balance_noninteractive_requires_explicit_confirmation(self):
        code, out = self.run_script("low_balance")
        self.assertNotEqual(code, 0)
        self.assertFalse(any(c[:2] == ["colab","new"] for c in self.calls()))

    def test_low_balance_tty_can_confirm_and_continue(self):
        code, out, sent = self.run_tty("low_balance", "y\n")
        self.assertTrue(sent, out)
        self.assertEqual(code, 0, out)
        self.assertTrue(any(c[:2] == ["colab","new"] for c in self.calls()))

    def test_low_balance_explicit_noninteractive_override(self):
        self.env["QWEN4_CONTINUE_LOW_BALANCE"] = "1"
        code, out = self.run_script("low_balance")
        self.assertEqual(code, 0, out)

    def test_sufficient_balance_and_bad_usage_do_not_block(self):
        for mode in ("ok", "usage_bad"):
            with self.subTest(mode=mode):
                code, out = self.run_script(mode)
                self.assertEqual(code, 0, out)
                if mode == "ok":
                    self.assertNotIn("是否继续", out)
                else:
                    self.assertIn("无法确认余额", out)
                code, out = self.run_script(script="qwen4-down.sh")
                self.assertEqual(code, 0, out)

    def test_fresh_setup_creates_ssh_and_executable_launchers(self):
        setup = self.work / "setup-mac.sh"
        ssh_dir = self.root / "test-ssh"
        setup.write_text(setup.read_text().replace("~/.ssh", str(ssh_dir)))
        code, out = self.run_script(script="setup-mac.sh")
        self.assertEqual(code, 0, out)
        self.assertTrue((ssh_dir / "id_ed25519").exists())
        self.assertEqual(ssh_dir.stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o111 for p in self.work.glob("*.command")))

    def test_shutdown_failure_does_not_claim_success(self):
        code, out = self.run_script("release_fail", "qwen4-down.sh")
        self.assertNotEqual(code, 0)
        self.assertNotIn("✅ 已关机", out)

class NotebookTests(unittest.TestCase):
    def simulate_readiness(self, ready_at=None):
        notebook = json.loads((PROJECT / "Qwen4-35B-A3B-Colab.ipynb").read_text())
        source = "".join(notebook["cells"][4]["source"])
        elapsed = [0]
        sub = types.ModuleType("subprocess")
        sub.run = lambda *args, **kw: None
        sub.Popen = lambda *args, **kw: types.SimpleNamespace(poll=lambda:None)
        sub.STDOUT = -2
        clock = types.ModuleType("time")
        clock.sleep = lambda n: elapsed.__setitem__(0, elapsed[0] + n)
        clock.monotonic = lambda: elapsed[0]
        requests = types.ModuleType("requests")
        requests.get = lambda *args, **kw: types.SimpleNamespace(status_code=200 if ready_at is not None and elapsed[0] >= ready_at else 503)
        requests.RequestException = RuntimeError
        replacements = {"subprocess":sub,"time":clock,"requests":requests}
        old = {key:sys.modules.get(key) for key in replacements}
        sys.modules.update(replacements)
        with tempfile.TemporaryDirectory() as folder:
            context = {"WORK":folder,"BIN":"/content/qwen4/llama.cpp/build/bin/llama-server",
                       "MODEL":"fixture.gguf","ALIAS":"test","PORT":18080,"CTX_SIZE":65536,"USE_MTP":False}
            try:
                failure = None
                try:
                    exec(compile(source, "notebook-start", "exec"), context)
                except TimeoutError as error:
                    failure = error
                return elapsed[0], failure
            finally:
                if "log" in context:
                    context["log"].close()
                for key, value in old.items():
                    if value is None:
                        sys.modules.pop(key, None)
                    else:
                        sys.modules[key] = value

    def test_notebook_readiness_has_total_600_second_deadline(self):
        elapsed, failure = self.simulate_readiness()
        self.assertIsInstance(failure, TimeoutError)
        self.assertGreaterEqual(elapsed, 600)
        self.assertLessEqual(elapsed, 602)

    def test_notebook_load_after_five_minutes_is_accepted(self):
        elapsed, failure = self.simulate_readiness(ready_at=300)
        self.assertIsNone(failure, repr(failure))
        self.assertGreaterEqual(elapsed, 300)

    def test_restart_does_not_match_other_model_servers(self):
        notebook = json.loads((PROJECT / "Qwen4-35B-A3B-Colab.ipynb").read_text())
        source = "".join(notebook["cells"][4]["source"])
        calls = []
        process = types.SimpleNamespace(poll=lambda:None)
        sub = types.ModuleType("subprocess")
        sub.run = lambda args, **kw: calls.append(args)
        sub.Popen = lambda *args, **kw: process
        sub.STDOUT = -2
        clock = types.ModuleType("time")
        clock.sleep = lambda _: None
        clock.monotonic = lambda: 0
        requests = types.ModuleType("requests")
        requests.get = lambda *args, **kw: types.SimpleNamespace(status_code=200)
        requests.RequestException = RuntimeError
        replacements = {"subprocess":sub,"time":clock,"requests":requests}
        old = {key:sys.modules.get(key) for key in replacements}
        sys.modules.update(replacements)
        with tempfile.TemporaryDirectory() as folder:
            context = {"WORK":folder,"BIN":"/content/qwen4/llama.cpp/build/bin/llama-server",
                       "MODEL":"fixture.gguf","ALIAS":"test","PORT":18080,"CTX_SIZE":65536,"USE_MTP":False}
            try:
                exec(compile(source, "notebook-start", "exec"), context)
                pattern = next(c[2] for c in calls if c[:2] == ["pkill","-f"])
                self.assertIsNotNone(re.search(pattern, "/content/qwen4/llama.cpp/build/bin/llama-server --port 18080"))
                self.assertIsNone(re.search(pattern, "/content/other/llama-server --port 9000"))
            finally:
                if "log" in context:
                    context["log"].close()
                for key, value in old.items():
                    if value is None:
                        sys.modules.pop(key, None)
                    else:
                        sys.modules[key] = value

    def chat_context(self, response=None, exception=RuntimeError):
        notebook = json.loads((PROJECT / "Qwen4-35B-A3B-Colab.ipynb").read_text())
        cell = next(c for c in notebook["cells"] if c["cell_type"] == "code" and "def chat(" in "".join(c["source"]))
        tree = ast.parse("".join(cell["source"]))
        tree.body = [s for s in tree.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Name) and s.value.func.id == "chat")]
        request = types.ModuleType("requests")
        if response is None:
            request.post = lambda *a, **k: (_ for _ in ()).throw(exception("network failed"))
        else:
            request.post = lambda *a, **k: types.SimpleNamespace(raise_for_status=lambda:None, json=lambda:response)
        old = sys.modules.get("requests")
        sys.modules["requests"] = request
        context = {"ALIAS":"test","PORT":18080}
        try:
            exec(compile(tree, "notebook-chat", "exec"), context)
        finally:
            if old is None:
                del sys.modules["requests"]
            else:
                sys.modules["requests"] = old
        return context

    def test_failed_request_rolls_back_only_new_user_message(self):
        ctx = self.chat_context()
        ctx["history"].extend([{"role":"user","content":"old"},{"role":"assistant","content":"answer"}])
        before = list(ctx["history"])
        with self.assertRaises(RuntimeError):
            ctx["chat"]("retry")
        self.assertEqual(ctx["history"], before)

    def test_empty_reply_does_not_pollute_history(self):
        ctx = self.chat_context({"choices":[{"message":{"content":None,"reasoning_content":"reason"}}]})
        with self.assertRaises(RuntimeError):
            ctx["chat"]("question")
        self.assertEqual(ctx["history"], [])

    def test_keyboard_interrupt_rolls_back_history(self):
        ctx = self.chat_context(exception=KeyboardInterrupt)
        with self.assertRaises(KeyboardInterrupt):
            ctx["chat"]("interrupted question")
        self.assertEqual(ctx["history"], [])

    def test_successful_reply_adds_one_complete_turn(self):
        ctx = self.chat_context({"choices":[{"message":{"content":"answer"}}],"usage":{"completion_tokens":1}})
        self.assertEqual(ctx["chat"]("question"), "answer")
        self.assertEqual([m["role"] for m in ctx["history"]], ["user","assistant"])

if __name__ == "__main__":
    unittest.main()
