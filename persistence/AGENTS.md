# Persistência local

SQLite e JSON servem à prova local sintética. Preserve o vínculo projeto → dataset → job, as chaves de idempotência e a publicação com tentativa válida. Use banco temporário em testes. Rode `.venv/bin/python -m unittest jobs.test_jobs -v` e atualize o procedimento de recuperação se introduzir migração.
