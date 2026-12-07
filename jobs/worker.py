"""Executa um trabalho persistido em processo local separado e confiável."""
import argparse

from authorization.local import Unavailable
from persistence.sqlite import Repository, digest
from science.pca import fit


def work_once(repository):
    claim = repository.claim()
    if claim is None:
        return False
    try:
        data = repository.job_dataset(claim)
        model = fit(data["x"], claim["config"]["components"], data["feature_ids"])
        result = {
            "model": model,
            "sample_ids": data["sample_ids"],
            "dataset_id": claim["dataset"],
            "run_id": claim["id"],
            "config_hash": digest(claim["config"]),
        }
    except (Unavailable, ValueError):
        repository.complete(claim, error="Entrada inviável para PCA; confira matriz, rank e componentes.")
    else:
        repository.complete(claim, result=result)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    args = parser.parse_args()
    print("Trabalho processado." if work_once(Repository(args.database)) else "Fila vazia.")


if __name__ == "__main__":
    main()
