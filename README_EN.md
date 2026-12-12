<div align="center">

<img src="assets/kemo-index-market.jpg" alt="Kemo Index Market" width="120">

# Kemo Index Market

**Community capability index for Kemo Agent**

[![License: MIT](https://img.shields.io/badge/License-MIT-2563eb.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/kesepain-KE/kemo-index-market?style=flat)](https://github.com/kesepain-KE/kemo-index-market/stargazers)
[![CI](https://github.com/kesepain-KE/kemo-index-market/actions/workflows/ci.yml/badge.svg)](https://github.com/kesepain-KE/kemo-index-market/actions/workflows/ci.yml)

[简体中文](README.md) · [Author guide](docs/author-guide.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

<link rel="icon" href="assets/kemo-index-market.ico">

</div>

---

A public, auditable index of community capabilities for [Kemo Agent](https://github.com/kesepain-KE/kemo-agent). Authors keep their packages in their own repositories; this repository validates source metadata and publishes one aggregate index.

> This is an independent community project. A successful automated check is not a security certification.

## Use the index

In Kemo, open **Capability Market → Advanced → Index sources** and add:

```text
https://raw.githubusercontent.com/kesepain-KE/kemo-index-market/HEAD/kemo-index.json
```

The index is currently empty while the first reviewed capabilities are being collected. Installation still uses Kemo's normal confirmation, questionnaire, queue, and rollback flow.

## How it works

```text
Author repository / GitHub search
          ↓
Validate index schema, ZIP SHA-256, and package manifest
          ↓
Candidate pool + review PR (not published automatically)
          ↓
Maintainer review and registry.json merge
          ↓
Refresh every six hours → kemo-index.json
```

- **Automated validation** checks format, hashes, and manifest consistency.
- **Community listing** means maintainers accepted the source into the catalog.
- **Security review** is a separate human judgment.

Approved sources and pending candidates use separate snapshots. When an author source cannot be refreshed, its last valid entries move from `packages` to `unavailable_packages`: they remain visible for reference but are not installable, and `incomplete: true` marks that missing entries cannot be treated as removals. A failed package check affects only that version; versions successfully deleted from an author's index stay deleted. One broken source does not block the rest of the catalog. The community repository does not cache or distribute ZIP files.

An unchanged package entry reuses its successful ZIP validation for up to 24 hours. Maintainers can run `python scripts/kemo_index.py build --revalidate-all`, or select full revalidation when starting the Refresh index workflow, to bypass this cache.

## Submit a capability

1. Add `kemo-index.json` and a stable HTTPS package URL to your public repository.
2. Follow the [author guide](docs/author-guide.md) and [minimal example](examples/).
3. Open a [capability submission](https://github.com/kesepain-KE/kemo-index-market/issues/new?template=plugin-add.yml).
4. Review the automated result and candidate pull request.

Supported types:

```text
knowledge · agent · tool · skill · sense · expand · message_route · super_workflow
```

The full package contract lives in the [Kemo capability market documentation](https://github.com/kesepain-KE/kemo-agent/blob/main/knowledge/global/web/capability-market.md).

## Repository layout

| Path | Purpose |
|---|---|
| `registry.json` | Approved sources; only these enter the public index |
| `candidates.json` | Discovered or submitted sources awaiting review |
| `kemo-index.json` | Generated aggregate index |
| `sources/approved/`, `sources/candidate/` | Separate last-valid snapshots for approved sources and pending candidates |
| `reports/` | Latest validation or staleness report |
| `scripts/kemo_index.py` | Validation, discovery, candidate, and build commands |
| `tests/` | Standard-library Python tests |
| `docs/` | Author and maintainer documentation |
| `assets/kemo-index-market.jpg` | README banner image on a white background |
| `assets/kemo-index-market.ico` | Multi-size favicon (16–256 px) |

## Local development

Python 3.10+; no third-party dependencies:

```bash
python -m unittest discover -s tests -v
python scripts/kemo_index.py build
python scripts/kemo_index.py build --refresh
python scripts/kemo_index.py build --revalidate-all
python scripts/kemo_index.py validate --repository OWNER/REPO
```

Discovery additionally requires an authenticated `gh` CLI with code-search access:

```bash
python scripts/kemo_index.py discover --validate --limit 25
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow.

## Trust boundaries

- The validator downloads and reads data; it never imports or executes package code.
- It does not run package installation scripts or author-provided Actions.
- Only public HTTPS sources on the default port are accepted.
- Credentials, loopback, private-network, and embedded-auth URLs are rejected.
- Validation tokens are never included in snapshots or given to author repositories.

Report vulnerabilities privately using the [security policy](SECURITY.md).

## Roadmap

- [x] Public aggregate index and candidate workflow
- [x] Hash, manifest, duplicate-version, and path validation
- [x] Six-hour refresh and stale snapshot retention
- [x] Author, maintainer, and security documentation
- [ ] First reviewed community capabilities
- [ ] Automated removal synchronization
- [ ] Evaluate index sharding only when actual scale requires it

## Related

- [Kemo Agent](https://github.com/kesepain-KE/kemo-agent)
- [Kemo capability market contract](https://github.com/kesepain-KE/kemo-agent/blob/main/knowledge/global/web/capability-market.md)
- [Kemo Plugin Market](https://github.com/kesepain-KE/kemo-plugin-market)

## License

[MIT](LICENSE) for this repository's code. Third-party capabilities retain their own licenses and copyright.
