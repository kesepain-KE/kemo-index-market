from __future__ import annotations

import hashlib
import io
import sys
import json
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import kemo_index as market


def entry(**changes):
    value = {
        "id": "alice-notes",
        "name": "Notes",
        "summary": "A test skill",
        "primary_kind": "skill",
        "version": "1.0.0",
        "compatibility": ">=2.2.0,<3.0.0",
        "supported_scopes": ["user"],
        "package_url": "https://example.test/notes.zip",
        "sha256": "0" * 64,
    }
    value.update(changes)
    return value


def package(value: dict) -> bytes:
    manifest = {key: value[key] for key in (*market.MATCH_KEYS, *market.MATCH_SETS) if key in value}
    manifest.update(schema_version=1, components=[{"kind": value["primary_kind"], "name": "notes",
                                                  "source": "components/notes.zip", "scope": "user",
                                                  "target": "notes"}])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("kemo-package.json", json.dumps(manifest))
    return buffer.getvalue()


class SetupTests(unittest.TestCase):
    def test_guide_must_match_nested_member(self):
        spec = dict(kind="external_deployment", component="notes", guide="SETUP.md",
                    guide_sha256=hashlib.sha256(b"test").hexdigest(), summary="Build", external_network=False,
                    executes_build=True, starts_service=False, runtime_data_policy="preserve")
        row = entry(setup=spec, risk="high")
        def bundle(text):
            inner, outer = io.BytesIO(), io.BytesIO()
            with zipfile.ZipFile(inner, "w") as z:
                z.writestr("SETUP.md", text)
                z.writestr("scripts/healthcheck.py", "print(1)")
            with zipfile.ZipFile(outer, "w") as z:
                z.writestr("kemo-package.json", json.dumps(dict(row, schema_version=1, components=[
                    dict(name="notes", source="components/main.zip", scope="user")])))
                z.writestr("components/main.zip", inner.getvalue())
            raw = outer.getvalue()
            market.inspect_package(raw, dict(row, sha256=hashlib.sha256(raw).hexdigest()))
        bundle("test")
        with self.assertRaises(market.IndexError_):
            bundle("different")
        with self.assertRaises(market.IndexError_):
            market.validate_entry(dict(row, setup=dict(spec, guide="../SETUP.md")))


class OutputTests(unittest.TestCase):
    def test_main_outputs_utf8_when_console_uses_legacy_encoding(self):
        stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        self.addCleanup(stdout.close)
        self.addCleanup(stderr.close)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            market.write_json(root / "registry.json", {"schema_version": 1, "repositories": []})
            market.write_json(root / "candidates.json", {"schema_version": 1, "candidates": []})
            with patch.object(sys, "stdout", stdout), patch.object(sys, "stderr", stderr):
                result = market.main(["--root", str(root), "build"])
            stdout.flush()
            self.assertEqual(result, 0)
            output = stdout.buffer.getvalue().decode("utf-8")
            self.assertIn("汇总索引生成完成", output)
            self.assertEqual(stderr.buffer.getvalue(), b"")


class ValidationTests(unittest.TestCase):
    def test_valid_index_and_duplicate_rejection(self):
        self.assertEqual(market.parse_index(json.dumps({"schema_version": 1, "packages": [entry()]}).encode()), [entry()])
        with self.assertRaisesRegex(market.IndexError_, "重复版本"):
            market.parse_index(json.dumps({"schema_version": 1, "packages": [entry(), entry()]}).encode())

    def test_schema_and_kind_rejection(self):
        with self.assertRaisesRegex(market.IndexError_, "schema_version"):
            market.parse_index(b'{"schema_version": 2, "packages": []}')
        with self.assertRaisesRegex(market.IndexError_, "primary_kind"):
            market.validate_entry(entry(primary_kind="workflow"))
        self.assertEqual(market.validate_entry(entry(primary_kind="super_workflow"))["primary_kind"], "super_workflow")

    def test_hash_and_manifest_validation(self):
        value = entry()
        data = package(value)
        value["sha256"] = hashlib.sha256(data).hexdigest()
        market.inspect_package(data, value)
        with self.assertRaisesRegex(market.IndexError_, "SHA-256"):
            market.inspect_package(data, {**value, "sha256": "0" * 64})
        with self.assertRaisesRegex(market.IndexError_, "不一致"):
            market.inspect_package(data, {**value, "name": "Other"})

    def test_package_path_and_size_rejection(self):
        value = entry()
        with self.assertRaisesRegex(market.IndexError_, "越界"):
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr("../kemo-package.json", "{}")
            market.inspect_package(buffer.getvalue(), {**value, "sha256": hashlib.sha256(buffer.getvalue()).hexdigest()})
        oversized = b"x" * (market.PACKAGE_MAX + 1)
        with self.assertRaisesRegex(market.IndexError_, "16 MiB"):
            market.inspect_package(oversized, {**value, "sha256": hashlib.sha256(oversized).hexdigest()})

    def test_repository_validation_pins_commit_and_checks_package(self):
        value = entry()
        data = package(value)
        value["sha256"] = hashlib.sha256(data).hexdigest()
        index = json.dumps({"schema_version": 1, "packages": [value]}).encode()
        calls = []

        def request(url, *, limit, headers=None):
            calls.append(url)
            if url.endswith("/kemo-index.json"):
                return index, url
            if url.endswith("/notes.zip"):
                return data, "https://release-assets.githubusercontent.com/github-production/signed/expiring"
            raise AssertionError(url)

        with patch.object(market, "repository_info", return_value=("main", "a" * 40)), \
                patch.object(market, "request_bytes", side_effect=request):
            snapshot = market.validate_repository("alice/notes")
        self.assertEqual(snapshot["commit"], "a" * 40)
        self.assertEqual(snapshot["packages"][0]["sha256"], value["sha256"])
        self.assertEqual(snapshot["packages"][0]["package_url"], value["package_url"])
        self.assertIn(market.RAW + "/alice/notes/" + "a" * 40 + "/kemo-index.json", calls)

    def test_add_candidate_writes_snapshot_report_and_candidate(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        path = Path(root.name)
        market.write_json(path / "candidates.json", {"schema_version": 1, "candidates": []})
        snapshot = {"schema_version": 1, "repository": "alice/notes", "branch": "main",
                    "commit": "a" * 40, "validated_at": market.now(), "packages": [entry()]}
        with patch.object(market, "validate_repository", return_value=snapshot):
            candidate = market.add_candidate(path, "alice/notes", discovered_by="test")
        self.assertEqual(candidate["status"], "pending_review")
        self.assertEqual(market.read_json(path / "sources/candidate/alice/notes.json")["repository"], "alice/notes")
        self.assertEqual(market.read_json(path / "reports/candidate/alice/notes.json")["status"], "validated")
        self.assertEqual(market.read_json(path / "candidates.json")["candidates"][0]["repository"], "alice/notes")

    def test_discover_skips_invalid_candidate_and_keeps_searching(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        path = Path(root.name)
        market.write_json(path / "candidates.json", {"schema_version": 1, "candidates": []})
        result = type("Result", (), {"returncode": 0, "stdout": json.dumps({"items": [
            {"repository": {"full_name": "bad/notes"}},
            {"repository": {"full_name": "good/notes"}},
        ]})})()
        def validate(repository, branch=None):
            if repository == "bad/notes":
                raise market.IndexError_("invalid package")
            return {"schema_version": 1, "repository": repository, "branch": "main",
                    "commit": "a" * 40, "validated_at": market.now(), "packages": [entry()]}
        with patch.object(market.subprocess, "run", return_value=result), \
                patch.object(market, "validate_repository", side_effect=validate):
            count = market.discover(path, "filename:kemo-index.json", validate=True, limit=10)
        self.assertEqual(count, 1)
        self.assertEqual(market.read_json(path / "candidates.json")["candidates"][0]["repository"], "good/notes")

    def test_url_and_repository_rejection(self):
        self.assertEqual(market.repository_name("https://github.com/alice/notes.git"), "alice/notes")
        for value in ("../notes", "alice", "https://evil.example/alice/notes"):
            with self.assertRaises(market.IndexError_):
                market.repository_name(value)
        for value in ("http://example.test/a.zip", "https://u:p@example.test/a.zip", "https://example.test:8443/a.zip"):
            with self.assertRaises(market.IndexError_):
                market.absolute_package_url(value, "https://example.test/index.json")


class SearchRetryTests(unittest.TestCase):
    @staticmethod
    def response(status, headers=(), body=None, stderr=""):
        output = f"HTTP/2.0 {status} status\r\n"
        output += "".join(f"{name}: {value}\r\n" for name, value in headers)
        output += "\r\n" + json.dumps(body if body is not None else {"items": []})
        return market.subprocess.CompletedProcess([], int(status >= 400), output, stderr)

    def test_429_honors_retry_after_and_recovers(self):
        limited = self.response(429, [("Retry-After", "8")])
        good = self.response(200, body={"incomplete_results": False, "items": [{"x": 1}]})
        with patch.object(market.subprocess, "run", side_effect=[limited, good]) as run, \
                patch.object(market.time, "sleep") as sleep:
            self.assertEqual(market.search_candidates("query"), [{"x": 1}])
        sleep.assert_called_once_with(9)
        self.assertEqual(run.call_count, 2)
        self.assertIn("--include", run.call_args.args[0])

    def test_exhausted_bucket_respects_later_reset(self):
        with patch.object(market.time, "time", return_value=1000):
            self.assertEqual(market.delay_for_search(403, {
                "x-ratelimit-remaining": "0", "x-ratelimit-reset": "1040", "retry-after": "10",
            }, "", 0), 42)

    def test_secondary_403_without_headers_waits_one_minute(self):
        limited = self.response(403, body={"message": "You have exceeded a secondary rate limit"})
        with patch.object(market.subprocess, "run", side_effect=[limited, self.response(200)]), \
                patch.object(market.time, "sleep") as sleep:
            self.assertEqual(market.search_candidates("query"), [])
        sleep.assert_called_once_with(60)

    def test_permission_403_fails_without_retry_or_dumping_details(self):
        denied = self.response(403, body={"message": "Resource not accessible; DO_NOT_PRINT"})
        with patch.object(market.subprocess, "run", return_value=denied) as run, \
                patch.object(market.time, "sleep") as sleep:
            with self.assertRaises(market.IndexError_) as ctx:
                market.search_candidates("query")
        self.assertNotIsInstance(ctx.exception, market.DiscoveryDeferred)
        self.assertEqual(str(ctx.exception), "GitHub 代码搜索失败（HTTP 403）")
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()

    def test_retry_budget_defers_without_writing_and_reports_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            originals = {"registry.json": {"repositories": []}, "candidates.json": {
                "schema_version": 1, "candidates": [{"repository": "keep/notes"}],
            }, "kemo-index.json": {"packages": [{"id": "last-good"}]}}
            for name, value in originals.items():
                market.write_json(root / name, value)
            denied = self.response(429, [("Retry-After", "600")])
            stderr = io.StringIO()
            with patch.object(market.subprocess, "run", return_value=denied) as run, \
                    patch.object(market.time, "sleep") as sleep, \
                    patch.object(sys, "stderr", stderr):
                self.assertEqual(market.main(["--root", directory, "discover", "--defer-on-transient"]), 0)
            self.assertIn("KEMO_DISCOVERY_DEFERRED", stderr.getvalue())
            self.assertEqual(run.call_count, 1)
            sleep.assert_not_called()
            self.assertEqual({name: market.read_json(root / name) for name in originals}, originals)

    def test_incomplete_search_does_not_pass_partial_items_to_discovery(self):
        partial = self.response(200, body={"items": [{"repository": {"full_name": "partial/notes"}}],
                                           "incomplete_results": True})
        with patch.object(market.subprocess, "run", return_value=partial) as run, \
                patch.object(market.time, "sleep"):
            with self.assertRaises(market.DiscoveryDeferred):
                market.discover(Path("no-writes"), "query", validate=True, limit=10)
        self.assertEqual(run.call_count, 3)

    def test_status_can_be_on_stderr_and_empty_stdout(self):
        failed = market.subprocess.CompletedProcess([], 1, "", "gh: GitHub unavailable (HTTP 503)")
        with patch.object(market.subprocess, "run", side_effect=[failed, self.response(200)]), \
                patch.object(market.time, "sleep") as sleep:
            self.assertEqual(market.search_candidates("query"), [])
        sleep.assert_called_once_with(5)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": []})
        market.write_json(self.root / "candidates.json", {"schema_version": 1, "candidates": []})

    def tearDown(self):
        self.temporary.cleanup()

    def snapshot(self, repository="alice/notes", entries=None):
        return {"schema_version": 1, "repository": repository, "branch": "main", "commit": "a" * 40,
                "validated_at": market.now(), "stale": False,
                "packages": entries if entries is not None else [entry()]}

    def test_empty_build(self):
        report = market.build(self.root, refresh=False)
        self.assertEqual(report["packages"], 0)
        self.assertEqual(market.read_json(self.root / "kemo-index.json"), {"schema_version": 1, "packages": []})

    def test_candidate_does_not_enter_formal_index(self):
        market.write_json(self.root / "candidates.json", {"schema_version": 1, "candidates": [
            {"repository": "alice/notes", "status": "pending_review"}
        ]})
        self.assertEqual(market.build(self.root, refresh=False)["packages"], 0)

    def test_registered_snapshot_is_aggregated(self):
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [{"repository": "alice/notes"}]})
        market.save_snapshot(self.root, self.snapshot())
        self.assertEqual(market.build(self.root, refresh=False)["packages"], 1)

    def test_failed_refresh_keeps_last_snapshot(self):
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [{"repository": "alice/notes"}]})
        market.save_snapshot(self.root, self.snapshot())
        with patch.object(market, "validate_repository", side_effect=market.IndexError_("source offline")):
            report = market.build(self.root, refresh=True)
        self.assertEqual(report["packages"], 0)
        self.assertEqual(report["sources"][0]["status"], "stale")
        self.assertTrue(market.read_json(self.root / "sources/approved/alice/notes.json")["stale"])
        published = (self.root / "kemo-index.json").read_bytes()
        self.assertEqual(market.parse_index(published), [])
        data = market.parse_json(published, "result")
        self.assertTrue(data["incomplete"])
        self.assertEqual(data["unavailable_packages"][0]["id"], "alice-notes")
        self.assertNotIn("package_url", data["unavailable_packages"][0])
        self.assertNotIn("sha256", data["unavailable_packages"][0])
        self.assertEqual(market.build(self.root, refresh=False)["sources"][0]["status"], "stale")

    def test_refresh_success_clears_stale_marker(self):
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [{"repository": "alice/notes"}]})
        market.save_snapshot(self.root, self.snapshot(), stale=True)
        with patch.object(market, "validate_repository", return_value=self.snapshot()):
            market.build(self.root, refresh=True)
        self.assertFalse(market.read_json(self.root / "sources/approved/alice/notes.json")["stale"])

    def test_same_repository_candidate_cannot_replace_approved_branch_or_legacy_cache(self):
        repository = "alice/notes"
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [
            {"repository": repository, "branch": "main", "status": "approved"}]})
        approved = {**self.snapshot(), "requested_branch": "main"}
        candidate = {**self.snapshot(entries=[entry(id="unreviewed")]), "branch": "next"}
        market.save_snapshot(self.root, approved)
        market.write_json(self.root / "sources/alice-notes.json", candidate)
        with patch.object(market, "validate_repository", return_value=candidate):
            market.add_candidate(self.root, repository, discovered_by="issue", branch="next")
        with patch.object(market, "validate_repository", side_effect=market.IndexError_("source offline")):
            market.build(self.root, refresh=True)
        live = market.read_json(self.root / "kemo-index.json")
        self.assertEqual(live["packages"], [])
        self.assertEqual([row["id"] for row in live["unavailable_packages"]], ["alice-notes"])
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [
            {"repository": repository, "branch": "other", "status": "approved"}]})
        self.assertEqual(market.build(self.root, refresh=False)["sources"][0]["status"], "error")
        self.assertNotIn("unavailable_packages", market.read_json(self.root / "kemo-index.json"))

    def test_reuses_recent_verification_but_refresh_applies_deletions_despite_zip_failure(self):
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [
            {"repository": "alice/notes"}]})
        a, b = entry(), entry(id="removed", package_url="https://example.test/removed.zip")
        blobs = {}
        for item in (a, b):
            raw = package(item)
            item["sha256"] = hashlib.sha256(raw).hexdigest()
            blobs[item["package_url"]] = raw
        current = [a, b]
        fetched = []

        def fetch(url, *, limit):
            if url.endswith("kemo-index.json"):
                return json.dumps({"schema_version": 1, "packages": current}).encode(), url
            fetched.append(url)
            if url not in blobs:
                raise market.IndexError_("ZIP unavailable")
            return blobs[url], url

        with patch.object(market, "repository_info", return_value=("main", "a" * 40)), \
                patch.object(market, "fetch", side_effect=fetch):
            market.build(self.root, refresh=True)
            self.assertEqual(len(fetched), 2)
            fetched.clear()
            market.build(self.root, refresh=True)
            self.assertEqual(fetched, [])

            snapshot = market.source_file(self.root, "sources", "alice/notes")
            old = market.read_json(snapshot)
            expired = (datetime.now(timezone.utc) - market.PACKAGE_RECHECK - timedelta(seconds=1)).isoformat()
            old["verified_at"]["alice-notes:1.0.0"] = expired
            market.write_json(snapshot, old)
            current[:] = [a]
            raw = blobs.pop(a["package_url"])
            report = market.build(self.root, refresh=True)
            self.assertEqual(fetched, [a["package_url"]])
            self.assertEqual(report["sources"][0]["status"], "partial")
            live = market.read_json(self.root / "kemo-index.json")
            self.assertEqual(live["packages"], [])
            self.assertFalse(live.get("incomplete", False))
            self.assertEqual([item["id"] for item in live["unavailable_packages"]], [a["id"]])

            blobs[a["package_url"]] = raw
            market.build(self.root, refresh=True)
            fetched.clear()
            market.build(self.root, refresh=True, revalidate_all=True)
            self.assertEqual(fetched, [a["package_url"]])

    def test_duplicate_id_version_fails_build(self):
        market.write_json(self.root / "registry.json", {"schema_version": 1, "repositories": [
            {"repository": "alice/notes"}, {"repository": "bob/notes"}
        ]})
        market.save_snapshot(self.root, self.snapshot())
        market.save_snapshot(self.root, self.snapshot("bob/notes"))
        with self.assertRaisesRegex(market.IndexError_, "能力版本冲突"):
            market.build(self.root, refresh=False)


if __name__ == "__main__":
    unittest.main()
