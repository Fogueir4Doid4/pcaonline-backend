# pcaOnline backend

O Worker HTTP entrega o resultado de uma PCA sintética 12 × 5 e os assets da demonstração e do Guia de PCA trilíngue. O núcleo Python reproduz a PCA centrada de pipeline vazio; a prova separada de SQLite executa jobs locais com autorização por proprietário fornecido por um chamador confiável.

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

Com o frontend na pasta irmã, execute `npm run dev` a partir do backend para abrir [a demonstração e o Guia de PCA](http://127.0.0.1:8788/). O comando monta um kit temporário com os dois builds atuais, incluindo mudanças locais ainda sem commit. Reinicie após editar. Em um checkout conjunto, use `bash iniciar_pcaonline.sh --demonstracao` na raiz para o mesmo efeito.

Para conferir o kit de uma release, use `npm run dev -- --kit CAMINHO_DO_KIT` no checkout de backend correspondente. O smoke HTTP usa essa opção para executar o kit com a configuração de produção em workerd local e confere o SHA-256 dos assets servidos e a resposta da API. `--porta` seleciona outra porta de loopback. Execute `bash infra/rehearse.sh ../frontend` para ensaiar os três alvos de release. Veja a [operação hospedada](infra/OPERACAO.md).

## Diretórios

| Caminho | Responsabilidade |
|---|---|
| [api](api/) | Adaptador Worker e testes HTTP/contrato |
| [contracts](contracts/) | Fonte canônica do OpenAPI |
| [science](science/) | PCA v0, fixture sintética, testes e benchmarks |
| [authorization](authorization/) | Regra de proprietário da prova local |
| [persistence](persistence/) | SQLite, integridade de datasets/resultados e transições de job |
| [jobs](jobs/) | Orquestração e processo de ajuste local confiável |
| [infra](infra/) | Build, composição do kit, prévia, smoke e operação |
| [.github/workflows](.github/workflows/) | CI, staging manual e promoção manual |

O Worker publicado nesta linha de entrega seria somente uma demonstração sintética sem upload ou ajustes sob demanda. A prova local persistente tem contexto confiável e não oferece sessões web, APIs privadas nem isolamento entre contas externas.

O ensaio hospedado da demonstração requer staging protegido por Cloudflare Access. O workflow público fica bloqueado até a bancada funcional ser validada em staging. A [operação](infra/OPERACAO.md) define credenciais e verificações do ensaio.
