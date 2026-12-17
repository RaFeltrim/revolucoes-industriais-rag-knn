# Análise de Dados das Quatro Revoluções Industriais (RAG + KNN)

Repositório estruturado para organizar, modelar e analisar o consumo de recursos naturais, os impactos ambientais e as tecnologias de mitigação ao longo das quatro Revoluções Industriais, combinando tabelas relacionais, análise de vizinhança/clusterização (KNN e K-Means) e recuperação de contexto via RAG (Retrieval-Augmented Generation) baseado em TF-IDF.

> **Nota:** implementação, dados e anotações próprios do autor. A governança de repositório segue um padrão próprio inspirado na disciplina APOO-USP; este repositório não contém material da disciplina (slides, enunciados ou provas) nem representa vínculo oficial com a USP.

## Sumário

- [Objetivo](#objetivo)
- [Estrutura do Repositório](#estrutura-do-repositório)
- [Modelo Relacional dos Dados](#modelo-relacional-dos-dados)
- [Pipeline Analítico (RAG + KNN / K-Means)](#pipeline-analítico-rag--knn--k-means)
- [Infraestrutura de Referência e Documentação Técnica](#infraestrutura-de-referência-e-documentação-técnica)
- [Como Executar e Validação de Higiene](#como-executar-e-validação-de-higiene)
- [Certificações Microsoft AI e Grafo de Conhecimento](#certificações-microsoft-ai-e-grafo-de-conhecimento)

## Objetivo

Estruturar uma base analítica comparativa que conecte:

- **Insumos e Recursos Críticos**: os três principais minérios ou fontes energéticas de cada revolução, com seu marco temporal e impactos ambientais.
- **Métricas-Chave de Intensidade**:
  - Índice de extração mineral (escala comparativa por período);
  - Intensidade energética relativa da produção;
  - Emissão de poluentes per capita relativa;
  - Índice de mitigação aplicada.
- **Tecnologias e Políticas de Mitigação**: soluções regulatórias e tecnológicas desenvolvidas para conter a degradação ambiental e promover a transição para modelos circulares e neutros em carbono.

## Estrutura do Repositório

```text
revolucoes-industriais-rag-knn/
├── .github/
│   └── workflows/
│       └── ci.yml                            # Pipeline de Integração Contínua e validação de higiene
├── artigos_cientificos/
│   ├── 01_Krausmann_2009_Global_Materials_Use/resumo_dados.md
│   ├── 02_Steffen_2015_Planetary_Boundaries/resumo_dados.md
│   ├── 03_Watari_2019_Material_Requirement_Energy_Transition/resumo_dados.md
│   ├── 04_Sovacool_2020_Sustainable_Minerals_Low_Carbon/resumo_dados.md
│   └── 05_Friedlingstein_Global_Carbon_Budget/resumo_dados.md
├── comparacao_curriculos/
│   └── comparacao_engenharia_software_ifsp_vs_global.md
├── data/
│   ├── recursos_revolucoes.csv               # Tabela relacional 1: marcos, 3 recursos, métricas e impactos
│   ├── mitigacoes_tecnologias.csv            # Tabela relacional 2: tecnologias ligadas por ID_Revolucao
│   ├── matriz_comparativa_knn.csv            # Matriz macro (N=4) para vizinhança KNN e mapa de calor
│   └── matriz_granular_knn.csv               # Matriz granular (N=20 subperíodos) para K-Means e métricas
├── docs/
│   ├── sintese_historica_impactos.md         # Base textual (4 seções ##) para indexação no pipeline RAG
│   ├── Guia_Infraestrutura_Modelos_Leves_Cloud_GPU_e_Metricas.md
│   ├── Certificacoes_Microsoft_IA_Agentes_Governanca_Arquitetura.md
│   ├── certificacoes_microsoft_ia_foundry.md
│   └── Dossie_Consolidado_Revolucoes_Clima_Curriculos.md
├── graphify/
│   └── graph.json                            # Grafo de conhecimento (nós, clusters e arestas)
├── scripts/
│   ├── check_repo_hygiene.py                 # Validação de higiene e detecção de vazamentos
│   └── check_links.py                        # Checagem de integridade de links relativos em Markdown
├── src/
│   ├── knn_clustering.py                     # NearestNeighbors (N=4), K-Means (N=20) e mapa de calor
│   └── rag_pipeline.py                       # Recuperação TF-IDF + Cosseno e métricas de recuperação
├── tests/
│   └── test_rag_knn_pipeline.py              # Testes unitários e de integração
├── .gitignore
├── requirements.txt
└── README.md
```

## Modelo Relacional dos Dados

As tabelas principais em `data/` conectam-se pela chave estrangeira `ID_Revolucao` (1 a 4):

- [recursos_revolucoes.csv](data/recursos_revolucoes.csv): registra o período histórico (`Marco_Temporal`), os três recursos/minérios principais (`Recurso_1`, `Recurso_2`, `Recurso_3`), indicadores quantitativos de referência e o impacto ambiental predominante.
- [mitigacoes_tecnologias.csv](data/mitigacoes_tecnologias.csv): registra cada solução regulatória ou tecnológica (`Tecnologia_Solucao`), sua categoria (`Tipo_Mitigacao`), mecanismo de aplicação e efeito na redução da pegada ambiental.
- [matriz_comparativa_knn.csv](data/matriz_comparativa_knn.csv): matriz agregada ($N=4$, uma linha por Revolução Industrial) utilizada para comparação ilustrativa de vizinhança e geração do mapa de calor.
- [matriz_granular_knn.csv](data/matriz_granular_knn.csv): matriz granular ($N=20$, 5 subperíodos por Revolução Industrial) com os indicadores `Indice_Extracao_Mineral`, `Intensidade_Energetica_Relativa`, `Emissao_Per_Capita_Relativa` e `Indice_Mitigacao_Aplicada`, permitindo validação estatística de clusterização ($2 \le k \le N-1$).

> **Nota metodológica:** Os valores numéricos das matrizes comparativas representam ordens de grandeza e índices normalizados para fins de modelagem comparativa, uma vez que danos ambientais históricos são cumulativos e interdependentes.

## Pipeline Analítico (RAG + KNN / K-Means)

### Recuperação de Contexto ([src/rag_pipeline.py](src/rag_pipeline.py))

- **Indexação e Busca**: utiliza **TF-IDF + Similaridade de Cosseno** (`TfidfVectorizer` e `cosine_similarity` do `scikit-learn`) sobre os blocos de [docs/sintese_historica_impactos.md](docs/sintese_historica_impactos.md) segmentados por cabeçalhos `\n## ` (4 blocos correspondentes às 4 Revoluções Industriais).
- **Avaliação de Recuperação**: a função `avaliar_recuperacao(...)` mensura o recuperador sobre consultas-gabarito retornando `precision_at_k`, `recall_at_k`, `mrr` (Mean Reciprocal Rank) e `latency_ms`.
- **Consulta Relacional**: `consultar_tabelas_relacionais(id_revolucao)` integra os registros estruturados de `recursos_revolucoes.csv` e `mitigacoes_tecnologias.csv`.

### Vizinhança e Clusterização ([src/knn_clustering.py](src/knn_clustering.py))

- **Análise Macro (`N=4`)**: `analisar_vizinhos_knn(df)` aplica `StandardScaler` + `NearestNeighbors` (distância euclidiana) sobre `data/matriz_comparativa_knn.csv` para identificar a revolução mais próxima de cada período. Por possuir apenas 4 amostras, essa matriz é usada apenas para comparação ilustrativa de vizinhança e geração do mapa de calor (`gerar_matriz_calor`).
- **Clusterização Granular (`N=20`)**: `avaliar_clusterizacao_granular(df_granular, n_clusters=4)` executa `KMeans` padronizado sobre `data/matriz_granular_knn.csv`, calculando `silhouette_score`, `davies_bouldin_score` e `inertia`.

## Infraestrutura de Referência e Documentação Técnica

Os documentos em `docs/` aprofundam o referencial teórico, arquitetural e educacional do projeto (não implementados diretamente nos scripts Python locais, que são intencionalmente leves e determinísticos):

- [docs/Guia_Infraestrutura_Modelos_Leves_Cloud_GPU_e_Metricas.md](docs/Guia_Infraestrutura_Modelos_Leves_Cloud_GPU_e_Metricas.md): diretrizes de referência para modelos quantizados (`GGUF`/`llama.cpp`), compactação `ZIM` (`libzim`), gateway LiteLLM, Cloud GPU Leasing e métricas avançadas de avaliação.
- [comparacao_curriculos/comparacao_engenharia_software_ifsp_vs_global.md](comparacao_curriculos/comparacao_engenharia_software_ifsp_vs_global.md): análise comparativa entre o Bacharelado em Engenharia de Software do IFSP São Carlos e referências globais (CMU, MIT e Stanford).

## Como Executar e Validação de Higiene

- Instale as dependências:

```bash
pip install -r requirements.txt
```

- Execute a análise KNN macro (`N=4`), a clusterização granular K-Means (`N=20`) e a geração do mapa de calor:

```bash
python src/knn_clustering.py
```

- Execute o pipeline de recuperação TF-IDF e consulta relacional:

```bash
python src/rag_pipeline.py
```

- Execute a suíte de testes e os scripts de verificação de higiene e links:

```bash
pytest tests/ -v
python scripts/check_repo_hygiene.py
python scripts/check_links.py
```

## Certificações Microsoft AI e Grafo de Conhecimento

- [docs/Certificacoes_Microsoft_IA_Agentes_Governanca_Arquitetura.md](docs/Certificacoes_Microsoft_IA_Agentes_Governanca_Arquitetura.md) e [docs/certificacoes_microsoft_ia_foundry.md](docs/certificacoes_microsoft_ia_foundry.md): mapeamento das certificações Microsoft (`AB-620`, `AB-650`, `AB-731`, `AI-500` e `AB-100`), seus pré-requisitos de nível Associate e arquitetura de referência com Azure AI Foundry.
- [docs/Dossie_Consolidado_Revolucoes_Clima_Curriculos.md](docs/Dossie_Consolidado_Revolucoes_Clima_Curriculos.md): dossiê consolidado conectando revoluções industriais, fronteiras planetárias, comparação curricular e governança de IA.
- [graphify/graph.json](graphify/graph.json): grafo de conhecimento estruturado (nós, clusters e arestas) mapeando conexões semânticas entre marcos industriais, mitigações, literatura científica, currículos e certificações.
