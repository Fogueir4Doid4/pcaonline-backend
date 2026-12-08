# Workflows do repositório

Fixe versões de runtimes e Actions. PR roda com leitura mínima e fixtures sintéticas, sem credencial de implantação. Qualquer alteração em workflow precisa passar pelo actionlint e pelo ensaio local pertinente. Em mudança de caminho, contrato, comando, responsabilidade ou deploy, revisar AGENTS.md, README e backlog correspondentes.

Staging sintético exige acionamento manual em main, aprovação de ambiente e verificação de Cloudflare Access antes e depois do deploy. A produção está bloqueada enquanto o kit serve somente a demonstração. A retomada requer comprovar paridade funcional em staging e promover o mesmo artefato validado. Mudanças nessa política exigem atualizar a operação e demonstrar a recusa de artefato adulterado ou de origem inelegível.
