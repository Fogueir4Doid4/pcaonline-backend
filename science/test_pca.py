import importlib.util
import json
import os
from pathlib import Path
import unittest

import numpy as np
from sklearn.decomposition import PCA

from .demo import report
from .pca import fit, project


class TestPCA(unittest.TestCase):
    def test_demo_reproduces_scientific_fixture(self):
        fixture = Path(__file__).parent / "fixtures" / "bancada-v1.json"
        expected = json.loads(fixture.read_text())
        actual = report()
        for field in ("dataset", "algorithm", "internalCentering", "rank"):
            self.assertEqual(actual[field], expected[field])
        np.testing.assert_allclose(actual["variance"], expected["variance"], rtol=1e-10, atol=1e-12)
        for row, ref in zip(actual["samples"], expected["samples"], strict=True):
            self.assertEqual(row["id"], ref["id"])
            np.testing.assert_allclose(row["scores"], ref["scores"], rtol=1e-10, atol=1e-12)
            np.testing.assert_allclose(row["q"], ref["q"], rtol=1e-10, atol=1e-12)

    def test_centered_svd_parity(self):
        for rows, columns, pcs in [(12, 5, 2), (40, 30, 3), (30, 80, 3), (175, 401, 5)]:
            with self.subTest(shape=(rows, columns)):
                x = np.random.default_rng(22).normal(size=(rows, columns)) + 3
                ids = list(range(columns))
                result = fit(x, pcs, ids)
                legacy = os.getenv("PCAONLINE_LEGACY_CORE")
                if legacy:
                    module = importlib.util.spec_from_file_location("legacy", legacy)
                    source = importlib.util.module_from_spec(module)
                    module.loader.exec_module(source)
                    reference, _ = source.ajustar_pca(x, pcs)
                else:
                    # Mesmo solver e configuração de fluxo_pca.ajustar_pca.
                    reference = PCA(n_components=pcs, svd_solver="full").fit(x)
                loadings = np.asarray(result["loadings"])
                np.testing.assert_allclose(loadings @ loadings.T, reference.components_.T @ reference.components_,
                                           rtol=1e-9, atol=1e-11)
                scores = np.asarray(result["scores"])
                reconstructed = scores @ loadings.T + result["mean"]
                np.testing.assert_allclose(reconstructed, reference.inverse_transform(reference.transform(x)),
                                           rtol=1e-9, atol=1e-11)
                np.testing.assert_allclose(result["explained_variance"], reference.explained_variance_ratio_,
                                           rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(result["q"], np.sum((x - reconstructed)**2, axis=1),
                                           rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(project(x, result, ids)["scores"], scores, rtol=1e-10, atol=1e-12)

    def test_limits_and_invalid_input(self):
        for x in (np.zeros((100, 1001)), [[1, 2], [3]], [[1, np.nan], [1, 2]], [[1, 2], [1, 2]]):
            with self.assertRaises(ValueError):
                fit(x, 1, ["v1", "v2"])
