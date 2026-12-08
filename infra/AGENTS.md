# Infraestrutura de pcaOnline

Só implante ou provisione com autorização explícita. O requisito é custo zero. A configuração aceita somente a prova sintética, sem bindings de recursos. Preserve isolamento de staging e produção e o kit imutável promovido. Use [preview.sh](preview.sh) para abrir a demonstração dos builds atuais. O modo `--kit` deve abrir em loopback os bytes do artefato com sua configuração de produção. A lista de assets da bancada e do guia acompanha o build do frontend. Atualize [operação](OPERACAO.md), README, instruções e backlog quando o processo mudar. Rode `bash infra/rehearse.sh ../frontend` na raiz do backend.

Staging da demonstração é restrito por Cloudflare Access. O smoke deve testar o bloqueio anônimo e autenticar somente na origem de staging. Mantenha bloqueada a publicação enquanto o kit atual só tiver capacidades sintéticas.
