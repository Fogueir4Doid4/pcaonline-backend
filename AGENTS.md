# Agentes no backend pcaOnline

Quando este checkout está em `Plataforma_Quimiometrica`, as regras comuns e científicas ficam no AGENTS.md do workspace. Em checkout isolado, use o [README](README.md) para escopo e comandos.

- [API](api/), [núcleo](science/), [autorização](authorization/), [persistência](persistence/) e [jobs](jobs/) têm responsabilidades distintas. A prova online inclui somente a demonstração sintética pública de leitura.
- O [OpenAPI](contracts/demo-v1.openapi.json) é a fonte canônica. Gere um snapshot no frontend e rode compatibilidade ponta a ponta antes de uma release.
- Rode `npm run check`, `npm test` e `.venv/bin/python -m unittest science.test_pca jobs.test_jobs -v`. Para mudanças de integração ou deploy, execute `bash infra/rehearse.sh ../frontend`.
- Atualize README, AGENTS e backlog do workspace afetados por mudança de caminho, comando, contrato, responsabilidade ou deploy. Decisões arquiteturais entram em ADR.
