"""Command-line interface for the GEO Audit & Prompt Engine."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Sequence

from geoai import __version__
from geoai.auditor import analisar_texto


class _HTMLTextExtractor(HTMLParser):
    """Lightweight stdlib HTML parser extracting title, meta description, and visible text."""

    _SKIP_TAGS = {"script", "style", "noscript", "svg", "template"}

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: list[str] = []
        self.meta_description: str = ""
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if tag_lower == "title":
            self._in_title = True
        elif tag_lower == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("name", "").lower() == "description":
                self.meta_description = attr_map.get("content", "").strip()

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if tag_lower == "title":
            self._in_title = False
        if tag_lower in {"p", "h1", "h2", "h3", "h4", "li", "div", "section", "article", "br"}:
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.text_parts.append(data)

    def get_extracted(self) -> tuple[str, dict[str, Any]]:
        title = " ".join("".join(self.title_parts).split())
        raw_text = "".join(self.text_parts)
        cleaned = re.sub(r"[ \t]+", " ", raw_text)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        metadata = {
            "title": title,
            "meta_description": self.meta_description,
            "has_title": bool(title),
            "has_meta_description": bool(self.meta_description),
        }
        return cleaned, metadata


def _fetch_url_text(url: str, timeout: int = 15) -> tuple[str, dict[str, Any]]:
    """Fetch a web page and extract readable text and HTML metadata."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": f"geoai-cli/{__version__} (+https://github.com/srdanielalmeida/geoai)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        raw_html = resp.read().decode(charset, errors="replace")

    parser = _HTMLTextExtractor()
    parser.feed(raw_html)
    parser.close()
    text, metadata = parser.get_extracted()
    metadata["url"] = url
    return text, metadata


def _load_input(target: str | None, text_arg: str | None = None) -> tuple[str, dict[str, Any] | None]:
    """Load input text from --text, stdin ('-'), URL, or local file path."""
    if text_arg is not None:
        return text_arg, None
    if target is None or target == "-":
        return sys.stdin.read(), None
    if target.startswith(("http://", "https://")):
        return _fetch_url_text(target)

    path = Path(target)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {target}")
    return path.read_text(encoding="utf-8"), {"file": str(path)}


def _format_audit_report(report: dict[str, Any]) -> str:
    """Format a deterministic GEO audit report for terminal display."""
    if "erro" in report:
        return f"Error: {report['erro']}"

    m = report["metricas"]
    lines = [
        "=" * 60,
        f"GEO AUDIT REPORT (Session: {report['session_id']})",
        "=" * 60,
        f"GEO Score:            {m['geo_score']} / 100 ({m['geo_qualidade']})",
        f"Total Words:          {m['total_palavras']} ({m['total_sentencas']} sentences)",
        f"PAWC (Normalized):    {m['pawc_normalizado']} (total: {m['pawc_total']})",
        f"Extractability Avg:   {m['extractability_media']}",
        f"Claims Density:       {m['densidade_claims_por_100']} / 100 words "
        f"({m['total_claims']} claims: {m['numeros_encontrados']} numbers, {m['entidades_encontradas']} entities)",
        f"RAG 60w Trigger:      {'PASS' if m['rag_gatilho_pass'] else 'FAIL'} "
        f"({m['rag_block_density_60w']} claims/100w in first {m['rag_block_palavras']}w)",
        f"Sentence Length Alerts: {m['sentencas_fora_do_otimo']} "
        f"(short: {m['sentencas_muito_curtas']}, long: {m['sentencas_muito_longas']})",
    ]

    meta = report.get("source_metadata")
    if meta:
        lines.append("-" * 60)
        lines.append("Source Metadata:")
        if "url" in meta:
            lines.append(f"  URL:              {meta['url']}")
            lines.append(f"  Title:            {meta['title'] or '[MISSING]'}")
            lines.append(f"  Meta Description: {meta['meta_description'] or '[MISSING]'}")
        elif "file" in meta:
            lines.append(f"  File:             {meta['file']}")

    lines.append("=" * 60)
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="geoai",
        description="Deterministic Generative Engine Optimization (GEO) audit and prompt engine.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser(
        "audit",
        help="Run a deterministic GEO audit on a URL, local file, or stdin ('-').",
    )
    audit_parser.add_argument("target", help="URL (http/https), file path, or '-' for stdin.")
    audit_parser.add_argument("--query", "-q", default=None, help="Optional target search query/intent.")
    audit_parser.add_argument("--json", action="store_true", dest="as_json", help="Output full JSON report.")

    prompt_parser = subparsers.add_parser(
        "generate-prompt",
        help="Generate an optimization prompt grounded in deterministic GEO metrics.",
    )
    prompt_parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help="File path, URL, or '-' for stdin (omit if using --text).",
    )
    prompt_parser.add_argument("--text", "-t", default=None, help="Inline text to optimize.")
    prompt_parser.add_argument("--query", "-q", default=None, help="Optional target search query/intent.")
    prompt_parser.add_argument("--json", action="store_true", dest="as_json", help="Output JSON with prompt and metrics.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `geoai`."""
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        text_arg = getattr(args, "text", None)
        texto, source_meta = _load_input(args.target, text_arg=text_arg)
    except (FileNotFoundError, urllib.error.URLError, ValueError) as exc:
        print(f"Error loading input: {exc}", file=sys.stderr)
        return 1

    report = analisar_texto(texto=texto, query_alvo=args.query)
    if "erro" in report:
        print(f"Error: {report['erro']}", file=sys.stderr)
        return 1

    if source_meta:
        report["source_metadata"] = source_meta

    if args.command == "audit":
        if args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(_format_audit_report(report))
        return 0

    if args.command == "generate-prompt":
        if args.as_json:
            payload = {
                "geo_score": report["metricas"]["geo_score"],
                "geo_qualidade": report["metricas"]["geo_qualidade"],
                "prompt_pronto": report["prompt_pronto"],
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(report["prompt_pronto"])
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
