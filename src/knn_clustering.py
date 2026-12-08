import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import NearestNeighbors


def carregar_dados(caminho_matriz: str = "data/matriz_comparativa_knn.csv") -> pd.DataFrame:
    return pd.read_csv(caminho_matriz)


def analisar_vizinhos_knn(df: pd.DataFrame, n_neighbors: int = 2) -> pd.DataFrame:
    colunas_numericas = [
        "Indice_Extracao_Mineral",
        "Intensidade_Energetica_Relativa",
        "Emissao_Per_Capita_Relativa",
        "Indice_Mitigacao_Aplicada",
    ]
    scaler = StandardScaler()
    x_norm = scaler.fit_transform(df[colunas_numericas])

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


def gerar_matriz_calor(df: pd.DataFrame, saida: str = "matriz_comparativa_heatmap.png") -> None:
    colunas = [
        "Indice_Extracao_Mineral",
        "Intensidade_Energetica_Relativa",
        "Emissao_Per_Capita_Relativa",
        "Indice_Mitigacao_Aplicada",
    ]
    matriz = df.set_index("Revolucao")[colunas]

    plt.figure(figsize=(10, 5))
    sns.heatmap(matriz, annot=True, cmap="YlOrRd", fmt="d", linewidths=0.5)
    plt.title("Matriz Comparativa das Revolucoes Industriais (Recursos vs. Mitigacao)")
    plt.tight_layout()
    plt.savefig(saida, dpi=150)
    plt.close()


if __name__ == "__main__":
    df_matriz = carregar_dados()
    print("=== Similaridade KNN entre Revolucoes ===")
    print(analisar_vizinhos_knn(df_matriz).to_string(index=False))
    gerar_matriz_calor(df_matriz)
