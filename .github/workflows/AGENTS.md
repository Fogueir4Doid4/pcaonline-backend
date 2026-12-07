# Workflows do repositório

Fixe versões de runtimes e Actions. PR roda com leitura mínima e fixtures sintéticas, sem credencial de implantação. Qualquer alteração em workflow precisa passar pelo actionlint e pelo ensaio local pertinente. Em mudança de caminho, contrato, comando, responsabilidade ou deploy, revisar AGENTS.md, README e backlog correspondentes.

Staging e produção exigem acionar manualmente a partir de main. A produção valida a referência e promove o mesmo kit passado no smoke de staging. Mudanças nessa política exigem atualizar a operação e demonstrar que o artefato adicional, adulterado ou de origem inelegível é recusado.
