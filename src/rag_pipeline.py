from pathlib import Path
import pandas as pd


def carregar_base_textual(caminho_docs: str = "docs/sintese_historica_impactos.md") -> list[str]:
    texto = Path(caminho_docs).read_text(encoding="utf-8")
    blocos = [b.strip() for b in texto.split("\n## ") if b.strip()]
    return blocos


def recuperar_contexto(pergunta: str, blocos: list[str], top_k: int = 2) -> list[str]:
    termos = set(pergunta.lower().split())
    ranqueados = sorted(
        blocos,
        key=lambda bloco: sum(1 for t in termos if t in bloco.lower()),
        reverse=True,
    )
    return ranqueados[:top_k]


def consultar_tabelas_relacionais(id_revolucao: int) -> dict:
    recursos = pd.read_csv("data/recursos_revolucoes.csv")
    mitigacoes = pd.read_csv("data/mitigacoes_tecnologias.csv")

    rec = recursos[recursos["ID_Revolucao"] == id_revolucao].to_dict(orient="records")
    mit = mitigacoes[mitigacoes["ID_Revolucao"] == id_revolucao].to_dict(orient="records")
    return {"recursos": rec, "mitigacoes": mit}


if __name__ == "__main__":
    blocos_rag = carregar_base_textual()
    consulta = "litio cobalto economia circular quarta revolucao"
    trechos = recuperar_contexto(consulta, blocos_rag)
    print("=== Trechos Recuperados (RAG) ===")
    for idx, trecho in enumerate(trechos, start=1):
        print(f"\n[{idx}] {trecho[:300]}...")
    print("\n=== Dados Relacionais (ID 4) ===")
    print(consultar_tabelas_relacionais(4))
