# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto usa
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Adicionado
- Testes automatizados (pytest) e CI no GitHub Actions.
- Validação de latitude, longitude e velocidade, limite de 100 paradas e de 1 MB por envio.
- Aviso na tela quando o OSRM está indisponível; escape de nomes no mapa, grafo e tabela; exportação segura para o Excel.

### Alterado
- 2-opt com cálculo de ganho em O(1) por troca e resultado determinístico.
- Erros de entrada voltam para a tela com mensagem, em vez de erro 500.
- Cabeçalhos de segurança (`X-Frame-Options`, `X-Content-Type-Options`) e “Salvar cadastros” só regrava colunas conhecidas.

### Corrigido
- Velocidade inválida virava 30 km/h em silêncio; ponto selecionado sem coordenada era ignorado sem aviso.
