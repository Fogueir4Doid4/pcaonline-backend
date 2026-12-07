"""PCA exata v0: pipeline vazio e centragem interna explícita."""
import numpy as np

VERSION = 'pca-exata-v0'
MAX_CELLS = 100_000  # Limite da prova, inclusive antes de converter para ndarray.


def matrix(values, min_samples=2):
    if not isinstance(values, (list, tuple, np.ndarray)) or len(values) < min_samples:
        raise ValueError(f'São necessárias pelo menos {min_samples} amostras.')
    width = len(values[0])
    if width < 1 or len(values) * width > MAX_CELLS:
        raise ValueError('Matriz vazia ou acima de 100.000 células desta prova local.')
    if any(len(row) != width for row in values):
        raise ValueError('Todas as amostras devem ter as mesmas variáveis.')
    x = np.array(values, dtype=np.float64, copy=True)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError('A matriz deve ser 2D, numérica e finita.')
    return x


def fit(values, components, feature_ids):
    x = matrix(values)
    if type(components) is not int or not 1 <= components <= min(x.shape[0]-1, x.shape[1]):
        raise ValueError('Número de componentes inválido.')
    if len(feature_ids) != x.shape[1] or len(set(feature_ids)) != len(feature_ids):
        raise ValueError('IDs de variáveis inválidos.')
    mean = x.mean(axis=0)
    centered = x - mean
    if not np.isfinite(centered).all():
        raise ValueError('Escala numérica excede a capacidade desta PCA.')
    _, singular, vt = np.linalg.svd(centered, full_matrices=False)
    if singular[0] == 0:
        raise ValueError('Não há variação entre as amostras.')
    tolerance = singular[0] * max(x.shape) * np.finfo(float).eps
    rank = int(np.sum(singular > tolerance))
    if components > rank:
        raise ValueError(f'O número de componentes excede o rank numérico ({rank}).')
    loadings = vt[:components].T
    scores = centered @ loadings
    residual = centered - scores @ loadings.T
    eigenvalues = singular[:components]**2/(len(x)-1)
    energy = (singular/singular[0])**2
    if not np.isfinite(eigenvalues).all() or not np.isfinite(residual**2).all():
        raise ValueError('Escala numérica excede a capacidade desta PCA.')
    return dict(schema_version=1, algorithm=VERSION, dtype='float64', pipeline=[],
                internal_centering=True, feature_ids=list(feature_ids), mean=mean.tolist(),
                loadings=loadings.tolist(), eigenvalues=eigenvalues.tolist(),
                explained_variance=(energy[:components]/np.sum(energy)).tolist(),
                scores=scores.tolist(), q=np.sum(residual**2, axis=1).tolist(), rank=rank)


def project(values, model, feature_ids):
    x = matrix(values, min_samples=1)
    if model['schema_version'] != 1 or model['algorithm'] != VERSION:
        raise ValueError('Versão de modelo incompatível.')
    if list(feature_ids) != model['feature_ids'] or x.shape[1] != len(feature_ids):
        raise ValueError('Variáveis ou ordem incompatíveis; não há alinhamento automático.')
    centered = x - np.asarray(model['mean'])
    loadings = np.asarray(model['loadings'])
    scores = centered @ loadings
    residual = centered - scores @ loadings.T
    return dict(scores=scores.tolist(), q=np.sum(residual**2, axis=1).tolist())
