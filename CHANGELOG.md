# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-09

### Added
- `src/geoai/` package layout with PEP 621 `pyproject.toml`.
- `geoai audit <url|file|->` with `--query` and `--json`.
- `geoai generate-prompt` for ready-to-use optimization prompts.
- Offline pytest suite (metrics, auditor, CLI with mocked HTTP) and GitHub Actions CI (Python 3.10-3.12, build + `twine check`).

### Notes
- Deterministic metrics (PAWC, extractability, claims density, 60-word RAG block, composite GEO score) are unchanged from the original engine.
