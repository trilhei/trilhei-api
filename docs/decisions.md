# Decisões

O que foi decidido só para o servidor. As que valem para os dois repositórios, numeradas sem prefixo, ficam no [`trilhei-web`](https://github.com/trilhei/trilhei-web/blob/main/docs/decisions.md). Para mudar uma decisão, acrescente uma nova e marque a antiga como substituída.

| Nº | Decisão | Motivo | O que se perde |
| -- | ------- | ------ | -------------- |
| API-D1 | Python 3.15 e PostgreSQL 18, os mesmos no computador, na verificação e na hospedagem | São as versões atuais, a Vercel aceita uma e o Neon usa a outra como padrão | Uma biblioteca nova pode demorar a aceitar o Python mais recente |
| API-D2 | Dois usuários no banco: o dono muda tabelas, e a API só lê e grava | Um erro na API não consegue apagar uma tabela | Dois endereços para configurar |
| API-D3 | O registro de um erro inesperado guarda o tipo e a última linha do nosso código, sem a mensagem. No 503, só o tipo da causa | A mensagem de um erro de banco pode carregar o texto de uma tarefa | Menos pistas para investigar. O código do pedido e a linha ajudam |
| API-D4 | A resposta só sai depois do commit | A pessoa nunca recebe sucesso de algo que não foi gravado | A resposta espera o commit terminar |
| API-D5 | Paginação, mixins de tabela e relógio simulado entram no primeiro uso | Código sem uso custa para manter, e ninguém confere se funciona | O primeiro módulo com lista traz um pouco mais de trabalho |
| API-D6 | `httpx2` nos testes, no lugar do `httpx` | O FastAPI passou a avisar que o `httpx` é antigo | Uma biblioteca mais nova, com menos tempo de uso |
| API-D7 | Limite de 1 MB em uma camada própria | A do FastAPI responde fora do formato de erro | Cerca de 40 linhas nossas para manter |
| API-D8 | As tentativas de senha, as recusas de um convite e a hora do último uso da sessão são gravadas antes da resposta, mesmo quando o pedido falha | Um erro desfaz o que o pedido gravou, e as contagens voltariam a zero. A hora do último uso prenderia a sessão até o fim do pedido, e dois aparelhos travariam um ao outro | Três exceções a "grava tudo ou nada", descritas em [`architecture.md`](architecture.md#o-que-é-gravado-mesmo-quando-o-pedido-falha) |
| API-D9 | `pwdlib` com Argon2 para a senha, `pyotp` para o código, `cryptography` para cifrar a chave e `time-machine` nos testes | Escrever criptografia própria é um risco sem retorno | Quatro bibliotecas para manter atualizadas. O job de segurança avisa quando uma tem falha |
