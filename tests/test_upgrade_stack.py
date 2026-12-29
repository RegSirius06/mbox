"""Existing-installation upgrade checks with no host services or credentials."""
from contextlib import nullcontext
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, call

spec = importlib.util.spec_from_file_location('stack', Path(__file__).resolve().parents[1] / 'tools/upgrade-stack.py')
stack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stack)


class TestStack(unittest.TestCase):
    def test_gateway_selection_refuses_missing_or_ambiguous_units(self):
        for state in (True, False):
            with patch.object(stack, "active", return_value=state), self.assertRaises(RuntimeError):
                stack.gateway()
        with patch.object(stack, "active", side_effect=[True, False]):
            self.assertEqual(stack.gateway(), "mbox-quic.service")

    def test_local_probe_signs_only_the_expected_loopback_route(self):
        with tempfile.TemporaryDirectory() as td, patch.object(stack.http.client, "HTTPConnection") as http:
            key = Path(td) / "key"
            key.write_text("11" * 32)
            cfg = dict(listen="127.0.0.1:18449", base_path="/edge", origin_hmac_secret_file=str(key))
            reply = http.return_value.getresponse.return_value
            reply.status, reply.read.return_value = 200, b"ready\n"
            self.assertEqual(stack.origin_get(cfg, "/health/ready"), b"ready\n")
            http.assert_called_once_with("127.0.0.1", 18449, timeout=3)
            args, kw = http.return_value.request.call_args
            self.assertEqual(args, ("GET", "/edge/health/ready"))
            h = kw["headers"]
            data = "\n".join((*args, "", h["X-MBox-Origin-Timestamp"], h["X-MBox-Origin-Nonce"],
                              hashlib.sha256(b"").hexdigest()))
            self.assertEqual(h["X-MBox-Origin-Signature"], hmac.new(bytes([17])*32, data.encode(), "sha256").hexdigest())
            reply.status = 503
            with self.assertRaises(RuntimeError):
                stack.origin_get(cfg, "/health/ready")
            cfg["listen"] = "192.0.2.1:443"
            with self.assertRaises(RuntimeError):
                stack.origin_get(cfg, "/metrics")
            self.assertEqual(http.call_count, 2)

    def test_status_reports_only_available_numeric_counters(self):
        cfg = '{"transport":{"upstream":"127.0.0.1:2080"}}'
        data = b'{"open_buffer_rejects":2,"logical_origins":6,"queued_bytes":false,"other":42}'
        with patch.object(stack, "check_process"), patch.object(stack.Path, "read_text", return_value=cfg), \
                patch.object(stack.socket, "create_connection"), \
                patch.object(stack, "origin_get", side_effect=[b"ready", data]), patch("builtins.print") as printer:
            stack.origin_check()
        printer.assert_called_once_with("ORIGIN_READY", {"open_buffer_rejects": 2, "logical_origins": 6}, flush=True)

    def test_updated_origin_requires_numeric_resource_counters(self):
        cfg = '{"transport":{"upstream":"127.0.0.1:2080"}}'
        counters = ("down_budget_waits", "origin_nonce_capacity_rejects", "reduced_buffer_opens",
                    "queue_budget_rejects", "aptcp_reserved_bytes", "queue_limit_bytes",
                    "replay_bytes", "origin_replay_entries")
        data = dict.fromkeys(stack.COUNTERS, 0)
        with patch.object(stack, "check_process"), patch.object(stack.Path, "read_text", return_value=cfg), \
                patch.object(stack.socket, "create_connection"), patch.object(stack, "origin_get") as get, \
                patch("builtins.print") as printer:
            get.side_effect = [b"ready", json.dumps(data).encode()]
            stack.origin_check(updated=True)
            printer.assert_called_once_with("ORIGIN_READY", data, flush=True)
            for name in counters:
                incomplete = data.copy()
                del incomplete[name]
                for bad in (incomplete, dict(incomplete, **{name: False})):
                    get.side_effect = [b"ready", json.dumps(bad).encode()]
                    with self.assertRaisesRegex(RuntimeError, "counters unavailable"):
                        stack.origin_check(updated=True)

    def test_gateway_rollback_on_failed_check(self):
        with patch.object(stack, "replace_binary") as swap, patch.object(stack, "run") as run, \
                patch.object(stack, "verify_gateway", side_effect=RuntimeError("UDP failed")), \
                patch.object(stack, "restore_gateway") as restore, self.assertRaises(RuntimeError):
            stack.apply_gateway(stack.GATEWAYS[0], "new", "old")
        swap.assert_called_once_with("new")
        run.assert_called_once_with("systemctl", "restart", stack.GATEWAYS[0])
        restore.assert_called_once_with("old")

    def test_atomic_install_and_failed_input(self):
        with tempfile.TemporaryDirectory() as td, patch.object(stack, "BIN", Path(td) / "gateway"):
            candidate = Path(td) / "build"
            candidate.write_bytes(b"new")
            stack.BIN.write_bytes(b"old")
            stack.replace_binary(candidate)
            self.assertEqual(stack.BIN.read_bytes(), b"new")
            with self.assertRaises(FileNotFoundError):
                stack.replace_binary(Path(td) / "missing")
            self.assertEqual(stack.BIN.read_bytes(), b"new")
            self.assertFalse(list(Path(td).glob(".mbox-quic-*")))

    def test_unknown_restore_path_rejected(self):
        with self.assertRaises(RuntimeError):
            stack.restore_gateway("/tmp/other")

    def test_only_active_components_upgraded(self):
        for subs, admin, flag in [(True, True, "--with-subscriptions"), (False, True, "--with-admin"),
                                  (False, False, None)]:
            with tempfile.TemporaryDirectory() as td, patch.object(stack, "BIN", Path(td) / "gateway"), \
                    patch.object(stack.tempfile, "TemporaryDirectory", return_value=nullcontext(td)), \
                    patch.object(stack.tempfile, "mkdtemp", return_value=td+"/backup"), patch.object(stack, "check_process"), \
                    patch.object(stack, "active", return_value=True), patch.object(stack, "verify_gateway"), \
                    patch.object(stack, "apply_gateway"), patch.object(stack, "origin_check"), \
                    patch.object(stack, "run") as run, patch.object(stack.subprocess, "run"):
                (Path(td) / "backup").mkdir()
                stack.BIN.write_bytes(b"old")
                stack.upgrade(stack.GATEWAYS[0], subs, admin)
                expected = [call("mboxctl", "backup", "create"), call("bash", "install.sh", "--upgrade-origin")]
                if flag:
                    expected.append(call("bash", "install.sh", flag))
                self.assertEqual(run.call_args_list, expected)


if __name__ == "__main__":
    unittest.main()
