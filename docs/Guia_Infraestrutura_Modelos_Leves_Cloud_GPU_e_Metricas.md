# Guia de Infraestrutura, Modelos Leves (GGUF/llama.cpp), Cloud GPU Leasing e Métricas de Agentes Analistas

Este documento estabelece o referencial técnico de engenharia para implementação, orquestração e sustentação de modelos de linguagem leves, ambientes híbridos de hardware, validação analítica estrita e governança de código.

# 1. Execução de Modelos Matemáticos Leves e Otimização de Memória

## 1.1. Destilação e Quantização Extrema (GGUF via llama.cpp)

A execução de modelos locais para raciocínio lógico e matemático não requer necessariamente clusters extensos de inferência. A destilação de modelos de fronteira em arquiteturas compactas (como DeepSeek-R1-Distill-Qwen-1.5B e 7B) viabiliza computação determinística na borda.

- Formatos de Quantização K-Quants (llama.cpp):

- Q2_K: Alocação de 2.56 bits por peso efetivo. Aplica matrizes de super-blocos de 256 valores onde blocos de 16 escalares utilizam quantização linear de 2 bits associada a escalares em 4/6 bits. Recomendado para o modelo 7B em restrições extremas de VRAM/RAM.

- Q3_K_M: Alocação mista de 3 bits com preservação de precisão nos blocos de atenção e primeiras camadas de feed-forward, minimizando a degradação de perplexidade (alvo ilustrativo estimado: *perplexity drop* < 0.18 em relação ao modelo FP16 base, variável conforme domínio e corpus).

- Parâmetros de Offloading e Footprint Sub-500 MB (Modelo 1.5B):

- Utilizando o llama.cpp compilado com aceleração AVX2/AVX-512 ou backend cuBLAS/Metal:

```bash
./llama-cli \
  --model ./models/deepseek-r1-distill-1.5b-q2_k.gguf \
  --ctx-size 2048 \
  --n-predict 512 \
  --threads 4 \
  --n-gpu-layers 0 \
  --batch-size 128 \
  --ubatch-size 32 \
  --cache-type-k f32 --cache-type-v f32 \
  --mlock \
  --prompt "Instrução: Calcule a derivada parcial..."
```

  *(Nota: `--cache-type-k f32 --cache-type-v f32` — ou nas flags curtas `-ctk f32 -ctv f32` — substitui a antiga flag depreciada `--memory-f32` no `llama.cpp`.)*

- Ao configurar `--n-gpu-layers 0` (execução 100% CPU) combinado com contexto restrito a 2.048 tokens e buffer de ativação unificado, estima-se que o modelo de 1.5B quantizado em Q2_K opere com footprint de memória residente (RSS) alvo inferior a 480 MB de RAM (valor ilustrativo dependente da versão do runtime e do sistema operacional).

## 1.2. Compactação Densa de Corpora Científicos (Formato ZIM) e Green AI

A retenção de grandes volumes de dados textuais e ontologias analíticas impõe custos térmicos e energéticos significativos de I/O em ambientes de produção contínua.

- Arquitetura ZIM (Zeno Improved): Formato de compressão por blocos direcionado a estruturas hipertextuais. Utiliza algoritmos de compressão LZMA2 ou Zstandard indexados por clusters internos.

- Acesso Direto Sem Descompactação:

- A biblioteca `libzim` (C++) ou seu binding oficial Python (`libzim`) realizam seeks binários diretamente sobre índices de deslocamento (byte-offset tables), extraindo artigos científicos ou chunks vetoriais isolados sem carregar o arquivo na íntegra para a memória principal.

- Alinhamento com Green Software Engineering:

- Redução estimada de I/O de disco (alvo ilustrativo > 70% em cenários de leitura seletiva por offset comparado a bases NoSQL não compactadas).

- Minimização do desgaste de ciclos de escrita/leitura em SSDs NVMe.

- Redução substancial de emissão de carbono por computação indireta (escopo 2 e 3 do GHG Protocol) via cache determinístico em memória somente para os offsets demandados pelo agente.

# 2. Integração CLI, Orquestração Multi-Provedor e Ecossistema

## 2.1. Arquitetura de Gateway Unificado (LiteLLM, Open WebUI, OpenRouter)

Para mitigar o acoplamento proprietário (vendor lock-in), adota-se uma camada de abstração que unifica chamadas a modelos locais (llama.cpp, Ollama) e APIs de fronteira (Anthropic Claude, Google Gemini, OpenAI GPT).

- LiteLLM Proxy: Atua como middleware local servindo a especificação compatível com OpenAI API na porta 8000. Faz o roteamento declarativo por arquivo de configuração:

```yaml
model_list:
  - model_name: local-math-1.5b
    litellm_params:
      model: openai/deepseek-r1-distill-1.5b
      api_base: http://localhost:8080/v1
      api_key: "none"

  - model_name: frontier-reasoning
    litellm_params:
      model: gemini/gemini-1.5-pro-latest
      api_key: "os.environ/GEMINI_API_KEY"

  - model_name: fallback-router
    litellm_params:
      model: openrouter/anthropic/claude-3-5-sonnet
      api_key: "os.environ/OPENROUTER_API_KEY"
```

* **CLI e Open WebUI**: Interfaces CLI (`litellm --config config.yaml`) e interfaces gráficas conteinerizadas conectam-se exclusivamente ao endpoint intermediário. O fallback dinâmico redireciona consultas locais não resolvidas por estouro de contexto para as APIs externas.

### 2.2. Repositórios de Referência e Frameworks de Ponta

* **Unsloth**: Otimização manual de kernels Triton para retropropagação e quantização direta em QLoRA/LoRA de modelos de raciocínio. Reduz o consumo de VRAM em até 80% durante ajustes finos e acelera a taxa de tokens/s em 2x sem perda de precisão matemática.

* **DSPy**: Framework declarativo que substitui heurísticas manuais de prompting por otimizadores de compilação orientados a métricas, alinhando saídas dos modelos locais a schemas estruturados.

* **AutoGen & CrewAI**: Orquestração multi-agente para divisão de tarefas complexas (ex.: Agente Decompositor matemático vs. Agente Verificador de Sintaxe).

## 3. Dimensionamento de Hardware Local vs. Cloud GPU Leasing

### 3.1. Matriz de Dimensionamento de Hardware Local

| Categoria | Processador (CPU) | Acelerador Gráfico (GPU) | Memória do Sistema (RAM) | Armazenamento Primário | Carga de Trabalho Alvo |

| :--- | :--- | :--- | :--- | :--- | :--- |

| **Básico** | AMD Ryzen 5 5600 (6C/12T, >=16MB L3) | NVIDIA RTX 3060 (12GB VRAM GDDR6) | 32GB DDR4 3200MHz (Dual Channel) | 1TB NVMe PCIe 3.0/4.0 (>=3000 MB/s) | Modelos 1.5B/7B Q4/Q2, Embeddings locais e RAG leve |

| **Padrão** | AMD Ryzen 7/9 ou Intel i7/i9 (>=8C/16T) | NVIDIA RTX 4090 ou 3090 (24GB VRAM) | 64GB DDR5 5600MHz / 6000MHz | 2TB NVMe PCIe 4.0 (>=7000 MB/s) | Modelos 14B/32B quantizados, indexação vetorial densa |

| **Sonho** | AMD EPYC ou Threadripper PRO (>=32C/64T) | Multi-GPU (2x–4x A100/H100 80GB HBM) | 256GB+ DDR5 ECC Registered | RAID 0/10 NVMe PCIe 5.0 Enterprise | Modelos 70B+ FP16, Fine-tuning integral, KNN massivo |

### 3.2. Cloud GPU Leasing (RunPod, Lambda Labs, Vast.ai)

A estratégia de infraestrutura deve balancear despesas de capital (CAPEX) e despesas operacionais (OPEX) baseando-se no ciclo de utilização e criticidade de compliance.

* **Substituição de CAPEX por OPEX**:

* Aquisição de hardware *Sonho* demanda investimento inicial superior a USD 40.000, com depreciação acelerada de silício.

* O aluguel por hora (RunPod em faixas de referência de 2026: tipicamente ~$0.59–$0.79/h por RTX 4090 e ~$1.64–$2.20/h por A100 SXM conforme região e modalidade Secure/Community Cloud; além de Lambda Labs e Vast.ai com *spot pricing* dinâmico) converte custos fixos em variáveis. Ideal para reindexação trimestral de bases KNN, geração de dados sintéticos e fine-tuning episódico via Unsloth.

* **Trade-Offs Arquiteturais**:

* **Soberania e Privacidade de Dados**: Hardwares locais asseguram isolamento absoluto (air-gapped), compliance estrito com LGPD/GDPR e proteção contra exfiltração de propriedade intelectual em dados confidenciais.

* **Elasticidade vs. Latência de Rede**: Ambientes em nuvem oferecem elasticidade instantânea de nós multi-GPU, porém introduzem latência de transferência de dados brutos e custos de egress para datasets superiores a 1 TB.

## 4. Análise de Acurácia, Precisão e Métricas para Agentes Analistas (RAG + KNN)

A avaliação da performance analítica exige a separação clara entre a eficiência de indexação topológica (KNN/Vetorial) e a integridade de síntese textual (RAG).

### 4.1. Métricas de Espaço Vetorial e Agrupamento (KNN)

Ao processar projeções analíticas sobre dados aproximados ou hipóteses estatísticas, a separabilidade dos embeddings deve ser validada quantitativamente:

* **Silhouette Score ($s$)**:

* Varia de -1 a +1. Mede a proximidade de cada ponto aos membros de seu próprio cluster em relação aos clusters adjacentes.

* $s_i = \frac{b_i - a_i}{\max(a_i, b_i)}$, onde $a_i$ é a distância intra-cluster média e $b_i$ é a menor distância inter-cluster média.

* **Target Operacional**: $s \ge 0.55$ para clusters categóricos de dados analíticos.

* **Índice Davies-Bouldin ($DB$)**:

* Razão entre a dispersão intra-cluster e a distância entre centróides. Valores menores indicam melhor separabilidade.

* **Target Operacional**: $DB \le 1.2$.

* **Neighborhood Classification Accuracy (KNN Accuracy)**:

* Acurácia de recuperação Top-$k$ para amostras de teste categorizadas a priori.

* Deve atingir no mínimo 92% para $k=5$ na validação cruzada do embedding selecionado.

### 4.2. Métricas de Recuperação e Geração RAG (Frameworks RAGAS / Azure AI Evaluation)

A avaliação da resposta gerada pelo LLM alimentado por RAG assenta-se no tripé de integridade semântica:

```text
[Consulta do Usuário]
│
├─── Context Precision / Context Recall ───► [Chunks Recuperados (KNN/ZIM)]
│                                                    │
│                                               Faithfulness
▼                                                    │
[Resposta do Agente] ◄──────────── Groundedness ──────────────┘
```

* **Context Precision**: Avalia se todos os trechos relevantes na base de conhecimento foram classificados no topo do ranking.

* **Context Recall**: Mensura se todos os fatos necessários para responder à consulta foram capturados nos $k$ documentos recuperados.

* **Faithfulness (Fidelidade)**: Proporção de alegações factuais na resposta do agente que podem ser inferidas diretamente do contexto recuperado, eliminando alucinações.

* **Groundedness**: Grau de aderência das inferências geradas à realidade factual apresentada no contexto de entrada.

### 4.3. Limiares de Aceitação (SLAs Analíticos) e Calibragem

| Parâmetro / Métrica | Limiar Mínimo (SLA) | Ação Corretiva em Desvio |

| :--- | :--- | :--- |

| **Faithfulness Score** | $\ge 0.95$ | Reduzir temperatura de decodificação; reforçar system prompts com checagem estrita de evidência. |

| **Context Recall** | $\ge 0.88$ | Aumentar janela $k$; calibrar tamanho de chunking ou adotar busca híbrida (Dense + BM25). |

| **Silhouette Score** | $\ge 0.50$ | Trocar arquitetura do modelo de embedding ou aplicar fine-tuning contrastivo nos vetores. |

| **Latência por Pergunta** | $\le 2.5\text{ s}$ | Quantizar modelo para Q3_K_M ou efetuar offloading de mais camadas para a GPU local/nuvem. |

## 5. Padrão Ouro de Engenharia e Higiene para Exportação GitHub

Baseado nas diretrizes estruturais de excelência acadêmica e industrial do repositório de referência `RaFeltrim` (APOO-USP), o projeto deve apresentar rastreabilidade integral, modularidade auto-contida e blindagem contra vazamento de credenciais.

### 5.1. Arquitetura Modular do Repositório

Cada subdiretório temático deve conter seu próprio `README.md` explicativo, garantindo encapsulamento funcional:

```text
├── .github/
│   └── workflows/
│       └── ci-hygiene.yml         # Automação de linters, testes e segurança
├── configs/
│   └── litellm-config.yaml        # Mapeamento declarativo de gateways
├── models/
│   └── .gitkeep                   # Diretório de modelos locais (GGUF ignorados)
├── modules/
│   ├── inference_engine/          # Módulo llama.cpp e wrappers de execução
│   │   ├── README.md              # Documentação local auto-contida
│   │   └── engine.py
│   ├── retrieval_rag/             # Lógica de embeddings, KNN e libzim
│   │   ├── README.md
│   │   └── search.py
│   └── agent_evaluator/           # Métricas RAGAS, Silhouette e Davies-Bouldin
│       ├── README.md
│       └── metrics.py
├── scripts/
│   ├── check_repo_hygiene.py      # Sanitizador anti-leaks e caminhos absolutos
│   └── check_links.py             # Validador de links cruzados em Markdown
├── tests/
│   └── test_pipelines.py
├── .gitignore
├── pyproject.toml
└── README.md                      # Documentação raiz unificada
```

### 5.2. Scripts de Higiene e Sanitização

#### Validação de Higiene e Bloqueio de Leaks (`scripts/check_repo_hygiene.py`)

```python

import os

import re

import sys

FORBIDDEN_PATTERNS = [

re.compile(r"\/Users\/[a-zA-Z0-9_\-]+"),          # Caminhos macOS

re.compile(r"C:\\Users\\[a-zA-Z0-9_\-]+"),        # Caminhos Windows

re.compile(r"(?i)api[_-]?key\s*=\s*['\"][a-zA-Z0-9_\-]{16,}['\"]"),

re.compile(r"BEGIN PRIVATE KEY"),

]

BLOCKED_FILES = [".env", ".DS_Store", "core.dump"]

EXTENSIONS_TO_CHECK = (".py", ".md", ".json", ".yaml", ".yml", ".sh")

def sanitize():

violations = 0

for root, dirs, files in os.walk("."):

if ".git" in root or ".venv" in root:

continue

for file in files:

if file in BLOCKED_FILES or file.endswith(".tmp"):

print(f"[ERRO DE HIGIENE] Arquivo proibido encontrado: {os.path.join(root, file)}")

violations += 1

if file.endswith(EXTENSIONS_TO_CHECK):

path = os.path.join(root, file)

with open(path, "r", encoding="utf-8", errors="ignore") as f:

for idx, line in enumerate(f, 1):

for pattern in FORBIDDEN_PATTERNS:

if pattern.search(line):

print(f"[VAZAMENTO DETECTADO] {path}:{idx} -> Padrão proibido identificado.")

violations += 1

if violations > 0:

print(f"\nFalha: {violations} violações de higiene encontradas no repositório.")

sys.exit(1)

print("Sucesso: Repositório validado contra vazamentos e caminhos locais.")

if __name__ == "__main__":

sanitize()
```

### Validação de Integridade de Links Markdown (scripts/check_links.py)

```python
import os

import re

import sys

MD_LINK_PATTERN = re.compile(r"\[.*?\]\((?!http)(.*?)\)")

def verify_links():

broken = 0

for root, _, files in os.walk("."):

if ".git" in root or ".venv" in root:

continue

for file in files:

if file.endswith(".md"):

file_path = os.path.join(root, file)

with open(file_path, "r", encoding="utf-8") as f:

content = f.read()

matches = MD_LINK_PATTERN.findall(content)

for link in matches:

clean_link = link.split("#")[0]

if not clean_link:

continue

target = os.path.normpath(os.path.join(root, clean_link))

if not os.path.exists(target):

print(f"[LINK QUEBRADO] {file_path} -> {clean_link} não resolvido.")

broken += 1

if broken > 0:

print(f"\nFalha: {broken} referências relativas quebradas.")

sys.exit(1)

print("Sucesso: Todas as referências relativas em Markdown são válidas.")

if __name__ == "__main__":

verify_links()
```

## 5.3. Integração Contínua (CI/CD via GitHub Actions)

Configuração do fluxo em .github/workflows/ci-hygiene.yml para assegurar qualidade a cada pull request ou push:

```yaml
name: CI Repository Hygiene & Quality Assurance

on:

push:

branches: [ main, develop ]

pull_request:

branches: [ main ]

jobs:

audit-and-test:

runs-on: ubuntu-latest

steps:

- name: Checkout Código

uses: actions/checkout@v4

- name: Configurar Python

uses: actions/setup-python@v5

with:

python-version: '3.11'

cache: 'pip'

- name: Instalar Dependências

run: |

python -m pip install --upgrade pip

pip install flake8 pytest ragas litellm scikit-learn

- name: Executar Auditoria de Higiene

run: python scripts/check_repo_hygiene.py

- name: Validar Links de Documentação

run: python scripts/check_links.py

- name: Análise Estática (Linter)

run: flake8 modules/ scripts/ tests/ --max-line-length=100 --extend-ignore=E203,W503

- name: Executar Testes Unitários e Validação de Métricas

run: pytest tests/ -v
```
