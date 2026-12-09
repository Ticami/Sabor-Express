import itertools
import math
import random

import pytest

from app.core.data import read_points_csv, to_csv_bytes_from_rows, validate_points
from app.core.geo import distance_matrix, estimate_time_minutes, haversine_km, route_distance_km
from app.core.optimizer import solve_tsp_cycle


def _random_dm(n, seed):
    rnd = random.Random(seed)
    coords = [(-23.5 + rnd.random() * 0.1, -46.6 + rnd.random() * 0.1) for _ in range(n)]
    return distance_matrix(coords)


def test_haversine_conhecido():
    # São Paulo -> Rio de Janeiro: cerca de 360 km em linha reta
    assert 355 < haversine_km(-23.5505, -46.6333, -22.9068, -43.1729) < 365
    assert haversine_km(1.0, 2.0, 1.0, 2.0) == 0.0


def test_haversine_antipodas_nao_quebra():
    assert math.isclose(haversine_km(0, 0, 0, 180), math.pi * 6371.0, rel_tol=1e-6)


def test_tempo():
    assert estimate_time_minutes(30, 60) == 30
    with pytest.raises(ValueError):
        estimate_time_minutes(10, 0)


@pytest.mark.parametrize("n", [1, 2, 3, 5, 7])
def test_rota_e_ciclo_valido(n):
    dm = _random_dm(n + 1, seed=n)
    route = solve_tsp_cycle(dm, range(1, n + 1), start=0)
    assert route[0] == route[-1] == 0
    assert sorted(route[:-1]) == list(range(n + 1))


def test_sem_paradas():
    assert solve_tsp_cycle([[0.0]], [], start=0) == [0, 0]


def test_ignora_paradas_repetidas_e_a_origem():
    dm = _random_dm(4, seed=1)
    route = solve_tsp_cycle(dm, [1, 1, 2, 0, 3], start=0)
    assert sorted(route[:-1]) == [0, 1, 2, 3]


def test_deterministico():
    dm = _random_dm(12, seed=3)
    assert solve_tsp_cycle(dm, range(1, 12)) == solve_tsp_cycle(dm, range(1, 12))


def test_perto_do_otimo_em_instancias_pequenas():
    # força bruta como referência: a heurística deve ficar a menos de 10% do ótimo
    for seed in range(8):
        dm = _random_dm(8, seed)
        melhor = min(
            route_distance_km([0, *p, 0], dm) for p in itertools.permutations(range(1, 8))
        )
        achada = route_distance_km(solve_tsp_cycle(dm, range(1, 8)), dm)
        assert achada <= melhor * 1.10 + 1e-9


def test_2opt_nunca_piora_o_vizinho_mais_proximo():
    from app.core.optimizer import _nearest_neighbor

    for seed in range(10):
        dm = _random_dm(25, seed)
        nn = _nearest_neighbor(dm, 0, range(25)) + [0]
        final = solve_tsp_cycle(dm, range(1, 25))
        assert route_distance_km(final, dm) <= route_distance_km(nn, dm) + 1e-9


def test_desempenho_com_100_pontos():
    import time

    dm = _random_dm(100, seed=9)
    t = time.perf_counter()
    solve_tsp_cycle(dm, range(1, 100))
    assert time.perf_counter() - t < 5


def test_csv_sinonimos_virgula_decimal_e_bom():
    texto = "﻿LAT;x\n"  # separador errado não pode quebrar
    assert read_points_csv(texto) == []
    csv_txt = "Cliente,Rua,Lat,Lng,Ativo\nA,Rua 1,\"-23,55\",-46.63,sim\nB,Rua 2,x,-46.6,não\n"
    a, b = read_points_csv(csv_txt)
    assert (a["nome"], a["latitude"], a["longitude"], a["selecionado"]) == ("A", -23.55, -46.63, True)
    assert b["latitude"] is None and b["selecionado"] is False


def test_csv_bytes_com_bom():
    pts = read_points_csv("﻿nome,latitude,longitude,selecionado\nA,1,2,true\n".encode("utf-8"))
    assert pts[0]["nome"] == "A"


def test_validacao_de_coordenadas():
    pts = read_points_csv("nome,latitude,longitude,selecionado\nA,95,10,true\nB,,10,true\nC,1,1,true\nD,999,1,false\n")
    problemas = validate_points(pts)
    assert len(problemas) == 2  # D está desmarcado: não conta


def test_exportacao_neutraliza_formula():
    saida = to_csv_bytes_from_rows([{"a": "=1+1", "b": "ok"}], ["a", "b"], excel_safe=True).decode()
    assert "'=1+1" in saida
    cru = to_csv_bytes_from_rows([{"a": "=1+1", "b": "ok"}], ["a", "b"]).decode()
    assert "'=1+1" not in cru
