# Nexora GEO Audit Engine — Generative Engine Optimization v3.3

<div align="center">
  <img src="https://img.shields.io/badge/Release-v3.3--Production-06b6d4?style=for-the-badge&logo=fastapi&logoColor=white" alt="Version 3.3" />
  <img src="https://img.shields.io/badge/Architecture-FastAPI%20%2B%20Vanilla%20JS%20%2B%20SQLite-10b981?style=for-the-badge&logo=python&logoColor=white" alt="Architecture" />
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License MIT" />
  <img src="https://img.shields.io/badge/Scientific%20Benchmark-KDD%202024%20Paper-8b5cf6?style=for-the-badge" alt="KDD 2024" />
  <img src="https://img.shields.io/badge/Calculations-Purely%20Deterministic%20(Local)-f59e0b?style=for-the-badge" alt="Deterministic" />
</div>

<br />

> **Auditor matemático determinístico e gerador de prompts iterativos para maximizar a citabilidade de textos em motores de busca generativos (ChatGPT Search, Perplexity AI, Google Gemini e Microsoft Copilot).**
> Base teórica e empírica fundamentada no artigo de Aggarwal et al. (*KDD 2024*, arXiv:2311.09735).

---

## 🎯 Por que GEO (Generative Engine Optimization)?

Enquanto o **SEO tradicional** foi concebido para ranquear links azuis no Google por meio de palavras-chave repetitivas e backlinks, o **GEO** atua sobre motores de **RAG (Retrieval-Augmented Generation)**:

* **Janela de atenção finita:** Modelos LLM priorizam tokens nos primeiros chunks semânticos (*Attention Decay*).
* **Fator de Alucinação:** LLMs descartam parágrafos puramente promocionais e privilegiam dados numéricos, percentuais auditáveis e citações autoritativas.
* **Autocontenção Atômica:** Textos otimizados para GEO sobrevivem à fragmentação (*chunking*) em bases vetoriais sem perder o sujeito ou a clareza factual.

---

## ⚡ Principais Funcionalidades

- **🧮 Auditoria Matemática Determinística (0 a 100):**
  - **Métrica PAWC (*Position-Adjusted Word Count*):** Mede a concentração de termos-chave e intenção no terço inicial do texto.
  - **Gatilho de 60 Palavras (RAG Chunking):** Avalia se o parágrafo inicial é uma definição categórica autocontida.
  - **Densidade Semântica & Factual:** Quantifica dados numéricos, métricas de negócio e conformidades regulatórias (LGPD, SOC2, etc.).
  - **Diversidade Léxica & Causalidade:** Diagnostica a riqueza vocabular e a clareza de causa-efeito.

- **🤖 Prompt de Refinamento Pronto para IAs:**
  - A ferramenta não altera o texto subjetivamente: ela emite um **laudo técnico** e um **prompt parametrizado** que ensina os princípios de GEO para qualquer IA externa (ChatGPT, Claude, Gemini, etc.).

- **🔄 Sistema de Sessões e Cálculo de Delta Evolutivo:**
  - Ao colar de volta o texto reescrito pela IA externa na mesma sessão, o motor calcula automaticamente a **evolução percentual (Delta Δ)** entre versões e adapta o próximo prompt de refinamento.

- **📚 Guia Técnico Completo Integrado:**
  - Drawer lateral interativo com a fundamentação dos 9 métodos GEO-bench, equações matemáticas e glossário de termos RAG.

- **🔒 Workspace com Autenticação e SQLite Local:**
  - Isolamento de histórico e auditorias por usuário com hash PBKDF2 e tokens de sessão.

---

## 🏗️ Arquitetura do Projeto

```
GEO/
├── app.py                     # Servidor FastAPI com rotas REST e controle de sessões
├── geo_auditor.py             # Motor de cálculo matemático determinístico (PAWC, Factual, RAG)
├── geo_db.py                  # Camada de banco de dados SQLite local com hash de senhas
├── geo_rewriter_agent.py      # Módulo runner e CLI complementar
├── static/
│   ├── index.html             # Interface minimalista inspirada em Base UI / shadcn devtools
│   ├── style.css              # Sistema de design responsivo com paleta Zinc e Cyan
│   └── app.js                 # Lógica de interface, manipulação de estado, abas e requisições
├── requirements.txt           # Dependências de execução
└── README.md                  # Documentação técnica do projeto
```

---

## 🚀 Como Executar Localmente

### 1. Clonar o repositório
```bash
git clone https://github.com/srdanielalmeida/geoai.git
cd geoai
```

### 2. Criar e ativar o ambiente virtual (opcional, mas recomendado)
```bash
python -m venv venv

# No Windows:
venv\Scripts\activate

# No Linux/macOS:
source venv/bin/activate
```

### 3. Instalar dependências
```bash
pip install -r requirements.txt
```

### 4. Iniciar o servidor
```bash
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Acesse no seu navegador: **`http://127.0.0.1:8000`**

---

## 📖 Como Usar o Fluxo de Otimização

1. **Cole o Texto:** Insira o texto institucional, artigo técnico ou página de produto na coluna de entrada.
2. **Auditar Texto:** O motor calcula as métricas matemáticas e gera o laudo instantaneamente.
3. **Copiar Prompt:** Clique em **"Copiar Prompt"** e cole no seu modelo de IA de preferência (ChatGPT, Claude ou Gemini).
4. **Iterar e Evoluir:** Cole a resposta gerada pela IA de volta na mesma sessão para acompanhar a subida do GEO Score e os ganhos em PAWC e densidade.

---

## 📑 Referência Acadêmica

* **Paper:** Aggarwal, P. et al. (*GEO: Generative Engine Optimization*). KDD 2024. [arXiv:2311.09735](https://arxiv.org/abs/2311.09735).
* **Projeto & Direção:** [Nexora Tecnologia](https://nexoratecnologia.com)

---

## ⚖️ Licença

Distribuído sob a licença MIT. Consulte `LICENSE` para mais informações.
