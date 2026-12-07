"""Gera o relatório demonstrativo, sem HTTP nem leitura de entrada externa."""
import json

import numpy as np

from .pca import fit


def report():
    # Sequência sintética v1, sem RNG nem dependência de dados instrumentais.
    t = np.arange(12, dtype=float)
    x = np.column_stack((t % 5, t // 3, (t * 3) % 7, (t * t) % 11, t % 2))
    result = fit(x, 2, [f"V{i + 1}" for i in range(x.shape[1])])
    # Orientação estável para exibição quando o sinal da base SVD inverter.
    loadings = np.asarray(result["loadings"])
    signs = np.sign(loadings[np.argmax(np.abs(loadings), axis=0), np.arange(2)])
    scores = np.asarray(result["scores"]) * signs
    return {
        "dataset": {"id": "bancada-v1", "synthetic": True, "rows": len(x), "columns": x.shape[1]},
        "algorithm": result["algorithm"],
        "internalCentering": result["internal_centering"],
        "rank": result["rank"],
        "variance": [round(value, 12) for value in result["explained_variance"]],
        "samples": [
            {"id": f"S{i:02}", "scores": row.round(12).tolist(), "q": round(q, 12)}
            for i, (row, q) in enumerate(zip(scores, result["q"], strict=True), 1)
        ],
    }


if __name__ == "__main__":
    print(json.dumps(report(), allow_nan=False, indent=2, ensure_ascii=False))
