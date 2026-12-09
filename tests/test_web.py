import base64

import pytest

from app import web

CSV = (
    "id,nome,endereco,latitude,longitude,selecionado\n"
    "1,Cliente A,Rua 1,-23.5614,-46.6559,true\n"
    "2,Cliente B,Rua 2,-23.5555,-46.6590,true\n"
    "3,Cliente C,Rua 3,-23.5617,-46.6692,true\n"
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    web.app.config["CSV_PATH"] = str(tmp_path / "enderecos.csv")
    web.app.config["TESTING"] = True
    # nenhum teste fala com a internet
    monkeypatch.setattr(web, "_osrm_route", lambda seq: (None, None))
    return web.app.test_client()


def _form(**extra):
    base = {"restaurant_name": "Loja", "restaurant_lat": "-23.55", "restaurant_lon": "-46.63", "speed": "30", "csv_text": CSV}
    base.update(extra)
    return base


def test_pagina_inicial(client):
    assert client.get("/").status_code == 200


def test_otimiza_e_mostra_totais(client):
    r = client.post("/optimize", data=_form())
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Distância total" in html and "Cliente A" in html


def test_osrm_indisponivel_avisa_e_segue_em_linha_reta(client):
    r = client.post("/optimize", data=_form(roads="on"))
    assert r.status_code == 200
    assert "linha reta" in r.get_data(as_text=True)


@pytest.mark.parametrize("campo,valor", [
    ("restaurant_lat", "abc"),
    ("restaurant_lat", "91"),
    ("restaurant_lon", "-181"),
    ("speed", "0"),
    ("speed", "-5"),
    ("speed", "nan"),
    ("speed", "9999"),
])
def test_entradas_invalidas_voltam_com_erro_sem_500(client, campo, valor):
    r = client.post("/optimize", data=_form(**{campo: valor}))
    assert r.status_code == 400
    assert "alert-danger" in r.get_data(as_text=True)


def test_virgula_decimal_na_velocidade(client):
    assert client.post("/optimize", data=_form(speed="25,5")).status_code == 200


def test_sem_pontos_selecionados(client):
    csv_txt = "nome,latitude,longitude,selecionado\nA,1,1,false\n"
    r = client.post("/optimize", data=_form(csv_text=csv_txt))
    assert r.status_code == 400 and "pelo menos um" in r.get_data(as_text=True)


def test_ponto_selecionado_sem_coordenada(client):
    csv_txt = "nome,latitude,longitude,selecionado\nA,,,true\n"
    r = client.post("/optimize", data=_form(csv_text=csv_txt))
    assert r.status_code == 400 and "latitude/longitude" in r.get_data(as_text=True)


def test_limite_de_paradas(client):
    linhas = "".join(f"P{i},-23.5{i % 9},-46.6{i % 7},true\n" for i in range(web.MAX_STOPS + 1))
    r = client.post("/optimize", data=_form(csv_text="nome,latitude,longitude,selecionado\n" + linhas))
    assert r.status_code == 400 and "limite" in r.get_data(as_text=True)


def test_nome_com_html_e_escapado_no_mapa_e_na_tabela(client):
    csv_txt = "nome,latitude,longitude,selecionado\n<script>alert(1)</script>,-23.56,-46.65,true\n"
    html = client.post("/optimize", data=_form(csv_text=csv_txt)).get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html


def test_download_valida_base64(client):
    assert client.post("/download", data={"csv_b64": "%%%"}).status_code == 400
    assert client.post("/download", data={"csv_b64": ""}).status_code == 400
    ok = client.post("/download", data={"csv_b64": base64.b64encode(b"a,b\n1,2\n").decode()})
    assert ok.status_code == 200 and ok.data == b"a,b\n1,2\n"


def test_salvar_e_recarregar(client, tmp_path):
    assert client.post("/save_points", data={"csv_text": CSV}).get_json() == {"ok": True}
    assert "Cliente B" in client.get("/").get_data(as_text=True)


def test_salvar_recusa_vazio_e_nao_grava_texto_bruto(client, tmp_path):
    assert client.post("/save_points", data={"csv_text": ""}).status_code == 400
    client.post("/save_points", data={"csv_text": CSV + "coluna_extra\n"})
    salvo = (tmp_path / "enderecos.csv").read_text(encoding="utf-8")
    assert salvo.splitlines()[0] == "id,nome,endereco,latitude,longitude,selecionado"


def test_corpo_gigante_recusado(client):
    r = client.post("/save_points", data={"csv_text": "x" * (web.MAX_BODY_BYTES + 10)})
    assert r.status_code == 413


def test_get_em_optimize_redireciona(client):
    assert client.get("/optimize").status_code == 302
