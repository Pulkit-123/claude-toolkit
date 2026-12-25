import datetime as dt
import io
import json
import os
import tempfile
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import idle_guard
import usage_report


class UsageReportTests(unittest.TestCase):
    def test_load_omitted_cache_creation_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "proj", "sess.jsonl")
            os.makedirs(os.path.dirname(path))
            row = {
                "type": "assistant",
                "timestamp": "2026-12-01T10:00:00Z",
                "message": {
                    "id": "m1",
                    "usage": {
                        "input_tokens": 10,
                        "cache_creation": {"ephemeral_1h_input_tokens": 1000},
                        "output_tokens": 5,
                    },
                },
            }
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
            since = dt.datetime(2026, 12, 1, 0, 0, tzinfo=dt.timezone.utc)
            with mock.patch.object(usage_report, "ROOT", tmp):
                calls, _, _ = usage_report.load(since)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["size"], 1010)
            self.assertEqual(calls[0]["written"], 1000)
            self.assertEqual(calls[0]["write"], 2000.0)

    def test_load_null_token_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "proj", "sess.jsonl")
            os.makedirs(os.path.dirname(path))
            row = {
                "type": "assistant",
                "timestamp": "2026-12-01T10:00:00Z",
                "message": {
                    "id": "m1",
                    "usage": {
                        "input_tokens": None,
                        "cache_read_input_tokens": 100,
                        "cache_creation_input_tokens": None,
                        "cache_creation": {
                            "ephemeral_1h_input_tokens": None,
                            "ephemeral_5m_input_tokens": None,
                        },
                        "output_tokens": None,
                    },
                },
            }
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
            since = dt.datetime(2026, 12, 1, 0, 0, tzinfo=dt.timezone.utc)
            with mock.patch.object(usage_report, "ROOT", tmp):
                calls, _, _ = usage_report.load(since)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["size"], 100)
            self.assertEqual(calls[0]["in"], 5.0)
            self.assertEqual(calls[0]["out"], 0.0)

    def test_typed_days_respects_since_timestamp_and_null_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sess.jsonl")
            rows = [
                {"type": "user", "timestamp": "2026-12-01T08:00:00Z", "message": {"content": "early"}},
                {
                    "type": "user",
                    "timestamp": "2026-12-01T14:00:00Z",
                    "message": {"content": [{"type": "text", "text": None}, {"type": "text", "text": "late"}]},
                },
            ]
            with open(path, "w", encoding="utf-8") as handle:
                handle.writelines(json.dumps(r) + "\n" for r in rows)
            since = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)
            days = usage_report.typed_days([{"path": path, "side": False}], since=since)
            self.assertEqual(len(days), 1)

    def test_simulate_ignores_real_compaction_when_window_is_larger(self):
        calls = [
            {"path": "p.jsonl", "side": False, "size": 300_000, "in": 300_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 380_000, "in": 380_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 100_000, "in": 100_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 150_000, "in": 150_000.0, "out": 0.0},
        ]
        total, compactions = usage_report.simulate(calls, 1_000_000)
        self.assertEqual(compactions, 0)
        self.assertEqual(total, 1_490_000.0)

    def test_simulate_smaller_window_uses_real_compaction_floor(self):
        calls = [
            {"path": "p.jsonl", "side": False, "size": 150_000, "in": 150_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 200_000, "in": 200_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 250_000, "in": 250_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 100_000, "in": 100_000.0, "out": 0.0},
            {"path": "p.jsonl", "side": False, "size": 120_000, "in": 120_000.0, "out": 0.0},
        ]
        total, compactions = usage_report.simulate(calls, 200_000)
        self.assertEqual(compactions, 1)
        self.assertEqual(total, 870_000.0)


class IdleGuardTests(unittest.TestCase):
    def test_last_request_handles_none_usage_and_missing_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sess.jsonl")
            rows = [
                {
                    "type": "assistant",
                    "timestamp": "2026-12-01T00:00:00Z",
                    "message": {"usage": {"input_tokens": 100, "cache_read_input_tokens": None}},
                },
                {"type": "assistant", "message": {"usage": {"input_tokens": 250_000}}},
            ]
            with open(path, "w", encoding="utf-8") as handle:
                handle.writelines(json.dumps(r) + "\n" for r in rows)
            self.assertEqual(idle_guard.last_request(path), ("2026-12-01T00:00:00Z", 100))

    def test_main_null_session_id_warns_only_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "sess.jsonl")
            state = os.path.join(tmp, "nested", "state.json")
            row = {
                "type": "assistant",
                "timestamp": "2020-01-01T00:00:00Z",
                "message": {"usage": {"input_tokens": 250_000}},
            }
            with open(transcript, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
            payload = json.dumps({"transcript_path": transcript, "session_id": None, "prompt": "hi"})
            with mock.patch.object(idle_guard, "STATE", state):
                out1, out2 = io.StringIO(), io.StringIO()
                with mock.patch("sys.stdin", io.StringIO(payload)), mock.patch("sys.stdout", out1):
                    idle_guard.main()
                with mock.patch("sys.stdin", io.StringIO(payload)), mock.patch("sys.stdout", out2):
                    idle_guard.main()
            self.assertEqual(json.loads(out1.getvalue())["decision"], "block")
            self.assertEqual(out2.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
