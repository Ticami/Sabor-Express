# 🍽️ Sabor Express — Otimizador de Rotas de Entrega

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask)
![Folium](https://img.shields.io/badge/Folium-mapas-77B829)
![Plotly](https://img.shields.io/badge/Plotly-grafo-3F4F75?logo=plotly&logoColor=white)
![Licença](https://img.shields.io/badge/uso-educacional-lightgrey)

Aplicativo web que descobre uma **boa ordem de visita** para várias entregas, saindo e voltando ao ponto da loja. Modela o problema como um **caixeiro viajante (TSP)** e resolve com heurísticas clássicas (vizinho mais próximo + 2-opt).

![Demonstração](docs/demo.gif)

## O que dá para ver

| Cadastro dos pontos | Rota calculada |
|---|---|
| ![Cadastro](docs/cadastro.png) | ![Resultado](docs/resultado.png) |

No exemplo acima, 8 entregas em São Paulo viram uma rota de **25,4 km (≈ 51 min)**, com mapa interativo, grafo e tabela de ordem. As coordenadas da base de exemplo são fictícias (`data/enderecos.csv`).

---

Aplicativo web (Flask) para geração de rotas de entrega, iniciando e finalizando no ponto da loja (depósito). Exibe a ordem da rota, um mapa com o traçado, um grafo simples e permite exportar a rota como CSV.

Problema, desafio e objetivos
----------------------------
Definir manualmente uma ordem eficiente de visita para vários endereços é difícil e demorado. O objetivo é reduzir distância e tempo totais com uma solução prática: carregar pontos, escolher quais entram na rota, definir a velocidade do entregador, otimizar, visualizar e exportar.

Abordagem adotada
-----------------
Modelamos o problema como um TSP (caixeiro viajante) em ciclo com retorno ao depósito. Usamos heurísticas clássicas:
- Vizinho Mais Próximo (construção): a partir da origem, escolhe sempre o ponto não visitado mais próximo.
- 2‑OPT (refino local): realiza trocas de arestas para remover cruzamentos e encurtar o caminho.

As distâncias são calculadas por Haversine (km). Opcionalmente, usamos o OSRM (público) para obter a polilinha pelas ruas e, quando disponível, a distância viária por perna. O tempo sempre é calculado por `tempo_min = (dist_km / velocidade_kmh) * 60`, usando a velocidade informada pelo usuário.

Algoritmos de IA clássica
-------------------------
- Heurística de TSP: Vizinho Mais Próximo + 2‑OPT (busca local).
- Geodesia: distância de Haversine para compor a matriz de distâncias.
Observação: A*, BFS, DFS e K‑Means também são clássicos úteis. Uma extensão natural é K‑Means para clusterizar pontos e aplicar TSP por cluster em cenários grandes.

Diagrama do grafo (conceitual)
------------------------------
```mermaid
graph LR
  R((Depósito)) --> A[Parada A]
  A --> B[Parada B]
  B --> C[Parada C]
  C --> R
```

Resultados, eficiência, limitações e melhorias
---------------------------------------------
- Resultados: NN + 2‑OPT gera rotas curtas rapidamente e melhora muito em relação a uma ordem arbitrária.
- Eficiência: NN é O(n^2). O 2‑OPT calcula o ganho de cada troca só com as quatro arestas envolvidas, sem refazer a soma da rota inteira; 100 paradas resolvem em menos de 1 s. A ordem é determinística (empates resolvidos pelo menor índice).
- Limitações:
  - Não trata janelas de tempo, capacidades ou múltiplos entregadores (VRP).
  - OSRM público pode ter limites; quando indisponível, o mapa usa linhas retas (Haversine) só para visualização.
  - Heurística não garante ótimo global (2‑OPT reduz bem o custo, mas não prova otimalidade).
- Melhorias sugeridas:
  - K‑Means + TSP por cluster para escalar.
  - VRP (múltiplos entregadores, capacidades) e janelas de tempo (VRPTW).
  - Priorização de paradas e restrições de serviço.
  - Cache de matrizes por região para acelerar cenários repetitivos.

Estrutura do projeto
--------------------
- `app/web.py` — servidor Flask (rotas, orquestração e renderização).
- `app/core/geo.py` — Haversine, matriz de distâncias, estimativa de tempo.
- `app/core/optimizer.py` — TSP heurístico (NN + 2‑OPT).
- `app/core/data.py` — leitura/gravação de CSV (sem dependências pesadas).
- `app/ui/components.py` — mapa Folium e grafo Plotly.
- `templates/` — páginas HTML (tema escuro): `index.html`, `result.html`, `base.html`.
- `data/enderecos.csv` — base de exemplo e persistência dos cadastros.
- `tests/` — testes automatizados (pytest).
- `requirements.txt` / `requirements-dev.txt` — dependências do app e dos testes.

Como executar
-------------
1) Instale dependências:
```
pip install -r requirements.txt
```
2) Rode o servidor:
```
python -m app.web
```
Acesse `http://localhost:8000`.

Por segurança o servidor escuta só em `127.0.0.1` e com o modo debug desligado. Para mudar: `SABOR_HOST`, `SABOR_PORT` e `SABOR_DEBUG=1` (só em desenvolvimento).

3) Uso:
- Preencha dados do Sabor Express (nome/lat/lon), endereço opcional e velocidade (km/h).
- Adicione/edite/exclua pontos e marque `selecionado` para entrar na rota.
- (Opcional) marque “traçar rota pelas ruas (OSRM)” para desenhar o trajeto real no mapa.
- Clique em “Calcular melhor rota” para ver ordem, totais, mapa e grafo; baixe o CSV.
- Clique em “Salvar cadastros” para gravar `data/enderecos.csv` e reutilizar depois.

Validações e limites
--------------------
- Latitude (−90 a 90), longitude (−180 a 180) e velocidade (1 a 200 km/h) são conferidas; vírgula decimal (`-23,55`) é aceita. Erros voltam para a tela com a mensagem, sem perder os pontos cadastrados.
- Ponto selecionado sem coordenada válida é recusado, em vez de ser ignorado em silêncio.
- No máximo 100 paradas por rota (limite prático do OSRM público) e 1 MB por envio.
- Se o OSRM estiver fora do ar, a rota é calculada em linha reta e a tela avisa.
- Nomes digitados pelo usuário são escapados no mapa, no grafo e na tabela, e o CSV exportado neutraliza fórmulas (`=`, `+`, `-`, `@`) para abrir seguro no Excel.
- “Salvar cadastros” regrava só as colunas conhecidas, depois de validar o CSV.

Testes
------
```
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```
Cobrem Haversine, ciclo válido da rota, comparação com a força bruta (a heurística fica a menos de 10% do ótimo em 8 pontos), leitura de CSV, validações e as rotas web (sem acessar a internet).

Formato de CSV
--------------
Cabeçalho recomendado:
```
id,nome,endereco,latitude,longitude,selecionado
```
Sinônimos aceitos (case-insensitive): `endereco/address/rua`, `lat/latitude`, `lon/lng/longitude`, `selecionado/selected/ativo`.

Licença
-------
Uso educacional/demonstração.

<!-- last-filter:manual-review:start -->
## Limites e o que revisar manualmente

As verificações automáticas (`security_scan`, `supply_chain`, `audit`) são heurísticas: acham erros comuns, mas não provam que o app é seguro. Antes de expor este projeto, teste na mão:

- **Sem autenticação.** Este projeto não tem login: não exponha além da sua máquina/rede e não guarde dados pessoais reais enquanto não houver controle de acesso.
- **Requisições feitas pelo servidor.** Em todo campo que faz o servidor buscar uma URL, tente `http://127.0.0.1:PORTA/`, `http://localhost/` e `http://169.254.169.254/`. Devem ser recusadas.
- **Números e corridas.** Envie `0`, valores negativos e enormes em campos numéricos (quantidade, valor, desconto, limites), e dispare a mesma requisição duas vezes ao mesmo tempo em tudo o que gasta ou conta algo (saldo, estoque, cupons, cotas), por exemplo com `curl` em dois terminais.
- **Injeção.** Coloque `'`, `"` e `;` em todo campo de texto e parâmetro de URL; nada deve dar erro nem mudar o comportamento.
- **Site no ar.** Depois de publicar, rode `last-filter probe https://seu-site --i-own-this` e confirme que `/.env`, `/.git`, `/docs` e consoles de debug não respondem.
- **Dependências.** Rode `last-filter supply-chain . --osv` (envia nomes e versões dos pacotes ao OSV.dev) ou `pip-audit` / `npm audit` com frequência.

Resultado automático: 0 alto(s), 1 médio(s), 1 baixo(s) quando esta seção foi gerada.

Fora do alcance destas ferramentas: suas regras de negócio, configuração de serviços de terceiros (painel do banco, provedor de pagamento, permissões na nuvem) e tudo o que só aparece em execução com dados reais.
<!-- last-filter:manual-review:end -->
