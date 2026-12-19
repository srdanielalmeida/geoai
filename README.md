# geoai — Deterministic Generative Engine Optimization (GEO) Engine

<div align="center">

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/srdanielalmeida/geoai/actions/workflows/ci.yml/badge.svg)](https://github.com/srdanielalmeida/geoai/actions/workflows/ci.yml)

</div>

> **Deterministic mathematical auditor and iterative prompt generator for maximizing content citability in generative search engines (ChatGPT Search, Perplexity AI, Google Gemini, Copilot).**
> Grounded in *GEO: Generative Engine Optimization* (Aggarwal et al., **KDD 2024**, [`arXiv:2311.09735`](https://arxiv.org/abs/2311.09735)).

<div align="center">
  <img src="assets/cli-demo.svg" alt="geoai audit run on examples/demo.txt" width="760">
  <br><sub>Real output of <code>geoai audit examples/demo.txt</code> — reproduce it with the file in <a href="examples/demo.txt"><code>examples/</code></a>.</sub>
</div>

---

## Why GEO?

Traditional SEO optimizes for ten blue links. **Generative Engine Optimization** optimizes for **RAG (Retrieval-Augmented Generation)** pipelines:

- **Positional attention decay (PAWC):** facts in the opening sentences carry more weight.
- **60-word primary RAG chunk:** chunkers often isolate the first ~60 words as the retrieval anchor.
- **Factual density & extractability:** self-contained sentences with verifiable numbers and entities survive chunking.

No LLM is called by the audit: every number is computed locally and is reproducible.

## Audit flow

```mermaid
flowchart LR
    A["Input<br/>(URL, file or stdin)"] --> B["Text + metadata extraction<br/>(title, meta description, body)"]
    B --> C["Deterministic metrics<br/>PAWC · extractability<br/>claims density · 60w RAG block"]
    C --> D["Composite GEO score<br/>(0–100 + breakdown)"]
    D --> E["Educational report<br/>+ iterative prompt"]
    E --> F["Terminal / JSON / Python API"]
```

## Install

> **Distribution status:** the PyPI project name `geoai` is already used by an unrelated package, so this project is **not published under that name**. Install from source:

```bash
pip install "git+https://github.com/srdanielalmeida/geoai.git"
```

Optional extras: `pip install "geoai[web] @ git+https://github.com/srdanielalmeida/geoai.git"` (FastAPI UI) and `[llm]` (Gemini rewriter agent).

## CLI

```bash
# Audit a live page (title, meta description and visible text)
geoai audit https://danielalmeida.org --query "AI Systems Engineer"

# Audit a local file, machine-readable
geoai audit article.md --json

# Generate a ready-to-paste optimization prompt
geoai generate-prompt article.md --query "vector database RAG"
geoai generate-prompt --text "Our platform helps teams automate workflows faster."
```

## Python API

```python
from geoai import analisar_texto

report = analisar_texto(
    "Nexora GEO Engine computes deterministic PAWC scores with 100% reproducibility.",
    query_alvo="deterministic GEO audit",
)
print(report["metricas"]["geo_score"], report["metricas"]["geo_qualidade"])
print(report["prompt_pronto"])
```

## Development

```bash
git clone https://github.com/srdanielalmeida/geoai.git && cd geoai
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md) and [SECURITY.md](SECURITY.md).

## Reference & license

- Aggarwal, P. et al. *GEO: Generative Engine Optimization*. KDD 2024. [`arXiv:2311.09735`](https://arxiv.org/abs/2311.09735)
- Author: [Daniel Almeida](https://danielalmeida.org) · [Nexora Tecnologia](https://nexoratecnologia.com)
- Licensed under the [MIT License](LICENSE).
