from pathlib import Path
import time
import unicodedata
from typing import Any
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def carregar_base_textual(caminho_docs: str = "docs/sintese_historica_impactos.md") -> list[str]:
    """Carrega e segmenta a base documental Markdown por secoes (## )."""
    texto = Path(caminho_docs).read_text(encoding="utf-8")
    blocos = [b.strip() for b in texto.split("\n## ") if b.strip()]
    return blocos


def recuperar_contexto(pergunta: str, blocos: list[str], top_k: int = 2) -> list[str]:
    """Recupera os top_k blocos mais relevantes usando TF-IDF e similaridade de cosseno."""
    if not blocos or top_k <= 0:
        return []
    if not pergunta or not pergunta.strip():
        return blocos[:top_k]

    vectorizer = TfidfVectorizer(strip_accents="unicode")
    matriz_blocos = vectorizer.fit_transform(blocos)
    vetor_pergunta = vectorizer.transform([pergunta])
    similaridades = cosine_similarity(vetor_pergunta, matriz_blocos).flatten()

    indices_ordenados = sorted(
        range(len(blocos)),
        key=lambda i: similaridades[i],
        reverse=True,
    )
    return [blocos[i] for i in indices_ordenados[:top_k]]


def _remover_acentos(texto: str) -> str:
    """Remove marcas diacriticas para comparacao normalizada."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _identificar_blocos_relevantes(blocos: list[str], relevantes: list[Any]) -> set[int]:
    """Resolve indices de blocos relevantes a partir de indices inteiros ou termos-chave."""
    indices: set[int] = set()
    blocos_norm = [_remover_acentos(bloco.lower()) for bloco in blocos]
    for item in relevantes:
        if isinstance(item, int):
            if 0 <= item < len(blocos):
                indices.add(item)
        elif isinstance(item, str):
            termo = _remover_acentos(item.lower())
            for idx, bloco_norm in enumerate(blocos_norm):
                if termo in bloco_norm:
                    indices.add(idx)
    return indices


def avaliar_recuperacao(
    consultas_gabarito: list[dict[str, Any]] | None = None,
    blocos: list[str] | None = None,
    top_k: int = 2,
) -> dict[str, float]:
    """Avalia o recuperador TF-IDF retornando precision_at_k, recall_at_k, mrr e latency_ms."""
    if blocos is None:
        blocos = carregar_base_textual()

    if consultas_gabarito is None:
        consultas_gabarito = [
            {
                "pergunta": "carvao mineral maquina a vapor primeira revolucao",
                "relevantes": ["carvao", "vapor"],
            },
            {
                "pergunta": "petroleo aco eletrificacao segunda revolucao",
                "relevantes": ["petroleo", "eletrificacao"],
            },
            {
                "pergunta": "litio cobalto economia circular quarta revolucao",
                "relevantes": ["litio", "cobalto"],
            },
        ]

    if not consultas_gabarito or not blocos or top_k <= 0:
        return {
            "precision_at_k": 0.0,
            "recall_at_k": 0.0,
            "mrr": 0.0,
            "latency_ms": 0.0,
        }

    precisions: list[float] = []
    recalls: list[float] = []
    reciprocal_ranks: list[float] = []
    latencias_ms: list[float] = []

    bloco_para_idx = {bloco: idx for idx, bloco in enumerate(blocos)}

    for item in consultas_gabarito:
        pergunta = item.get("pergunta", "")
        relevantes_raw = item.get("relevantes", [])
        relevantes_idx = _identificar_blocos_relevantes(blocos, relevantes_raw)

        inicio = time.perf_counter()
        recuperados = recuperar_contexto(pergunta, blocos, top_k=top_k)
        latencia_ms = (time.perf_counter() - inicio) * 1000.0
        latencias_ms.append(latencia_ms)

        recuperados_idx = [bloco_para_idx[b] for b in recuperados if b in bloco_para_idx]
        acertos = sum(1 for idx in recuperados_idx if idx in relevantes_idx)

        precisions.append(acertos / len(recuperados_idx) if recuperados_idx else 0.0)
        recalls.append(acertos / len(relevantes_idx) if relevantes_idx else 0.0)

        rr = 0.0
        for rank, idx in enumerate(recuperados_idx, start=1):
            if idx in relevantes_idx:
                rr = 1.0 / rank
                break
        reciprocal_ranks.append(rr)

    n = len(consultas_gabarito)
    return {
        "precision_at_k": round(sum(precisions) / n, 4),
        "recall_at_k": round(sum(recalls) / n, 4),
        "mrr": round(sum(reciprocal_ranks) / n, 4),
        "latency_ms": round(sum(latencias_ms) / n, 4),
    }


def consultar_tabelas_relacionais(id_revolucao: int) -> dict:
    """Consulta recursos e mitigacoes associados a uma Revolucao Industrial."""
    recursos = pd.read_csv("data/recursos_revolucoes.csv")
    mitigacoes = pd.read_csv("data/mitigacoes_tecnologias.csv")

    rec = recursos[recursos["ID_Revolucao"] == id_revolucao].to_dict(orient="records")
    mit = mitigacoes[mitigacoes["ID_Revolucao"] == id_revolucao].to_dict(orient="records")
    return {"recursos": rec, "mitigacoes": mit}


if __name__ == "__main__":
    blocos_rag = carregar_base_textual()
    consulta = "litio cobalto economia circular quarta revolucao"
    trechos = recuperar_contexto(consulta, blocos_rag)
    print("=== Trechos Recuperados (RAG TF-IDF) ===")
    for idx, trecho in enumerate(trechos, start=1):
        print(f"\n[{idx}] {trecho[:300]}...")
    print("\n=== Avaliacao de Recuperacao ===")
    print(avaliar_recuperacao(blocos=blocos_rag))
    print("\n=== Dados Relacionais (ID 4) ===")
    print(consultar_tabelas_relacionais(4))
