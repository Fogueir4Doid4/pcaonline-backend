# pcaOnline backend

O Worker HTTP entrega o resultado de uma PCA sintética 12 × 5 e os assets da demonstração. O núcleo Python reproduz a PCA centrada de pipeline vazio; a prova separada de SQLite executa jobs locais com autorização por proprietário fornecido por um chamador confiável.

## Instalação, testes e build

Use Node **24.22.3**, npm **11.6.2** e CPython **3.14.4**. Linux x86-64 é o ambiente ensaiado.

```bash
npm ci --no-audit --no-fund
python3.14 -m venv .venv
.venv/bin/python -m pip install -r science/requirements.lock
.venv/bin/python -m pip check
npm run check
npm test
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m unittest science.test_pca jobs.test_jobs -v
npm run build
```

`npm test` gera e valida `dist/worker.mjs` com o [OpenAPI v1](contracts/demo-v1.openapi.json). O build funciona com a fixture JSON já calculada. Gere a referência novamente para comparar a PCA e passe o caminho absoluto do módulo legado quando estiver no workspace conjunto.

```bash
.venv/bin/python -m science.demo
OPENBLAS_NUM_THREADS=1 PCAONLINE_LEGACY_CORE="$PWD/../pca/fluxo_pca.py" \
  .venv/bin/python -m unittest science.test_pca -v
.venv/bin/python -m science.benchmark
db="$(mktemp -d)/demo.sqlite"
.venv/bin/python -m jobs.demo "$db"
```

## Integração local e workflows

Com o frontend na pasta irmã e os dois repositórios com commits:

```bash
npm --prefix ../frontend run build
node infra/release.mjs pack ../frontend .release "$(git rev-parse HEAD)" "$(git -C ../frontend rev-parse HEAD)"
npm run dev
```

Abra `http://127.0.0.1:8787/`. Em outro terminal, da pasta backend, execute `node infra/smoke.mjs local http://127.0.0.1:8787 .release`. O empacotamento exige um destino novo. Para repetir todo o ensaio com destino temporário, execute `bash infra/rehearse.sh ../frontend`. O ensaio usa o HTTP de loopback e o dry-run dos três alvos. A [operação hospedada](infra/OPERACAO.md) descreve as proteções e procedimentos ainda dependentes de autorização e provisionamento.

## Diretórios

| Caminho | Responsabilidade |
|---|---|
| [api](api/) | Adaptador Worker e testes HTTP/contrato |
| [contracts](contracts/) | Fonte canônica do OpenAPI |
| [science](science/) | PCA v0, fixture sintética, testes e benchmarks |
| [authorization](authorization/) | Regra de proprietário da prova local |
| [persistence](persistence/) | SQLite, integridade de datasets/resultados e transições de job |
| [jobs](jobs/) | Orquestração e processo de ajuste local confiável |
| [infra](infra/) | Build, composição do kit, smoke e operação |
| [.github/workflows](.github/workflows/) | CI, staging manual e promoção manual |

O Worker publicado nesta linha de entrega seria somente uma demonstração sintética sem upload ou ajustes sob demanda. A prova local persistente tem contexto confiável e não oferece sessões web, APIs privadas nem isolamento entre contas externas.
