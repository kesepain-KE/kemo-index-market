#!/usr/bin/env python3
"""Validate third-party Kemo indexes and build the community aggregate.

This tool only downloads and reads data. It never imports or executes package
code, extracts ZIP files, runs author scripts, or modifies remote repositories.
Python standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
INDEX_MAX = 2 * 1024 * 1024
PACKAGE_MAX = 16 * 1024 * 1024
ZIP_MAX = 64 * 1024 * 1024
ZIP_FILES_MAX = 4096
REPOSITORY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}$")
PACKAGE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
VERSION = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
SHA = re.compile(r"^[0-9a-f]{64}$")
KINDS = {"knowledge", "agent", "tool", "skill", "sense", "expand", "message_route", "super_workflow"}
SCOPES = {"user", "shared", "global"}
SECRET = re.compile(r"(?:api[_-]?key|token|password|secret|private[_-]?key)\s*[:=]\s*\S{8,}", re.I)
MATCH_KEYS = ("id", "name", "version", "primary_kind", "compatibility")
MATCH_SETS = ("kinds", "supported_scopes", "permissions")
PACKAGE_RECHECK = timedelta(hours=24)


class IndexError_(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise IndexError_(f"无法读取 JSON：{path}: {exc}") from exc


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result: dict = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复键：{key}")
        result[key] = value
    return result


def parse_json(data: bytes, label: str) -> Any:
    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_object,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (UnicodeError, ValueError) as exc:
        raise IndexError_(f"{label} 不是有效 JSON：{exc}") from exc


def repository_name(value: str) -> str:
    value = value.strip().removeprefix("https://github.com/").removeprefix("http://github.com/").rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    if not REPOSITORY.fullmatch(value) or ".." in value:
        raise IndexError_("仓库地址须为公开的 GitHub OWNER/REPO")
    return value


def public_host(host: str) -> None:
    if not host or host == "localhost" or host.endswith(".localhost"):
        raise IndexError_("索引和包地址不能指向本机")
    try:
        addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise IndexError_(f"无法解析主机：{host}") from exc
    if not addresses:
        raise IndexError_(f"无法解析主机：{host}")
    for item in addresses:
        address = ipaddress.ip_address(item[4][0])
        if not address.is_global:
            raise IndexError_(f"索引和包地址必须使用公网地址：{host}")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def request_bytes(url: str, *, limit: int, headers: dict[str, str] | None = None) -> tuple[bytes, str]:
    """Fetch public HTTPS data, checking every redirect and DNS result."""
    request_headers = {"User-Agent": "kemo-index-market/1", "Accept": "*/*"}
    request_headers.update(headers or {})
    current = url
    opener = urllib.request.build_opener(NoRedirect())
    for _ in range(6):
        parsed = urllib.parse.urlsplit(current)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise IndexError_("只允许不含凭据的 HTTPS 地址")
        if parsed.port not in (None, 443):
            raise IndexError_("公网来源只允许默认 HTTPS 端口")
        public_host(parsed.hostname)
        request = urllib.request.Request(current, headers=request_headers)
        try:
            with opener.open(request, timeout=30) as response:
                final = response.geturl()
                final_parts = urllib.parse.urlsplit(final)
                if final_parts.scheme != "https" or final_parts.port not in (None, 443):
                    raise IndexError_("重定向目标不是默认端口 HTTPS")
                if final_parts.username or final_parts.password:
                    raise IndexError_("重定向目标不能包含凭据")
                if urllib.parse.urlsplit(current).hostname != final_parts.hostname:
                    public_host(final_parts.hostname or "")
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise IndexError_(f"下载内容超过 {limit} 字节限制")
                return data, final
        except urllib.error.HTTPError as exc:
            if exc.code in {301, 302, 303, 307, 308}:
                location = exc.headers.get("Location", "")
                target = urllib.parse.urlsplit(urllib.parse.urljoin(current, location))
                source = urllib.parse.urlsplit(current)
                if target.hostname != source.hostname:
                    # Never forward an API token to another host.
                    request_headers.pop("Authorization", None)
                current = urllib.parse.urljoin(current, location)
                continue
            raise IndexError_(f"下载失败：HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise IndexError_(f"下载失败：{exc}") from exc
    raise IndexError_("重定向次数过多")


def fetch(url: str, *, limit: int, accept: str = "*/*") -> tuple[bytes, str]:
    return request_bytes(url, limit=limit, headers={"Accept": accept})


def github_json(path: str) -> Any:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "kemo-index-market/1"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data, _ = request_bytes(API + path, limit=INDEX_MAX, headers=headers)
    return parse_json(data, path)


def repository_info(repository: str, branch: str | None = None) -> tuple[str, str]:
    info = github_json(f"/repos/{repository}")
    if info.get("private") or info.get("disabled") or info.get("archived"):
        raise IndexError_("只收录公开、未归档且未禁用的仓库")
    default_branch = str(info.get("default_branch") or "")
    if not default_branch:
        raise IndexError_("仓库没有默认分支")
    selected = branch or default_branch
    if not re.fullmatch(r"[A-Za-z0-9_.\-/]{1,100}", selected) or ".." in selected:
        raise IndexError_("分支名称不合法")
    commit_info = github_json(f"/repos/{repository}/commits/{urllib.parse.quote(selected, safe='')}")
    commit = (commit_info.get("sha") or "").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise IndexError_("无法固定来源提交号")
    return selected, commit


def validate_entry(entry: Any) -> dict:
    if not isinstance(entry, dict):
        raise IndexError_("能力条目必须是对象")
    required = {"id", "name", "summary", "primary_kind", "version", "compatibility",
                "supported_scopes", "package_url", "sha256"}
    missing = sorted(required - entry.keys())
    if missing:
        raise IndexError_(f"能力条目缺少字段：{', '.join(missing)}")
    if not isinstance(entry["id"], str) or not PACKAGE_ID.fullmatch(entry["id"]):
        raise IndexError_("能力 ID 不合法")
    for key in ("name", "summary", "version", "compatibility", "package_url", "sha256"):
        if not isinstance(entry[key], str) or not entry[key].strip():
            raise IndexError_(f"{key} 必须是非空字符串")
    if not VERSION.fullmatch(entry["version"]) or not SHA.fullmatch(entry["sha256"]):
        raise IndexError_("version 或 sha256 格式不正确")
    validate_setup(entry)
    if entry["primary_kind"] not in KINDS:
        raise IndexError_("primary_kind 不是支持的能力类型")
    scopes = entry["supported_scopes"]
    if not isinstance(scopes, list) or not scopes or not set(scopes) <= SCOPES:
        raise IndexError_("supported_scopes 不合法")
    for key in ("kinds", "permissions", "tags"):
        values = entry.get(key, [])
        if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
            raise IndexError_(f"{key} 必须是字符串数组")
    if "kinds" in entry and entry["primary_kind"] not in entry["kinds"]:
        raise IndexError_("kinds 必须包含 primary_kind")
    if SECRET.search(json.dumps(entry, ensure_ascii=False)):
        raise IndexError_("索引条目疑似包含凭据")
    return entry


def parse_index(data: bytes) -> list[dict]:
    document = parse_json(data, "kemo-index.json")
    if not isinstance(document, dict) or type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        raise IndexError_("索引必须使用 schema_version=1")
    packages = document.get("packages")
    if not isinstance(packages, list) or len(packages) > 500:
        raise IndexError_("packages 必须是最多 500 项的数组")
    seen: set[tuple[str, str]] = set()
    result = []
    for raw in packages:
        entry = validate_entry(raw)
        key = (entry["id"], entry["version"])
        if key in seen:
            raise IndexError_(f"索引包含重复版本：{key[0]} {key[1]}")
        seen.add(key)
        result.append(entry)
    return result


def absolute_package_url(value: str, base: str) -> str:
    url = urllib.parse.urljoin(base, value)
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.port not in (None, 443):
        raise IndexError_("package_url 必须是不含凭据的默认端口 HTTPS 地址")
    return url


def validate_setup(entry: dict) -> None:
    if "setup" not in entry:
        return
    spec = entry["setup"]
    flags = {"external_network", "executes_build", "starts_service"}
    if (not isinstance(spec, dict) or set(spec) != flags | {
            "kind", "component", "guide", "guide_sha256", "summary", "runtime_data_policy"}
            or any(type(spec[k]) is not bool for k in flags)
            or any(not isinstance(spec[k], str) for k in set(spec) - flags)
            or spec["kind"] != "external_deployment" or spec["runtime_data_policy"] != "preserve"
            or not PACKAGE_ID.fullmatch(spec["component"]) or not SHA.fullmatch(spec["guide_sha256"])
            or not 1 <= len(spec["summary"]) <= 500 or len(spec["guide"]) > 240
            or PurePosixPath(spec["guide"]).suffix.lower() not in {".md", ".txt"}
            or any(not p or p.startswith(".") or not p.isprintable() or "\\" in p or ":" in p
                   for p in spec["guide"].split("/"))
            or entry.get("method") or entry.get("risk") != "high" or entry.get("supported_scopes") != ["user"]
            or (spec["external_network"] and not entry.get("network_domains"))):
        raise IndexError_("外部部署声明无效")


def verify_guide(data, manifest_name, manifest, entry):
    validate_setup(entry)
    if entry.get("setup") and (manifest.get("risk") != "high" or manifest.get("method")
                                or manifest.get("network_domains", []) != entry.get("network_domains", [])):
        raise IndexError_("部署包的风险或网络范围不匹配")
    if manifest.get("setup") != entry.get("setup"):
        raise IndexError_("部署声明与索引不符")
    if not (spec := entry.get("setup")):
        return
    try:
        components = manifest["components"]
        [component] = [c for c in components if c["name"] == spec["component"]]
        if any(c["scope"] != "user" for c in components):
            raise IndexError_("部署组件须为用户作用域")
        with zipfile.ZipFile(io.BytesIO(data)) as outer:
            blob = outer.read(str(PurePosixPath(manifest_name).parent / component["source"]))
        with zipfile.ZipFile(io.BytesIO(blob)) as inner:
            names = [n for n in inner.namelist() if not n.endswith("/")]
            if len(names) > ZIP_FILES_MAX or len(names) != len(set(names)):
                raise IndexError_("组件文件数量超限或路径重复")
            guide = spec["guide"]
            if guide not in names and len({n.split("/")[0] for n in names}) == 1:
                guide = names[0].split("/")[0] + "/" + guide
            checker = guide[:-len(spec["guide"])] + "scripts/healthcheck.py"
            if not inner.getinfo(checker).file_size:
                raise IndexError_("缺少部署健康检查")
            if inner.getinfo(guide).file_size > 65536:
                raise IndexError_("部署指南超过 64 KiB")
            raw = inner.read(guide)
            if not raw.decode("utf-8-sig").strip() or hashlib.sha256(raw).hexdigest() != spec["guide_sha256"]:
                raise IndexError_("部署指南为空或摘要不符")
    except (KeyError, TypeError, ValueError, UnicodeError, zipfile.BadZipFile, RuntimeError) as exc:
        raise IndexError_("部署组件或指南无效") from exc


def inspect_package(data: bytes, entry: dict) -> None:
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise IndexError_(f"能力包 SHA-256 不匹配：{entry['id']} {entry['version']}")
    if len(data) > PACKAGE_MAX:
        raise IndexError_("能力包超过 16 MiB")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = archive.infolist()
            if len(files) > ZIP_FILES_MAX or sum(item.file_size for item in files) > ZIP_MAX:
                raise IndexError_("能力包解压后超过大小或文件数限制")
            names = [item.filename for item in files]
            if any(name.startswith("/") or ".." in PurePosixPath(name).parts for name in names):
                raise IndexError_("能力包包含越界路径")
            candidates = [name for name in names if PurePosixPath(name).name == "kemo-package.json"]
            if "kemo-package.json" in names:
                manifest_name = "kemo-package.json"
            elif len(candidates) == 1 and len(PurePosixPath(candidates[0]).parts) == 2:
                manifest_name = candidates[0]
            else:
                raise IndexError_("能力包缺少唯一 kemo-package.json")
            if archive.getinfo(manifest_name).file_size > INDEX_MAX:
                raise IndexError_("包内清单超过大小限制")
            raw = archive.read(manifest_name)
    except (zipfile.BadZipFile, RuntimeError, KeyError) as exc:
        raise IndexError_(f"能力包 ZIP 无效：{exc}") from exc
    manifest = parse_json(raw, "kemo-package.json")
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise IndexError_("包内清单必须使用 schema_version=1")
    verify_guide(data, manifest_name, manifest, entry)
    for key in MATCH_KEYS:
        if manifest.get(key) != entry[key]:
            raise IndexError_(f"包内清单与索引不一致：{key}")
    for key in MATCH_SETS:
        if set(manifest.get(key, [])) != set(entry.get(key, [])):
            raise IndexError_(f"包内清单与索引不一致：{key}")
    if not isinstance(manifest.get("components"), list) or not manifest["components"]:
        raise IndexError_("包内清单必须包含 components")
    if manifest.get("install_hooks") or manifest.get("uninstall_hooks"):
        raise IndexError_("社区索引暂不收录带安装或卸载钩子的能力包")
    if SECRET.search(raw.decode("utf-8", errors="replace")):
        raise IndexError_("包内清单疑似包含凭据")


def source_file(root: Path, directory: str, repository: str, *, candidate: bool = False) -> Path:
    owner, name = repository.casefold().split("/")
    return root / directory / ("candidate" if candidate else "approved") / owner / f"{name}.json"


def validate_repository(repository: str, branch: str | None = None, *,
                        previous: dict | None = None, partial: bool = False) -> dict:
    repository = repository_name(repository)
    selected_branch, commit = repository_info(repository, branch)
    if previous is not None and previous["branch"] != selected_branch:
        previous = None
    index_url = f"{RAW}/{repository}/{commit}/kemo-index.json"
    raw_index, _ = fetch(index_url, limit=INDEX_MAX)
    entries = parse_index(raw_index)
    cached = {(item["id"], item["version"]): item for item in previous["packages"]} if previous else {}
    verified = previous.get("verified_at", {}) if previous else {}
    packages, unavailable, errors = [], [], []
    verified_at = {}
    checked = datetime.now(timezone.utc)
    for original in entries:
        entry = dict(original)
        identity = entry["id"], entry["version"]
        key = ":".join(identity)
        try:
            entry["package_url"] = absolute_package_url(entry["package_url"], index_url)
        except (IndexError_, ValueError) as exc:
            if not partial:
                raise
            unavailable.append(entry)
            errors.append({"id": entry["id"], "version": entry["version"], "error": str(exc)})
            continue
        try:
            last = verified.get(key)
            if cached.get(identity) == entry and recent_verification(last, checked):
                verified_at[key] = last
            else:
                package, _final_url = fetch(entry["package_url"], limit=PACKAGE_MAX)
                inspect_package(package, entry)
                verified_at[key] = now()
        except (IndexError_, OSError, ValueError, TypeError) as exc:
            if not partial:
                raise
            unavailable.append(entry)
            errors.append({"id": entry["id"], "version": entry["version"], "error": str(exc)})
            continue
        # Release downloads redirect to signed, expiring URLs. Keep the stable
        # author-provided URL in the published index, not that temporary URL.
        packages.append(entry)
    return {
        "schema_version": 1,
        "repository": repository,
        "branch": selected_branch,
        "commit": commit,
        "validated_at": now(),
        "packages": packages,
        "unavailable_packages": unavailable,
        "verified_at": verified_at,
        "package_errors": errors,
    }


def recent_verification(value: Any, checked: datetime) -> bool:
    try:
        elapsed = checked - datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return False
    return timedelta(0) <= elapsed < PACKAGE_RECHECK


def load_registry(root: Path) -> list[dict]:
    document = read_json(root / "registry.json")
    if not isinstance(document, dict) or document.get("schema_version") != 1 or not isinstance(document.get("repositories"), list):
        raise IndexError_("registry.json 格式不正确")
    seen = set()
    for item in document["repositories"]:
        if (not isinstance(item, dict) or not isinstance(item.get("repository"), str)
                or item.get("status", "approved") != "approved"
                or (item.get("branch") is not None and not isinstance(item["branch"], str))):
            raise IndexError_("registry.json 来源格式不正确")
        name = repository_name(item["repository"])
        if name.casefold() in seen:
            raise IndexError_(f"registry.json 来源重复：{name}")
        seen.add(name.casefold())
    return document["repositories"]


def save_snapshot(root: Path, snapshot: dict, *, stale: bool | None = None, candidate: bool = False) -> None:
    snapshot = dict(snapshot)
    snapshot["stale"] = bool(snapshot.get("stale")) if stale is None else stale
    write_json(source_file(root, "sources", snapshot["repository"], candidate=candidate), snapshot)


def snapshot_entries(snapshot: dict) -> list[dict]:
    entries = [*snapshot["packages"], *snapshot.get("unavailable_packages", [])]
    return parse_index(json.dumps({"schema_version": 1, "packages": entries}).encode())


def approved_snapshot(root: Path, repository: str, branch: str | None) -> dict | None:
    path = source_file(root, "sources", repository)
    if not path.is_file():
        return None
    value = read_json(path)
    if (not isinstance(value, dict) or value.get("schema_version") != 1
            or str(value.get("repository", "")).casefold() != repository.casefold()
            or not isinstance(value.get("branch"), str)
            or not isinstance(value.get("verified_at", {}), dict)
            or value.get("requested_branch") != branch or (branch and value.get("branch") != branch)):
        raise IndexError_("正式来源快照与登记的仓库或分支不一致")
    snapshot_entries(value)
    return value


def build(root: Path, *, refresh: bool, revalidate_all: bool = False) -> dict:
    packages: list[dict] = []
    unavailable: list[dict] = []
    reports = []
    owners: dict[tuple[str, str], str] = {}
    for item in load_registry(root):
        repository = repository_name(item["repository"])
        branch = item.get("branch")
        previous = None
        error = None
        try:
            previous = approved_snapshot(root, repository, branch)
        except (IndexError_, OSError, ValueError, KeyError, TypeError) as exc:
            error = str(exc)
        snapshot = previous
        if refresh:
            try:
                reusable = previous if previous and not (revalidate_all or previous.get("stale")) else None
                snapshot = validate_repository(repository, branch, previous=reusable, partial=True)
                snapshot.update(requested_branch=branch, stale=False)
                snapshot_entries(snapshot)
                save_snapshot(root, snapshot)
                error = None
            except (IndexError_, OSError, ValueError, KeyError, TypeError) as exc:
                error = str(exc)
                snapshot = previous
                if snapshot is not None:
                    snapshot = {**snapshot, "stale": True, "source_error": error}
                    save_snapshot(root, snapshot)
        status = "error"
        entries, blocked = [], []
        if snapshot is not None:
            if snapshot.get("stale"):
                blocked = snapshot_entries(snapshot)
                status = "stale"
                error = error or snapshot.get("source_error")
            else:
                entries = snapshot["packages"]
                blocked = snapshot.get("unavailable_packages", [])
                status = "partial" if snapshot.get("package_errors") else "ready"
        elif not error:
            error = "没有与登记匹配的正式快照，请先刷新"
        for entry in (*entries, *blocked):
            key = (entry["id"], entry["version"])
            if key in owners:
                raise IndexError_(f"能力版本冲突：{key[0]} {key[1]}（{owners[key]} 与 {repository}）")
            owners[key] = repository
        packages.extend(entries)
        unavailable.extend(blocked)
        report = {"repository": repository, "status": status, "checked_at": now(), "error": error}
        if snapshot and snapshot.get("package_errors"):
            report["package_errors"] = snapshot["package_errors"]
        reports.append(report)
        write_json(source_file(root, "reports", repository), report)
    packages.sort(key=lambda item: (item["id"], item["version"]))
    unavailable.sort(key=lambda item: (item["id"], item["version"]))
    if len(packages) + len(unavailable) > 500:
        raise IndexError_("汇总索引超过每源 500 项限制，请先拆分索引")
    document = {"schema_version": 1, "packages": packages}
    if unavailable:
        document["unavailable_packages"] = [
            {key: value for key, value in entry.items() if key not in {"sha256", "package_url"}}
            for entry in unavailable
        ]
    if any(report["status"] in {"error", "stale"} for report in reports):
        document["incomplete"] = True
    encoded = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode()
    if len(encoded) > INDEX_MAX:
        raise IndexError_("汇总索引超过 2 MiB")
    fd, name = tempfile.mkstemp(dir=root, prefix=".kemo-index-")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
        temporary.replace(root / "kemo-index.json")
    finally:
        temporary.unlink(missing_ok=True)
    return {"packages": len(packages), "sources": reports}


def add_candidate(root: Path, repository: str, *, discovered_by: str, branch: str | None = None) -> dict:
    repository = repository_name(repository)
    snapshot = validate_repository(repository, branch)
    save_snapshot(root, snapshot, candidate=True)
    path = root / "candidates.json"
    document = read_json(path)
    if document.get("schema_version") != 1 or not isinstance(document.get("candidates"), list):
        raise IndexError_("candidates.json 格式不正确")
    candidates = [item for item in document["candidates"] if item.get("repository", "").casefold() != repository.casefold()]
    candidate = {"repository": repository, "discovered_by": discovered_by,
                 "status": "pending_review", "validated_at": snapshot["validated_at"]}
    candidates.append(candidate)
    candidates.sort(key=lambda item: item["repository"].casefold())
    write_json(path, {"schema_version": 1, "candidates": candidates})
    write_json(source_file(root, "reports", repository, candidate=True), {
        "repository": repository, "status": "validated", "checked_at": now(), "error": None,
    })
    return candidate


class DiscoveryDeferred(IndexError_):
    """A transient search condition; nothing has been written."""


def search_response(output: str) -> tuple[int | None, dict[str, str], str]:
    # gh api --include emits a status line, headers, a blank line, then the body.
    head, sep, body = output.replace("\r\n", "\n").partition("\n\n")
    first, _, raw_headers = head.partition("\n")
    match = re.match(r"HTTP/\S+\s+([1-5][0-9]{2})(?:\s|$)", first)
    if not sep or not match:
        return None, {}, output
    allowed = {"retry-after", "x-ratelimit-remaining", "x-ratelimit-reset"}
    values = {}
    for line in raw_headers.splitlines():
        name, _, value = line.partition(":")
        if name.lower() in allowed:
            values[name.lower()] = value.strip()
    return int(match.group(1)), values, body


def delay_for_search(status: int | None, headers: dict[str, str], evidence: str,
                     attempt: int) -> int | None:
    exhausted = headers.get("x-ratelimit-remaining") == "0"
    retry_after = headers.get("retry-after", "")
    reset = headers.get("x-ratelimit-reset", "")
    throttled = status == 429 or (status == 403 and (
        exhausted or re.fullmatch(r"[0-9]{1,12}", retry_after) is not None
        or any(phrase in evidence.lower() for phrase in
               ("secondary rate limit", "api rate limit exceeded", "rate limit exceeded"))
    ))
    if throttled:
        waits = []
        if re.fullmatch(r"[0-9]{1,12}", retry_after):
            waits.append(int(retry_after) + 1)
        if exhausted and re.fullmatch(r"[0-9]{1,12}", reset):
            waits.append(max(1, int(reset) - int(time.time()) + 2))
        if exhausted and not re.fullmatch(r"[0-9]{1,12}", reset):
            waits.append(60 * (2 ** attempt))
        return max(waits) if waits else 60 * (2 ** attempt)
    if status in (500, 502, 503, 504):
        if re.fullmatch(r"[0-9]{1,12}", retry_after):
            return max(5 * (2 ** attempt), int(retry_after) + 1)
        return 5 * (2 ** attempt)
    return None


def search_candidates(query: str) -> list:
    deadline = time.monotonic() + 150
    for attempt in range(3):
        request_budget = max(1, min(25, deadline - time.monotonic()))
        try:
            result = subprocess.run(
                ["gh", "api", "--include", "-X", "GET", "search/code", "-f", f"q={query}",
                 "-f", "per_page=50"],
                capture_output=True, encoding="utf-8", errors="replace", timeout=request_budget,
            )
        except subprocess.TimeoutExpired:
            reason, delay = "请求超时", 5 * (2 ** attempt)
        else:
            status, headers, body = search_response(result.stdout)
            if result.returncode:
                err = getattr(result, "stderr", "") or ""
                match = re.search(r"\bHTTP\s+([1-5][0-9]{2})\b", err)
                status = status if status is not None else (int(match.group(1)) if match else None)
                reason = f"HTTP {status}" if status else f"gh 退出码 {result.returncode}"
                delay = delay_for_search(status, headers, body[:4096] + err[:4096], attempt)
                if delay is None:
                    raise IndexError_(f"GitHub 代码搜索失败（{reason}）")
            else:
                document = parse_json(body.encode("utf-8"), "GitHub Search")
                if not isinstance(document, dict) or not isinstance(document.get("items"), list):
                    raise IndexError_("GitHub 搜索结果缺少有效的 items")
                if document.get("incomplete_results") is not True:
                    return document["items"]
                reason, delay = "GitHub 返回不完整的搜索结果", 5 * (2 ** attempt)
        if attempt == 2 or time.monotonic() + delay + 1 >= deadline:
            raise DiscoveryDeferred(f"{reason}；重试次数或等待预算已用尽")
        print(f"GitHub 候选搜索暂缓（{reason}），{delay} 秒后重试", file=sys.stderr)
        time.sleep(delay)
    raise AssertionError("unreachable")


def discover(root: Path, query: str, *, validate: bool, limit: int) -> int:
    items = search_candidates(query)
    path = root / "candidates.json"
    candidates = read_json(path)
    if candidates.get("schema_version") != 1 or not isinstance(candidates.get("candidates"), list):
        raise IndexError_("candidates.json 格式不正确")
    existing = {item["repository"].casefold() for item in candidates["candidates"]}
    added = 0
    for item in items[:limit]:
        repository = item.get("repository", {}).get("full_name")
        if not isinstance(repository, str) or repository.casefold() in existing:
            continue
        if validate:
            try:
                add_candidate(root, repository, discovered_by=f"github-search:{query}")
            except (IndexError_, OSError, ValueError) as exc:
                print(f"跳过无效候选 {repository}：{exc}", file=sys.stderr)
                continue
        else:
            candidates["candidates"].append({"repository": repository_name(repository),
                                             "discovered_by": f"github-search:{query}",
                                             "status": "pending_validation", "validated_at": None})
            write_json(path, candidates)
        existing.add(repository.casefold())
        added += 1
    return added


def configure_output() -> None:
    """Keep CLI messages readable on Windows consoles with legacy code pages."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            # Redirected or already-detached streams may not support this.
            continue


def main(argv: list[str] | None = None) -> int:
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate", help="校验一个 GitHub 仓库并写入候选池")
    validate.add_argument("--repository", required=True)
    validate.add_argument("--branch")
    build_parser = sub.add_parser("build", help="由正式登记表生成汇总索引")
    build_parser.add_argument("--refresh", action="store_true", help="重新请求并校验所有正式来源")
    build_parser.add_argument("--revalidate-all", action="store_true", help="刷新正式来源并重新下载校验全部 ZIP")
    search = sub.add_parser("discover", help="通过 gh CLI 搜索候选仓库")
    search.add_argument("--query", default="filename:kemo-index.json kemo-agent")
    search.add_argument("--validate", action="store_true", help="下载并校验候选，而不是仅登记")
    search.add_argument("--limit", type=int, default=25)
    search.add_argument("--defer-on-transient", action="store_true", help="临时失败时保留状态，等下次定时运行")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            candidate = add_candidate(args.root, args.repository, discovered_by="manual", branch=args.branch)
            print(f"校验通过，已加入候选池：{candidate['repository']}")
        elif args.command == "discover":
            count = discover(args.root, args.query, validate=args.validate, limit=args.limit)
            print(f"新增候选仓库：{count}")
            print("KEMO_DISCOVERY_OK")
        else:
            report = build(args.root, refresh=args.refresh or args.revalidate_all, revalidate_all=args.revalidate_all)
            print(f"汇总索引生成完成：{report['packages']} 个版本，{len(report['sources'])} 个来源")
        return 0
    except DiscoveryDeferred as exc:
        if args.defer_on_transient:
            print(f"KEMO_DISCOVERY_DEFERRED: {exc}", file=sys.stderr)
            if os.environ.get("GITHUB_ACTIONS") == "true":
                print(f"::warning title=Candidate discovery deferred::{exc}")
            return 0
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except (IndexError_, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
