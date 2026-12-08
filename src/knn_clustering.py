from typing import Any
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

COLUNAS_NUMERICAS = [
    "Indice_Extracao_Mineral",
    "Intensidade_Energetica_Relativa",
    "Emissao_Per_Capita_Relativa",
    "Indice_Mitigacao_Aplicada",
]


def carregar_dados(caminho_matriz: str = "data/matriz_comparativa_knn.csv") -> pd.DataFrame:
    """Carrega a matriz de indicadores a partir de um arquivo CSV."""
    return pd.read_csv(caminho_matriz)


def analisar_vizinhos_knn(df: pd.DataFrame, n_neighbors: int = 2) -> pd.DataFrame:
    """Calcula o vizinho mais proximo via KNN Euclidiano normalizado.

    Nota sobre a limitacao amostral (N=4):
    A matriz agregada (`data/matriz_comparativa_knn.csv`) possui apenas N=4
    linhas (uma por Revolucao Industrial). Esse tamanho amostral serve apenas
    para comparacao ilustrativa de vizinhanca, nao sendo adequado para metricas
    de validacao de clusterizacao (como Silhouette ou Davies-Bouldin), que
    exigem uma amostra granular maior (2 <= k <= N - 1). Para avaliacao
    estatistica de clusters, utilize `avaliar_clusterizacao_granular`.
    """
    scaler = StandardScaler()
    x_norm = scaler.fit_transform(df[COLUNAS_NUMERICAS])

    knn = NearestNeighbors(n_neighbors=n_neighbors, metric="euclidean")
    knn.fit(x_norm)
    distancias, indices = knn.kneighbors(x_norm)

    resultados = []
    for i, row in df.iterrows():
        vizinho_idx = indices[i][1]
        resultados.append({
            "Revolucao": row["Revolucao"],
            "Vizinho_Mais_Proximo": df.loc[vizinho_idx, "Revolucao"],
            "Distancia_Euclidiana": round(float(distancias[i][1]), 4),
        })
    return pd.DataFrame(resultados)


def avaliar_clusterizacao_granular(
    df_granular: pd.DataFrame,
    n_clusters: int = 4,
    random_state: int = 42,
) -> dict[str, Any]:
    """Executa KMeans na matriz granular e calcula Silhouette, Davies-Bouldin e inertia."""
    n_samples = len(df_granular)
    if not (2 <= n_clusters <= n_samples - 1):
        raise ValueError(
            f"n_clusters ({n_clusters}) deve satisfazer 2 <= n_clusters <= N - 1 (N={n_samples})."
        )

    scaler = StandardScaler()
    x_norm = scaler.fit_transform(df_granular[COLUNAS_NUMERICAS])

    kmeans = KMeans(n_clusters=n_clusters, random_state=random_state, n_init="auto")
    labels = kmeans.fit_predict(x_norm)

    sil = silhouette_score(x_norm, labels)
    db = davies_bouldin_score(x_norm, labels)

    return {
        "n_samples": int(n_samples),
        "n_clusters": int(n_clusters),
        "silhouette_score": round(float(sil), 4),
        "davies_bouldin_score": round(float(db), 4),
        "inertia": round(float(kmeans.inertia_), 4),
        "labels": [int(label) for label in labels],
    }


def gerar_matriz_calor(df: pd.DataFrame, saida: str = "matriz_comparativa_heatmap.png") -> None:
    """Gera e salva um mapa de calor dos indicadores por Revolucao Industrial."""
    matriz = df.set_index("Revolucao")[COLUNAS_NUMERICAS]

    plt.figure(figsize=(10, 5))
    sns.heatmap(matriz, annot=True, cmap="YlOrRd", fmt="d", linewidths=0.5)
    plt.title("Matriz Comparativa das Revolucoes Industriais (Recursos vs. Mitigacao)")
    plt.tight_layout()
    plt.savefig(saida, dpi=150)
    plt.close()


if __name__ == "__main__":
    df_matriz = carregar_dados()
    print("=== Similaridade KNN entre Revolucoes (N=4) ===")
    print(analisar_vizinhos_knn(df_matriz).to_string(index=False))

    df_granular = carregar_dados("data/matriz_granular_knn.csv")
    print("\n=== Avaliacao de Clusterizacao Granular (N=20) ===")
    metricas = avaliar_clusterizacao_granular(df_granular, n_clusters=4)
    print({k: v for k, v in metricas.items() if k != "labels"})

    gerar_matriz_calor(df_matriz)
