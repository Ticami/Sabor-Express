from typing import List, Sequence

from app.core.geo import route_distance_km


def _nearest_neighbor(dm: Sequence[Sequence[float]], start: int, nodes: Sequence[int]) -> List[int]:
    unvisited = set(nodes)
    unvisited.discard(start)
    route = [start]
    current = start
    while unvisited:
        # Desempate pelo menor índice: o resultado é o mesmo a cada execução.
        nxt = min(unvisited, key=lambda j: (dm[current][j], j))
        route.append(nxt)
        unvisited.remove(nxt)
        current = nxt
    return route


def _two_opt(route: List[int], dm: Sequence[Sequence[float]]) -> List[int]:
    """Refino 2-opt sobre um ciclo (primeiro e último nó iguais).

    Troca as arestas (a,b) e (c,d) por (a,c) e (b,d) quando isso encurta o caminho. O ganho é calculado só com as
    quatro arestas envolvidas (O(1) por troca), sem recalcular a rota inteira a cada tentativa.
    """
    n = len(route)
    if n <= 4:
        return route
    best = route[:]
    improved = True
    while improved:
        improved = False
        for i in range(1, n - 2):
            for k in range(i + 1, n - 1):
                a, b = best[i - 1], best[i]
                c, d = best[k], best[k + 1]
                if dm[a][c] + dm[b][d] - dm[a][b] - dm[c][d] < -1e-9:
                    best[i:k + 1] = best[i:k + 1][::-1]
                    improved = True
    return best


def solve_tsp_cycle(dm: Sequence[Sequence[float]], selected_nodes: Sequence[int], start: int = 0) -> List[int]:
    """Ciclo que sai de `start`, passa por todos os `selected_nodes` e volta a `start`."""
    nodes = [n for n in dict.fromkeys(selected_nodes) if n != start]
    if not nodes:
        return [start, start]
    route = _nearest_neighbor(dm, start, [start] + nodes)
    route.append(start)
    return _two_opt(route, dm)


def route_cost(route: Sequence[int], dm: Sequence[Sequence[float]]) -> float:
    return route_distance_km(route, dm)
