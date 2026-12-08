import json
from pathlib import Path
import sys

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.knn_clustering import (  # noqa: E402
    COLUNAS_NUMERICAS,
    analisar_vizinhos_knn,
    avaliar_clusterizacao_granular,
    carregar_dados,
    gerar_matriz_calor,
)
from src.rag_pipeline import (  # noqa: E402
    avaliar_recuperacao,
    carregar_base_textual,
    consultar_tabelas_relacionais,
    recuperar_contexto,
)


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """object_pairs_hook que rejeita chaves duplicadas conforme RFC 8259."""
    obj: dict[str, object] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Chave JSON duplicada detectada: {key!r}")
        obj[key] = value
    return obj


# --- Testes de RAG (src/rag_pipeline.py) ---


def test_carregar_base_textual_real() -> None:
    blocos = carregar_base_textual(str(REPO_ROOT / "docs" / "sintese_historica_impactos.md"))
    assert len(blocos) >= 4
    conteudo_total = "\n".join(blocos).lower()
    assert "revolu" in conteudo_total
    assert "carv" in conteudo_total or "vapor" in conteudo_total


def test_recuperar_contexto_tfidf_real() -> None:
    blocos = carregar_base_textual(str(REPO_ROOT / "docs" / "sintese_historica_impactos.md"))
    top2 = recuperar_contexto("litio cobalto economia circular quarta revolucao", blocos, top_k=2)
    assert len(top2) == 2
    assert any("litio" in b.lower() or "lítio" in b.lower() or "4a" in b.lower() or "quarta" in b.lower() for b in top2)
    assert recuperar_contexto("qualquer consulta", blocos, top_k=0) == []
    assert recuperar_contexto("qualquer consulta", [], top_k=2) == []


def test_avaliar_recuperacao_metricas_reais() -> None:
    blocos = carregar_base_textual(str(REPO_ROOT / "docs" / "sintese_historica_impactos.md"))
    metricas = avaliar_recuperacao(blocos=blocos, top_k=2)
    assert set(metricas.keys()) == {"precision_at_k", "recall_at_k", "mrr", "latency_ms"}
    assert 0.0 <= metricas["precision_at_k"] <= 1.0
    assert 0.0 <= metricas["recall_at_k"] <= 1.0
    assert 0.0 <= metricas["mrr"] <= 1.0
    assert metricas["latency_ms"] >= 0.0


@pytest.mark.parametrize("id_revolucao", [1, 2, 3, 4])
def test_consultar_tabelas_relacionais_real(id_revolucao: int) -> None:
    resultado = consultar_tabelas_relacionais(id_revolucao)
    assert "recursos" in resultado and "mitigacoes" in resultado
    assert len(resultado["recursos"]) >= 1
    assert len(resultado["mitigacoes"]) >= 1
    assert all(r["ID_Revolucao"] == id_revolucao for r in resultado["recursos"])
    assert all(m["ID_Revolucao"] == id_revolucao for m in resultado["mitigacoes"])


# --- Testes de KNN e Clusterizacao (src/knn_clustering.py) ---


def test_analisar_vizinhos_knn_macro_n4() -> None:
    df = carregar_dados(str(REPO_ROOT / "data" / "matriz_comparativa_knn.csv"))
    assert len(df) == 4
    for col in COLUNAS_NUMERICAS:
        assert col in df.columns

    vizinhos = analisar_vizinhos_knn(df)
    assert len(vizinhos) == 4
    assert list(vizinhos.columns) == ["Revolucao", "Vizinho_Mais_Proximo", "Distancia_Euclidiana"]
    assert (vizinhos["Distancia_Euclidiana"] > 0).all()
    assert (vizinhos["Revolucao"] != vizinhos["Vizinho_Mais_Proximo"]).all()


def test_avaliar_clusterizacao_granular_n20() -> None:
    df_granular = carregar_dados(str(REPO_ROOT / "data" / "matriz_granular_knn.csv"))
    assert len(df_granular) == 20

    metricas = avaliar_clusterizacao_granular(df_granular, n_clusters=4, random_state=42)
    assert metricas["n_samples"] == 20
    assert metricas["n_clusters"] == 4
    assert -1.0 <= metricas["silhouette_score"] <= 1.0
    assert metricas["davies_bouldin_score"] > 0.0
    assert metricas["inertia"] >= 0.0
    assert len(metricas["labels"]) == 20
    assert len(set(metricas["labels"])) == 4


def test_avaliar_clusterizacao_granular_valida_limites() -> None:
    df_macro = carregar_dados(str(REPO_ROOT / "data" / "matriz_comparativa_knn.csv"))
    with pytest.raises(ValueError):
        avaliar_clusterizacao_granular(df_macro, n_clusters=4)
    with pytest.raises(ValueError):
        avaliar_clusterizacao_granular(df_macro, n_clusters=1)


def test_gerar_matriz_calor_em_tmp_path(tmp_path: Path) -> None:
    df = carregar_dados(str(REPO_ROOT / "data" / "matriz_comparativa_knn.csv"))
    saida = tmp_path / "heatmap_teste.png"
    gerar_matriz_calor(df, saida=str(saida))
    assert saida.exists()
    assert saida.stat().st_size > 1000


# --- Integridade Relacional dos CSVs ---


def test_integridade_referencial_csvs() -> None:
    recursos = pd.read_csv(REPO_ROOT / "data" / "recursos_revolucoes.csv")
    mitigacoes = pd.read_csv(REPO_ROOT / "data" / "mitigacoes_tecnologias.csv")
    matriz_macro = pd.read_csv(REPO_ROOT / "data" / "matriz_comparativa_knn.csv")
    matriz_granular = pd.read_csv(REPO_ROOT / "data" / "matriz_granular_knn.csv")

    ids_esperados = {1, 2, 3, 4}
    assert set(recursos["ID_Revolucao"].astype(int)) == ids_esperados
    assert set(mitigacoes["ID_Revolucao"].astype(int)) == ids_esperados
    assert set(matriz_macro["ID_Revolucao"].astype(int)) == ids_esperados
    assert set(matriz_granular["ID_Revolucao"].astype(int)) == ids_esperados

    assert len(recursos) == 4
    assert len(matriz_macro) == 4
    assert len(matriz_granular) == 20


# --- Validacao Estrita do Grafo (graphify/graph.json) ---


def test_graph_json_rfc8259_e_integridade() -> None:
    graph_path = REPO_ROOT / "graphify" / "graph.json"
    raw = graph_path.read_text(encoding="utf-8")
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)

    assert {"metadata", "clusters", "nodes", "edges"}.issubset(data.keys())

    cluster_ids = {c["id"] for c in data["clusters"]}
    assert len(cluster_ids) == len(data["clusters"])

    node_ids: set[str] = set()
    for node in data["nodes"]:
        assert "id" in node and isinstance(node["id"], str)
        assert node["id"] not in node_ids, f"ID de no duplicado: {node['id']}"
        node_ids.add(node["id"])

        assert "cluster_id" in node, f"No {node['id']} sem cluster_id"
        assert node["cluster_id"] in cluster_ids, f"cluster_id invalido em {node['id']}: {node['cluster_id']}"

        if "path" in node:
            target = (REPO_ROOT / node["path"]).resolve()
            assert target.exists(), f"Caminho fisico inexistente em node {node['id']}: {node['path']}"

    for edge in data["edges"]:
        assert edge["source"] in node_ids, f"Source inexistente: {edge['source']}"
        assert edge["target"] in node_ids, f"Target inexistente: {edge['target']}"
