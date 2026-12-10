"""Developer checks. These do not constitute independent QA or Human acceptance."""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import queue
import threading
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
from adapt_mcp.access import AccessError, canonical_path, load_root, MAX_INPUT, RootBinding
from adapt_mcp.server import get_state, main, payload_bytes, MAX_PAYLOAD, diagnostic

# Literal schema/fixture expectations are specified here, not obtained from the reader.
EXPECTED_FIELDS = ("ProjectName", "ProjectType", "DeploymentMode", "RoutingMode",
    "InitializationMode", "SourceTruthVersion", "ActiveMilestone", "ActiveCycle",
    "ActiveHandoff", "CurrentAuthority", "ExecutionReadiness", "CurrentPhase",
    "ActiveWorkcell", "Blocked", "ActiveBlockers", "ActiveGaps", "LastAction",
    "LastContextDelta", "NextExpectedAction", "LastConsolidatedAt", "Notes")


def values(kind="idle"):
    result = dict(zip(EXPECTED_FIELDS, ("Fixture", "Synthetic", "MODE_B_REQUIREMENTS_ONLY",
        "PROTECTED_DEFAULT", "FULL_EXTERNAL_ADAPT_INSTANCE_SCAFFOLD", "NONE", "NONE",
        "NONE", "NONE", "Director Lane", "NEEDS_CONTEXT", "INITIALIZED", "NONE", "NO",
        "NONE", "NONE", "NONE", "NONE", "Prepare context", "2026-12-08T00:00:00+08:00", "Literal notes")))
    if kind == "blocked":
        result.update(Blocked="YES", ActiveBlockers="BLK-900", ExecutionReadiness="BLOCKED")
    elif kind == "unicode":
        result.update(ProjectName="試験 🐈", Notes=r"α \| β \\\| 字", LastConsolidatedAt="UNCHANGED_LITERAL")
    return result


def document(expected):
    return "# Synthetic\n\n## Control Plane State\n\n| Field | Value |\n|---|---|\n" + "".join(
        f"| {field} | {value} |\n" for field, value in expected.items())


def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


class RuntimeChecks(unittest.TestCase):
    def setUp(self):
        self.sandbox = tempfile.TemporaryDirectory(prefix="adapt-mcp-dev-")
        self.addCleanup(self.sandbox.cleanup)
        self.base = Path(self.sandbox.name).resolve()
        self.root = self.base / "fixture"
        self.cp = self.root / "02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md"
        self.cp.parent.mkdir(parents=True)
        self.expected = values()
        self.cp.write_text(document(self.expected), encoding="utf-8")
        self.config = self.base / "trusted.json"
        self.config.write_text(json.dumps({"schemaVersion": 1, "instanceRoot": str(self.root)}), encoding="utf-8")
        self.binding = load_root(str(self.config))

    def test_three_fixtures_ten_calls_and_no_mutation(self):
        for kind in ("idle", "blocked", "unicode"):
            with self.subTest(kind=kind):
                expected = values(kind)
                self.cp.write_text(document(expected), encoding="utf-8")
                before = inventory(self.root)
                for _ in range(10):
                    result = get_state(self.binding)
                    self.assertEqual(list(result), ["controlPlane"])
                    self.assertEqual(list(result["controlPlane"]), list(EXPECTED_FIELDS))
                    self.assertEqual(result["controlPlane"], expected)
                self.assertEqual(inventory(self.root), before)

    def test_fresh_binding_and_authorized_change(self):
        self.assertEqual(get_state(load_root(str(self.config))), {"controlPlane": self.expected})
        self.expected["LastAction"] = "Changed fixture explicitly"
        self.cp.write_text(document(self.expected), encoding="utf-8")
        self.assertEqual(get_state(self.binding), {"controlPlane": self.expected})

    def test_malformed_data_and_unchanged_target(self):
        valid = document(self.expected)
        cases = {
            "missing_field": valid.replace("| Blocked | NO |\n", ""),
            "duplicate_field": valid + "| Blocked | YES |\n",
            "unexpected_field": valid + "| SECRET_RAW_FIELD | SECRET_VALUE |\n",
            "missing_section": valid.replace("## Control Plane State", "## Other"),
            "duplicate_section": valid + "\n## Control Plane State\n",
            "malformed_row": valid.replace("| Blocked | NO |", "| Blocked | NO | extra |"),
            "malformed_header": valid.replace("| Field | Value |", "| Wrong | Value |"),
            "interrupted_table": valid.replace("| Blocked | NO |", "\n| Blocked | NO |"),
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                self.cp.write_text(text, encoding="utf-8")
                before = inventory(self.root)
                with self.assertRaises(AccessError) as raised:
                    get_state(self.binding)
                self.assertLessEqual(len(str(raised.exception).encode()), 1024)
                self.assertNotIn("SECRET", str(raised.exception))
                self.assertNotIn(str(self.root), str(raised.exception))
                self.assertEqual(inventory(self.root), before)

    def test_invalid_encoding(self):
        self.cp.write_bytes(b"\xff\xfe\x80")
        with self.assertRaises(AccessError):
            get_state(self.binding)

    def test_missing_file(self):
        self.cp.unlink()
        with self.assertRaises(AccessError):
            get_state(self.binding)

    def test_input_boundaries(self):
        base = document(self.expected).encode("utf-8")
        for size in (MAX_INPUT - 1, MAX_INPUT, MAX_INPUT + 1):
            with self.subTest(size=size):
                # Padding before the section is not Control Plane data.
                self.cp.write_bytes(b"x" * (size - len(base) - 1) + b"\n" + base)
                self.assertEqual(self.cp.stat().st_size, size)
                if size <= MAX_INPUT:
                    self.assertEqual(get_state(self.binding), {"controlPlane": self.expected})
                else:
                    with self.assertRaises(AccessError):
                        get_state(self.binding)

    def test_serialized_output_boundaries(self):
        self.expected["Notes"] = ""
        empty_size = len(json.dumps(self.expected, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        for size in (MAX_PAYLOAD - 1, MAX_PAYLOAD, MAX_PAYLOAD + 1):
            with self.subTest(size=size):
                self.expected["Notes"] = "x" * (size - empty_size)
                self.assertEqual(len(json.dumps(self.expected, ensure_ascii=False, separators=(",", ":")).encode("utf-8")), size)
                self.cp.write_text(document(self.expected), encoding="utf-8")
                if size <= MAX_PAYLOAD:
                    self.assertEqual(get_state(self.binding), {"controlPlane": self.expected})
                else:
                    with self.assertRaises(AccessError):
                        get_state(self.binding)

    def test_multibyte_payload_measurement(self):
        state = values("unicode")
        self.assertEqual(payload_bytes(state), json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        self.assertGreater(len(payload_bytes(state)), len(payload_bytes(state).decode("utf-8")))

    def test_strict_config(self):
        valid = self.config.read_text()
        for text in (valid[:-1] + ',"extra":true}', valid[:-1] + ',"schemaVersion":1}',
                     valid.replace('"schemaVersion": 1', '"schemaVersion": true'),
                     '[]', '{}', '\ufeff' + valid, valid.replace('"schemaVersion": 1', '"schemaVersion": 2')):
            with self.subTest(text=text[:30]):
                self.config.write_text(text, encoding="utf-8")
                with self.assertRaises(AccessError):
                    load_root(str(self.config))
        self.config.write_text("x" * 8193)
        with self.assertRaises(AccessError):
            load_root(str(self.config))

    def test_config_inside_target_rejected(self):
        inside = self.root / "untrusted.json"
        inside.write_bytes(self.config.read_bytes())
        with self.assertRaises(AccessError):
            load_root(str(inside))

    def test_bad_paths(self):
        for path in ("", ".", "../fixture", str(self.root / ".." / "fixture"), "https://host/fixture",
                     "//host/share/fixture", "\\\\host\\share\\fixture", str(self.root / "missing"),
                     str(self.root) + ":stream", "\\\\?\\" + str(self.root), "C:relative"):
            with self.subTest(path=path):
                with self.assertRaises(AccessError):
                    canonical_path(path)
        gitdir = self.base / ".git" / "fixture"
        gitdir.mkdir(parents=True)
        with self.assertRaises(AccessError):
            canonical_path(str(gitdir))

    def test_hardlinked_artifact_rejected(self):
        os.link(self.cp, self.base / "other-hardlink")
        with self.assertRaises(AccessError):
            get_state(self.binding)

    def test_changed_root_identity_rejected(self):
        moved = self.base / "previous-root"
        self.root.rename(moved)
        self.cp.parent.mkdir(parents=True)
        self.cp.write_text(document(self.expected), encoding="utf-8")
        with self.assertRaises(AccessError):
            get_state(self.binding)

    def test_actual_opened_root_identity_is_verified(self):
        wrong = RootBinding(self.binding.path, self.binding.device, self.binding.inode + 1)
        # Isolate the actual-handle check from the supplementary path-stat checks.
        with patch.object(RootBinding, "validate", return_value=None):
            with self.assertRaises(AccessError):
                get_state(wrong)

    def test_unavailable_read(self):
        with patch("adapt_mcp.access.os.read", side_effect=PermissionError("secret path")):
            with self.assertRaises(AccessError) as raised:
                get_state(self.binding)
        self.assertNotIn("secret", str(raised.exception))

    def test_cli_and_diagnostic_errors_are_bounded(self):
        for args in ([], ["--unknown", "SECRET" * 10000], ["--config", str(self.config), "extra"]):
            stream = io.StringIO()
            with contextlib.redirect_stderr(stream):
                self.assertEqual(main(args), 2)
            self.assertLess(len(stream.getvalue().encode("utf-8")), 1024)
            self.assertNotIn("SECRET", stream.getvalue())
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream):
            diagnostic("🐈" * 4096)
        self.assertLess(len(stream.getvalue().encode("utf-8")), 4096)

    def test_actual_stdio_protocol_and_denials(self):
        env = dict(os.environ, PYTHONPATH=str(SOURCE), PYTHONDONTWRITEBYTECODE="1")
        process = subprocess.Popen([sys.executable, "-B", "-m", "adapt_mcp", "--config", str(self.config)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", env=env, cwd=self.base)
        self.addCleanup(lambda: process.kill() if process.poll() is None else None)
        lines = queue.Queue()
        def receive():
            for line in process.stdout:
                lines.put(line)
        thread = threading.Thread(target=receive, daemon=True)
        thread.start()
        serial = 0
        def request(method, params=None):
            nonlocal serial
            serial += 1
            message = {"jsonrpc": "2.0", "id": serial, "method": method}
            if params is not None:
                message["params"] = params
            process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
            process.stdin.flush()
            while True:
                response = json.loads(lines.get(timeout=30))
                if response.get("id") == serial:
                    return response
        try:
            initialized = request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "adapt-developer-check", "version": "1"}})
            self.assertEqual(initialized["result"]["serverInfo"]["name"], "adapt-mcp")
            process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
            process.stdin.flush()
            tools = request("tools/list")["result"]["tools"]
            self.assertEqual([t["name"] for t in tools], ["adapt_state", "adapt_capabilities", "adapt_scaffold_plan"])
            for _ in range(10):
                result = request("tools/call", {"name": "adapt_state", "arguments": {}})["result"]
                self.assertFalse(result.get("isError", False), result)
                self.assertEqual(result["structuredContent"], {"controlPlane": self.expected})
            for params in ({"name": "adapt_state", "arguments": {"path": "SECRET"}},
                           {"name": "unsupported" * 1000, "arguments": {}},
                           {"name": "adapt_state"}, {"name": "adapt_state", "arguments": None},
                           {"name": "adapt_state", "arguments": []},
                           {"name": "adapt_state", "arguments": {}, "extra": True}):
                response = request("tools/call", params)
                if "error" in response:
                    self.assertLess(len(response["error"]["message"].encode()), 1024)
                else:
                    self.assertTrue(response["result"]["isError"], response)
                    self.assertLess(len(response["result"]["content"][0]["text"].encode()), 1024)
                self.assertNotIn("SECRET", json.dumps(response))
            unsupported = request("SECRET" * 1000, {"sensitive": "not returned"})
            self.assertIn("error", unsupported)
            self.assertLess(len(unsupported["error"]["message"].encode()), 1024)
            self.assertNotIn("SECRET", json.dumps(unsupported))
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.stdout.close()
            stderr = process.stderr.read()
            process.stderr.close()
        self.assertEqual(process.returncode, 0, stderr)
        self.assertEqual(stderr, "")


if __name__ == "__main__":
    unittest.main()
