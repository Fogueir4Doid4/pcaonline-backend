"""Demonstração sintética: persistir, executar em outro processo e reabrir."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from authorization.local import Unavailable
from persistence.sqlite import Repository
from science.pca import project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', help='Banco local exclusivo para o ensaio.')
    args = parser.parse_args()
    path = Path(args.database).resolve()
    repo = Repository(path)
    owner = 'identidade-sintetica-a'
    project_id = repo.create_project(owner, 'PCA sintética persistente')
    rng = np.random.default_rng(20261116)
    x = rng.normal(size=(40, 3)) @ rng.normal(size=(3, 30)) + rng.normal(scale=.02, size=(40,30))
    dataset_id = repo.create_dataset(owner, project_id, x)
    run_id = repo.submit(owner, project_id, dataset_id, 3, 'pca-inicial')
    subprocess.run([sys.executable, '-m', 'jobs.worker', str(path)], check=True)
    reopened = Repository(path)
    result = reopened.result(owner, project_id, run_id)
    data = reopened.dataset(owner, project_id, dataset_id)
    projection = project(x[:1], result['model'], data['feature_ids'])
    denied = False
    try:
        reopened.result('identidade-sintetica-b', project_id, run_id)
    except Unavailable:
        denied = True
    print(json.dumps(dict(project_id=project_id, dataset_id=dataset_id, run_id=run_id,
                          status=reopened.run(owner, project_id, run_id)['status'],
                          samples=40, variables=30, components=3,
                          explained_variance_sum=sum(result['model']['explained_variance']),
                          projection_shape=[len(projection['scores']),len(projection['scores'][0])],
                          other_identity_denied=denied,
                          scope='prova local; identidade fornecida pelo chamador confiável'),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
