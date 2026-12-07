"""Persistência transacional para ensaios locais pequenos.

O chamador confiável fornece o ator. Não há autenticação HTTP/OIDC aqui.
SQLite e JSON são deliberadamente restritos à prova; não substituem PostgreSQL/S3.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from uuid import uuid4
from authorization.local import require_owner, Unavailable
from science.pca import matrix


class Conflict(ValueError):
    pass


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


class Repository:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript('''
              CREATE TABLE IF NOT EXISTS projects(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS datasets(
                id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
                payload TEXT NOT NULL, hash TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS runs(
                id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
                dataset TEXT NOT NULL REFERENCES datasets(id), config TEXT NOT NULL,
                request_hash TEXT NOT NULL, idem TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('queued','running','succeeded','failed','cancelled')),
                attempt TEXT, lease REAL, result TEXT, result_hash TEXT, error TEXT,
                UNIQUE(project, idem));
            ''')

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def access(db, actor, project):
        row = db.execute('SELECT owner FROM projects WHERE id=?', (project,)).fetchone()
        require_owner(actor, row['owner'] if row else None)

    def create_project(self, actor, name):
        if not isinstance(actor, str) or not actor.strip():
            raise ValueError('Ator obrigatório.')
        identifier = str(uuid4())
        with self.connection() as db:
            db.execute('INSERT INTO projects VALUES (?,?,?)', (identifier, actor, name))
        return identifier

    def create_dataset(self, actor, project, values, names=None, feature_ids=None):
        # Autorizar antes de inspecionar o conteúdo.
        with self.connection() as db:
            self.access(db, actor, project)
            x = matrix(values)
            n, p = x.shape
            names = list(names) if names is not None else [f'Amostra {i+1}' for i in range(n)]
            features = list(feature_ids) if feature_ids is not None else [str(uuid4()) for _ in range(p)]
            if len(names) != n or len(features) != p or len(set(features)) != p:
                raise ValueError('Metadados desalinhados ou IDs de variáveis repetidos.')
            if not all(isinstance(v, str) and v for v in names + features):
                raise ValueError('Nomes e IDs devem ser textos não vazios.')
            payload = dict(schema_version=1, x=x.tolist(), sample_ids=[str(uuid4()) for _ in range(n)],
                           sample_names=names, feature_ids=features,
                           variable_positions=list(range(1, p+1)), physical_axis=None,
                           provenance={'source': 'matriz fornecida à prova local'})
            identifier = str(uuid4())
            db.execute('INSERT INTO datasets VALUES (?,?,?,?)',
                       (identifier, project, encode(payload), digest(payload)))
        return identifier

    def dataset(self, actor, project, dataset):
        with self.connection() as db:
            self.access(db, actor, project)
            row = db.execute('SELECT * FROM datasets WHERE id=? AND project=?', (dataset, project)).fetchone()
            if row is None:
                raise Unavailable('Recurso indisponível.')
            payload = json.loads(row['payload'])
            if digest(payload) != row['hash']:
                raise ValueError('Falha de integridade do dataset.')
            return payload

    def submit(self, actor, project, dataset, components, key):
        if type(components) is not int or components < 1 or not isinstance(key, str) or not key:
            raise ValueError('Componentes e chave idempotente obrigatórios.')
        with self.connection() as db:
            self.access(db, actor, project)
            if not db.execute('SELECT id FROM datasets WHERE id=? AND project=?', (dataset, project)).fetchone():
                raise Unavailable('Recurso indisponível.')
            config = dict(components=components, pipeline=[], internal_centering=True)
            request_hash = digest(dict(dataset=dataset, config=config))
            identifier = str(uuid4())
            db.execute('''INSERT INTO runs(id,project,dataset,config,request_hash,idem,status)
                          VALUES (?,?,?,?,?,?,'queued') ON CONFLICT(project,idem) DO NOTHING''',
                       (identifier, project, dataset, encode(config), request_hash, key))
            row = db.execute('SELECT id,request_hash FROM runs WHERE project=? AND idem=?', (project, key)).fetchone()
            if row['request_hash'] != request_hash:
                raise Conflict('Chave idempotente já usada com outra configuração.')
            return row['id']

    def run(self, actor, project, run):
        with self.connection() as db:
            self.access(db, actor, project)
            row = db.execute('SELECT * FROM runs WHERE id=? AND project=?', (run, project)).fetchone()
            if row is None:
                raise Unavailable('Recurso indisponível.')
            return dict(id=row['id'], status=row['status'], dataset=row['dataset'],
                        config=json.loads(row['config']), error=row['error'])

    def result(self, actor, project, run):
        with self.connection() as db:
            self.access(db, actor, project)
            row = db.execute("SELECT result,result_hash FROM runs WHERE id=? AND project=? AND status='succeeded'",
                             (run, project)).fetchone()
            if row is None:
                raise Unavailable('Resultado indisponível.')
            result = json.loads(row['result'])
            if digest(result) != row['result_hash']:
                raise ValueError('Falha de integridade do resultado.')
            return result

    def cancel(self, actor, project, run):
        with self.connection() as db:
            self.access(db, actor, project)
            row = db.execute('SELECT status FROM runs WHERE id=? AND project=?', (run, project)).fetchone()
            if row is None:
                raise Unavailable('Recurso indisponível.')
            if row['status'] in ('queued', 'running'):
                db.execute("UPDATE runs SET status='cancelled',attempt=NULL,lease=NULL WHERE id=?", (run,))
        return self.run(actor, project, run)

    def claim(self, *, now=None, lease_seconds=60):
        """Entrada exclusiva do worker confiável; não expor como operação do usuário."""
        now = time.time() if now is None else now
        if lease_seconds <= 0:
            raise ValueError('Lease deve ser positivo.')
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("""SELECT * FROM runs WHERE status='queued' OR
                                (status='running' AND lease<=?) ORDER BY rowid LIMIT 1""", (now,)).fetchone()
            if row is None:
                return None
            token = str(uuid4())
            db.execute("UPDATE runs SET status='running',attempt=?,lease=? WHERE id=?",
                       (token, now+lease_seconds, row['id']))
            return dict(id=row['id'], attempt=token, project=row['project'], dataset=row['dataset'],
                        config=json.loads(row['config']))

    def complete(self, claim, result=None, error=None, *, now=None):
        now = time.time() if now is None else now
        with self.connection() as db:
            row = db.execute("""UPDATE runs SET status=?, result=?,result_hash=?,error=?,lease=NULL
                                WHERE id=? AND attempt=? AND status='running' AND lease>?""",
                             ('failed' if error else 'succeeded', encode(result) if result else None,
                              digest(result) if result else None, error, claim['id'], claim['attempt'], now))
            return row.rowcount == 1

    def job_dataset(self, claim):
        """Carrega a matriz da tentativa para o worker local confiável."""
        with self.connection() as db:
            row = db.execute('SELECT owner FROM projects WHERE id=?', (claim['project'],)).fetchone()
        if row is None:
            raise Unavailable('Recurso indisponível.')
        return self.dataset(row['owner'], claim['project'], claim['dataset'])
