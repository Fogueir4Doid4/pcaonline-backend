import concurrent.futures
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from authorization.local import Unavailable
from jobs.worker import work_once
from persistence.sqlite import Conflict, Repository
from science.pca import fit, project


ROOT = Path(__file__).resolve().parents[1]


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'study.sqlite'
        self.repo = Repository(self.path)
        self.a = self.repo.create_project('conta-a', 'Estudo A')
        self.b = self.repo.create_project('conta-b', 'Estudo B')
        self.x = np.random.default_rng(42).normal(size=(24, 9)) + np.arange(9)*10
        self.data = self.repo.create_dataset('conta-a', self.a, self.x, names=['duplicado']*24)

    def test_subespaco_autovalores_iguais(self):
        x = np.vstack([np.eye(4), -np.eye(4)])
        model = fit(x, 4, ['a','b','c','d'])
        np.testing.assert_allclose(np.asarray(model['loadings'])@np.asarray(model['loadings']).T, np.eye(4), atol=1e-14)

    def test_projecao_sem_refit(self):
        ids = list(map(str, range(9)))
        model = fit(self.x, 3, ids)
        mean = model['mean'].copy()
        values = self.x[:1] + 100
        result = project(values, model, ids)
        np.testing.assert_allclose(result['scores'], (values-np.array(mean))@np.array(model['loadings']))
        self.assertEqual(model['mean'], mean)
        with self.assertRaises(ValueError): project(values, model, ids[::-1])

    def test_fila_e_resultado_sobrevivem_a_outro_processo(self):
        run = self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        subprocess.run([sys.executable, '-m', 'jobs.worker', str(self.path)],
                       cwd=ROOT, check=True, capture_output=True)
        reopened = Repository(self.path)
        self.assertEqual(reopened.run('conta-a', self.a, run)['status'], 'succeeded')
        result = reopened.result('conta-a', self.a, run)
        self.assertEqual(result['dataset_id'], self.data)
        self.assertEqual(len(result['model']['scores']), 24)

    def test_acesso_cruzado_e_vinculo_dataset(self):
        run = self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        work_once(self.repo)
        for action in [lambda:self.repo.dataset('conta-b', self.a, self.data),
                       lambda:self.repo.run('conta-b', self.a, run),
                       lambda:self.repo.result('conta-b', self.a, run),
                       lambda:self.repo.cancel('conta-b', self.a, run),
                       lambda:self.repo.submit('conta-b', self.b, self.data, 2, 'cruzado'),
                       lambda:self.repo.result('conta-b', self.b, run),
                       lambda:self.repo.create_dataset('conta-b', self.a, self.x)]:
            with self.assertRaises(Unavailable): action()

    def test_idempotencia_e_revisoes(self):
        first = self.repo.submit('conta-a', self.a, self.data, 2, 'repetir')
        self.assertEqual(first, self.repo.submit('conta-a', self.a, self.data, 2, 'repetir'))
        with self.assertRaises(Conflict):self.repo.submit('conta-a', self.a, self.data, 3, 'repetir')
        second = self.repo.submit('conta-a', self.a, self.data, 3, 'novo')
        work_once(self.repo)
        work_once(self.repo)
        self.assertEqual(self.repo.run('conta-a', self.a, first)['config']['components'], 2)
        self.assertEqual(self.repo.run('conta-a', self.a, second)['config']['components'], 3)
        data = self.repo.dataset('conta-a', self.a, self.data)
        self.assertEqual(len(set(data['sample_ids'])), 24)
        self.assertEqual(data['sample_names'], ['duplicado']*24)

    def test_lease_expirado_impede_publicacao_antiga(self):
        self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        old = self.repo.claim(now=100, lease_seconds=10)
        self.assertIsNone(self.repo.claim(now=105))
        current = Repository(self.path).claim(now=111, lease_seconds=10)
        self.assertNotEqual(old['attempt'], current['attempt'])
        self.assertFalse(self.repo.complete(old, result={'old':True}, now=112))
        self.assertTrue(self.repo.complete(current, result={'current':True}, now=112))

    def test_claim_atomico(self):
        self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            claims=list(pool.map(lambda _:Repository(self.path).claim(), range(2)))
        self.assertEqual(sum(c is not None for c in claims), 1)

    def test_cancelamento_vence_publicacao(self):
        run = self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        claim = self.repo.claim()
        self.repo.cancel('conta-a', self.a, run)
        self.assertFalse(self.repo.complete(claim, result={'value':1}))
        with self.assertRaises(Unavailable): self.repo.result('conta-a', self.a, run)

    def test_sucesso_vence_cancelamento(self):
        run = self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        work_once(self.repo)
        self.assertEqual(self.repo.cancel('conta-a', self.a, run)['status'], 'succeeded')

    def test_entrada_invalida_sem_resultado_falso(self):
        data = self.repo.create_dataset('conta-a', self.a, np.ones((4,3)))
        run = self.repo.submit('conta-a', self.a, data, 2, 'constante')
        work_once(self.repo)
        self.assertEqual(self.repo.run('conta-a', self.a, run)['status'], 'failed')
        with self.assertRaises(Unavailable):self.repo.result('conta-a', self.a, run)
        for x in [[[1,2],[3]], [[1,float('nan')],[2,3]], [[1]*1001]*101]:
            with self.assertRaises(ValueError):self.repo.create_dataset('conta-a', self.a, x)

    def test_rank_e_componentes_invalidos(self):
        for components in [True, 1.5, 0, 10]:
            with self.assertRaises(ValueError):fit(self.x, components, list(map(str,range(9))))
        rank_one = np.array([[1,2,3],[2,4,6],[3,6,9.]])
        with self.assertRaisesRegex(ValueError, 'rank'):fit(rank_one, 2, ['a','b','c'])

    def test_integridade_de_artefato(self):
        run = self.repo.submit('conta-a', self.a, self.data, 3, 'primeiro')
        work_once(self.repo)
        with self.repo.connection() as db:
            db.execute('UPDATE runs SET result=? WHERE id=?', ('{}',run))
        with self.assertRaisesRegex(ValueError, 'integridade'): self.repo.result('conta-a', self.a, run)


if __name__ == '__main__':
    unittest.main()
