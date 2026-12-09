# geoai — Deterministic Generative Engine Optimization (GEO) Engine

<div align="center">

[![PyPI version](https://img.shields.io/pypi/v/geoai.svg)](https://pypi.org/project/geoai/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/srdanielalmeida/geoai/actions/workflows/ci.yml/badge.svg)](https://github.com/srdanielalmeida/geoai/actions/workflows/ci.yml)

</div>

> **Deterministic mathematical auditor and iterative prompt generator for maximizing content citability in generative search engines (ChatGPT Search, Perplexity AI, Google Gemini, and Copilot).**
> Grounded in *GEO: Generative Engine Optimization* (Aggarwal et al., **KDD 2024**, [`arXiv:2311.09735`](https://arxiv.org/abs/2311.09735)).

---

## Why GEO?

Traditional SEO optimizes for ten blue links via keyword frequency and backlinks. **Generative Engine Optimization (GEO)** optimizes for **RAG (Retrieval-Augmented Generation)** pipelines:

- **Positional Attention Decay (PAWC):** LLMs disproportionately weight facts and entity definitions located in the opening sentences.
- **60-Word Primary RAG Chunk:** Vector chunkers frequently isolate the first ~60 words as the primary retrieval anchor.
- **Factual Density & Extractability:** Models penalize vague marketing fluff and reward self-contained sentences rich in verifiable numbers, entities, and causal claims.

---

## Audit & Optimization Flow

```mermaid
flowchart LR
    A["Input<br/>(URL, File, or Text)"] --> B["HTML / Text Extraction<br/>(Metadata + Clean Body)"]
    B --> C["Deterministic Metrics<br/>(PAWC, Extractability,<br/>Claims Density, 60w RAG)"]
    C --> D["Composite GEO Score<br/>(0–100 + Breakdown)"]
    D --> E["Educational Report<br/>& Iterative Prompt"]
    E --> F["CLI / JSON Output<br/>or Python API"]
```

---

## Installation

Install the lightweight core package (zero external LLM dependencies required for deterministic auditing):

```bash
pip install geoai
```

Optional extras for the FastAPI web UI or Gemini rewriter agent:

```bash
pip install "geoai[web]"   # FastAPI + Uvicorn web backend
pip install "geoai[llm]"   # Google GenAI SDK + python-dotenv
pip install "geoai[all]"   # Full suite including dev tools
```

---

## CLI Usage

### Audit a URL or local file

```bash
# Audit a live web page (extracts title, meta description, and visible content)
geoai audit https://danielalmeida.org --query "AI Systems Engineer"

# Audit a local Markdown or text file and output structured JSON
geoai audit article.md --json
```

### Generate an optimization prompt

```bash
# Generate a ready-to-paste optimization prompt from a file
geoai generate-prompt article.md --query "vector database RAG"

# Or pass inline text directly
geoai generate-prompt --text "Our platform helps teams automate workflows faster."
```

---

## Python Library Usage

```python
from geoai import analisar_texto

text = (
    "Nexora GEO Engine computes deterministic PAWC scores with 100% reproducibility. "
    "Aggarwal et al. (KDD 2024) showed up to 40% visibility gains in generative search."
)

report = analisar_texto(text, query_alvo="deterministic GEO audit")

print("GEO Score:", report["metricas"]["geo_score"])
print("Quality:", report["metricas"]["geo_qualidade"])
print("PAWC:", report["metricas"]["pawc_normalizado"])
print(report["prompt_pronto"])
```

---

## Development & Testing

```bash
git clone https://github.com/srdanielalmeida/geoai.git
cd geoai
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -v
```

---

## Academic Reference & License

- **Paper:** Aggarwal, P. et al. *GEO: Generative Engine Optimization*. KDD 2024. [`arXiv:2311.09735`](https://arxiv.org/abs/2311.09735).
- **Author:** [Daniel Almeida](https://danielalmeida.org) — [Nexora Tecnologia](https://nexoratecnologia.com).
- **License:** Distributed under the [MIT License](LICENSE).
