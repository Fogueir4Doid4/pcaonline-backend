# Operação da demonstração pcaOnline

O kit atual é elegível para ensaio de infraestrutura em staging restrito. O workflow de produção está bloqueado até haver uma versão hospedada que reproduza o laboratório funcional, com evidências de paridade e isolamento. Mantenha `pcaonline.app` fora deste ensaio.

## Ensaio sem conta

Use `npm run dev` no backend para abrir a demonstração dos builds atuais. Para inspecionar o candidato de staging, abra o artefato `staged-<tentativa>` pelo comando `npm run dev -- --kit CAMINHO_DO_KIT` no backend da revisão correspondente. Ele verifica o artefato e abre os mesmos arquivos com a configuração de produção no emulador local. Execute `bash infra/rehearse.sh ../frontend` com as dependências do [README](../README.md). Ele gera os dois builds, confirma referência de release em Git temporário, testa a recusa de um kit adulterado, executa Wrangler com `--dry-run` nos três alvos e verifica HTTP em workerd no loopback, com o estado do emulador fora do kit. A CI de PR roda sem segredos. O job de integração usa um checkout público de frontend por SHA quando as variáveis abaixo estiverem preenchidas. Os quatro YAML podem ser checados localmente com actionlint **1.7.12** a partir de cada repositório.

## Pré-condições da primeira implantação autorizada

1. Após autorização explícita, criar dois remotos contendo somente os repositórios de código revisados. O desenho de custo zero usa **GitHub Free, repositórios públicos de código e runners padrão**. O workspace com o acervo fica local. Se o código precisar ficar privado no GitHub Free, os ambientes e segredos protegidos ficam indisponíveis. Nesse cenário manter promoção hospedada desabilitada e decidir como operar aprovação e deploy antes de publicar. [Ambientes GitHub](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), [cobrança Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
2. Proteger `main`, exigir CI e revisão do PR, proteger criação/movimentação/remoção de tags `pcaonline-v*` e limitar edição de workflows. Configurar `PCAONLINE_FRONTEND_REPOSITORY` no backend com `owner/repo` e `PCAONLINE_FRONTEND_CI_SHA` com o SHA de frontend compatível da CI. Em mudança contratual coordenar a troca desse SHA com os dois PRs.
3. Criar o ambiente GitHub `staging`, restringir deploy a `main`, exigir revisor distinto e impedir autoaprovação. Manter `PCAONLINE_DEPLOY_ENABLED` desabilitada durante a preparação.
4. Conferir Workers Free e Zero Trust Free no painel Cloudflare. Deixar R2, builds integrados e recursos pagos desativados. Um administrador autorizado cria `pcaonline-staging` com uma página inicial sem dados, sem previews públicos ou bindings. Proteger o Worker inteiro em **Workers & Pages → pcaonline-staging → Access**, com uma política `Allow` restrita aos revisores. Em Zero Trust, criar um token de serviço de duração limitada e uma política `Service Auth` que aceite apenas esse token. Manter as permissões de gestão do Access fora do CI. [Proteção por Worker](https://developers.cloudflare.com/workers/configuration/cloudflare-access/) · [Tokens de serviço](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/).
5. No ambiente `staging`, definir `PCAONLINE_CLOUDFLARE_PLAN=free`, `CLOUDFLARE_ACCOUNT_ID` e `PCAONLINE_ENDPOINT` com a URL HTTPS exata `https://pcaonline-staging.<conta>.workers.dev`. Gravar os secrets `CLOUDFLARE_API_TOKEN` (Editor do Worker `pcaonline-staging`, sem DNS), `PCAONLINE_ACCESS_CLIENT_ID` e `PCAONLINE_ACCESS_CLIENT_SECRET` (token de serviço, sem poder de deploy). Se o escopo por Worker estiver indisponível, isolar staging em uma conta própria antes de usar Editor com escopo de produto. A variável do plano registra a conferência no painel. Ajustar `PCAONLINE_DEPLOY_ENABLED=true` quando o ensaio estiver autorizado. [Permissões Workers](https://developers.cloudflare.com/workers/authorization/workers/).

## Staging restrito

1. Mesclar os PRs revisados de backend e frontend. Define-se a versão de release com tag anotada `pcaonline-vMAJOR.MINOR.PATCH` no HEAD de `main` do backend. A tag é usada apenas após a CI verde. Se houver mudança no OpenAPI, revisar o backend primeiro, atualizar o snapshot/cliente no frontend, testar o par e liberar os dois builds juntos.
2. Acionar [Validar demonstração em staging restrito](../.github/workflows/staging.yml) manualmente em `main`, informando a tag e o SHA completo do frontend já em `main`. Após a aprovação do ambiente, o workflow valida o kit e, antes do deploy, exige que a raiz do Worker bloqueie o acesso anônimo e responda HTTP 200 com o token de serviço. Depois do deploy, repete a verificação anônima para a página inicial, o guia e a API. Com o token, confere a resposta da API e os hashes dos arquivos servidos. O cliente HTTP só envia credenciais à origem de staging e proíbe seguir redirecionamentos com elas.
3. Conferir o smoke, painel Workers Free, revisão exibida e ausência de erro na demo. Guardar tag, SHAs dos dois repositórios, ID e tentativa do run e versão do Worker. O artefato imutável `staged-<tentativa>` é publicado somente após o smoke e retido por 14 dias. Se staging precisar ser reexecutado, use a opção de repetir todos os jobs para gerar o candidato da nova tentativa.
4. Confirmar acesso com a conta de um revisor. O registro do ensaio comprova somente o caminho da demonstração sintética, dos dois commits até o Worker protegido. Em falha do teste de acesso após o deploy, desabilitar o endpoint e revisar a política antes de reexecutar.

## Produção funcional pendente

O [workflow de produção](../.github/workflows/production.yml) encerra na validação antes de acessar credenciais. O fluxo de referência para promoção por kit fica preservado. A retomada exige uma release funcional validada em staging, teste do domínio público, isolamento verificado e autorização explícita de publicação.

## Rollback de aplicação

Antes da promoção, registrar a versão saudável em produção e guardar o kit correspondente junto da revisão e da configuração verificadas. Em falha de publicação ou smoke, o operador aplica rollback explícito à versão saudável e repete o smoke com **o kit daquela versão**, usando ferramentas daquela revisão:

```bash
./node_modules/.bin/wrangler deployments list --config "$KIT_ANTERIOR/wrangler-production.json"
./node_modules/.bin/wrangler rollback "$VERSAO_SAUDAVEL" --config "$KIT_ANTERIOR/wrangler-production.json"
node infra/smoke.mjs production "$ENDPOINT_PRODUCAO" "$KIT_ANTERIOR"
```

O rollback afeta Worker e seus assets, com propagação na rede. Para primeira implantação sem versão saudável, desabilitar o endpoint no painel se o smoke falhar. Se a versão expirou, reimplantar o kit saudável arquivado com autorização, integridade verificada e smoke. A janela documentada de retenção das versões é 30 dias. Guardar kits aprovados antes de expirar o artefato Actions. [Rollback no Workers](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/), [limites](https://developers.cloudflare.com/workers/platform/limits/).

O kit atual não tem armazenamento ou migrações hospedadas. Para uma entrega que passe a ter dados, verificar em staging o esquema expandido com a versão atual e anterior da aplicação e ensaiar restauração em destinos isolados. Registrar versão do esquema, manifestos de objetos, janela de manutenção e responsável. Em falha, parar gravações, restaurar banco e objetos para o mesmo ponto e validar integridade antes de reabrir. Reverter a versão do Worker é uma operação independente da restauração.

## Estados de verificação

O modo local/dry-run comprova a forma do kit e a execução em workerd. Os runs hospedados, proteções de ambiente, credenciais, provisionamento, smoke remoto e rollback remoto dependem do primeiro staging com autorização.
