# Arquivo para recalcular regras antigas

O workflow de produção foi configurado em 10/12/2026 para arquivar as entradas sem filtros nem score em `data/raw-archive/AAAA-MM-DD/<run_id>-<tentativa>/`, fora do site. Cada coleta bem-sucedida requer dois ZIPs criptografados em formato CMS (AES-256-GCM): ações e FIIs. O acervo permanece no Git, sem a expiração da cópia de contingência do Actions, que fica disponível por 90 dias. Uma falha posterior à captura pode deixar um ou ambos os envelopes no artefato da execução, sem commit.

- Fundamentus: corpo HTML original da resposta usada e tabela de entrada do ranking.
- FundsExplorer: cabeçalhos e células do ranking exibido no provedor, antes da limpeza. A entrada Excel local, se usada, é preservada por inteiro.
- Investsite, se ativado: Excel original. Brapi, se ativada: entrada normalizada entregue ao ranking, não as respostas originais ou o histórico do cache.
- Cada envelope tem manifesto com fonte, horário UTC, data de referência, nome da execução, commit, hash da configuração e SHA-256 de cada entrada. A configuração completa pode ser consultada no commit correspondente, sem copiar valores resolvidos de variáveis de ambiente.

Recuperação (use a chave privada de recuperação guardada pelo proprietário. Não commite a chave):

```sh
openssl cms -decrypt -binary -inform DER -in acoes.zip.cms -inkey chave-privada.pem -out acoes.zip
unzip -l acoes.zip
```

A série de pesquisa pode reaplicar filtros e pontuação à tabela de entrada ou reprocessar a captura original. O arquivo não retroage a coletas antigas e não contém indicadores que as fontes não divulgaram ou que o coletor não extraiu.


Na revisão de 10/12/2026, o teste de criptografia e recuperação passou com entradas sintéticas. Em 14/12/2026, a [execução manual bem-sucedida #179](https://github.com/italostatonato/stock-screener-automation/actions/runs/49330211587) gerou o artefato de recuperação e registrou os envelopes de ações e FIIs em [`data/raw-archive/2026-12-14/49330211587-1/`](data/raw-archive/2026-12-14/49330211587-1/) na branch `main`. A presença dos dois arquivos confirma a gravação nessa execução, não a recuperação do conteúdo, a cobertura retroativa ou o funcionamento do gatilho agendado.
