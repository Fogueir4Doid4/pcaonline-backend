# Operação da demonstração pcaOnline

## Ensaio sem conta

Execute `bash infra/rehearse.sh ../frontend` com as dependências do [README](../README.md). Ele gera os dois builds, confirma referência de release em Git temporário, testa a recusa de um kit adulterado, executa Wrangler com `--dry-run` nos três alvos e verifica HTTP em workerd no loopback, com o estado do emulador fora do kit. A CI de PR roda sem segredos. O job de integração usa um checkout público de frontend por SHA quando as variáveis abaixo estiverem preenchidas. Os quatro YAML podem ser checados localmente com actionlint **1.7.12** a partir de cada repositório.

## Pré-condições da primeira implantação autorizada

1. Após autorização explícita, criar dois remotos contendo somente os repositórios de código revisados. O desenho de custo zero usa **GitHub Free, repositórios públicos de código e runners padrão**. O workspace com o acervo fica local. Se o código precisar ficar privado no GitHub Free, os ambientes e segredos protegidos ficam indisponíveis. Nesse cenário manter promoção hospedada desabilitada e decidir como operar aprovação e deploy antes de publicar. [Ambientes GitHub](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), [cobrança Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
2. Proteger `main`, exigir CI e revisão do PR, proteger criação/movimentação/remoção de tags `pcaonline-v*` e limitar edição de workflows. Configurar `PCAONLINE_FRONTEND_REPOSITORY` no backend com `owner/repo` e `PCAONLINE_FRONTEND_CI_SHA` com o SHA de frontend compatível da CI. Em mudança contratual coordenar a troca desse SHA com os dois PRs.
3. Criar ambientes GitHub `staging` e `production`, restringir deploy a `main`, exigir revisor distinto e impedir autoaprovação. Só habilitar após conferir as regras. Definir `PCAONLINE_DEPLOY_ENABLED=true` somente no ambiente autorizado.
4. Conferir no painel Cloudflare que a conta permanece em Workers Free e deixar R2, recursos pagos e builds integrados desativados. Após provisionamento autorizado, usar Workers distintos `pcaonline-staging` e `pcaonline`, sem previews públicos automáticos ou bindings. Configurar em cada GitHub Environment as variáveis `PCAONLINE_CLOUDFLARE_PLAN=free`, `CLOUDFLARE_ACCOUNT_ID`, `PCAONLINE_ENDPOINT` com a URL HTTPS exata `workers.dev` do ambiente e o secret `CLOUDFLARE_API_TOKEN`. O valor de `PCAONLINE_CLOUDFLARE_PLAN` é uma atestação do operador, verificada antes de cada release no painel, e não uma consulta automática de billing.
5. Usar tokens distintos **Editor do Worker individual**, após criação inicial por administrador autorizado. A criação inicial exige Admin de Workers e fica fora das credenciais de CI. Se o escopo individual estiver indisponível na conta adotada, separar contas Free de staging e produção antes de usar Editor no produto. Tokens de deploy não precisam de permissões sobre DNS, banco, fila ou armazenamento. [Permissões Workers](https://developers.cloudflare.com/workers/authorization/workers/).

## Release por promoção

1. Mesclar os PRs revisados de backend e frontend. Define-se a versão de release com tag anotada `pcaonline-vMAJOR.MINOR.PATCH` no HEAD de `main` do backend. A tag é usada apenas após a CI verde. Se houver mudança no OpenAPI, revisar o backend primeiro, atualizar o snapshot/cliente no frontend, testar o par e liberar os dois builds juntos.
2. Acionar [staging](../.github/workflows/staging.yml) manualmente em `main`, informando a tag e o SHA completo do frontend já em `main`. O workflow verifica as referências, compila, testa e publica o kit somente após o gate de staging. No kit entram somente os seis arquivos estáticos, a resposta gerada e o adaptador numa única entrada JS, três configurações verificadas e o manifesto SHA-256. O smoke após implantação compara os bytes servidos, valida cliente/API e testa rejeições.
3. Conferir o smoke, painel Workers Free, revisão exibida e ausência de erro na demo. Guardar tag, SHAs dos dois repositórios, ID e tentativa do run e versão do Worker. O artefato imutável `staged-<tentativa>` é publicado somente após o smoke e retido por 14 dias. Se staging precisar ser reexecutado, use a opção de repetir todos os jobs para gerar o candidato da nova tentativa.
4. Acionar [produção](../.github/workflows/production.yml) manualmente em `main` com a mesma tag e ID do run. A validação exige execução de staging no próprio repositório, workflow conhecido, HEAD da tag e conclusão de sucesso. O job de produção aguarda aprovação, verifica o manifesto e aplica os mesmos bytes usando a configuração de produção do kit. O smoke confere a nova resposta e os assets. Os deploys são serializados por ambiente e as credenciais só entram no passo Wrangler.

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
