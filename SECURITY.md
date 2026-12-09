# Política de Segurança

## Versões com suporte
Correções de segurança são aplicadas na versão mais recente (e na branch principal).

## Como relatar uma vulnerabilidade
Relate **em particular** pelo GitHub:
[Relatar uma vulnerabilidade](https://github.com/Ticami/Sabor-Express/security/advisories/new) (ative o *Private vulnerability
reporting* nas configurações do repositório se o link não funcionar). Não abra issues públicas para vulnerabilidades ainda não divulgadas.

Inclua os passos para reproduzir, o impacto e, se tiver, uma sugestão de correção. Você pode esperar uma resposta em alguns dias.

## Escopo
O app é uma ferramenta local, sem login, que escuta só em `127.0.0.1` por padrão. Ele recebe CSV e valores de formulário
(validados e limitados a 1 MB), grava apenas `data/enderecos.csv` e faz uma chamada de rede opcional ao OSRM público, enviando
só coordenadas. Não usa credenciais nem chaves. Não exponha o servidor na internet sem colocar autenticação na frente.
