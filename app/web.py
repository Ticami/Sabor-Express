from __future__ import annotations

import base64
import binascii
import csv
import os
from io import BytesIO
from typing import Dict, List, Optional, Tuple

import requests
from flask import Flask, jsonify, make_response, redirect, render_template, request, send_file, url_for

from app.core.data import (
    CANON_COLS,
    read_points_csv,
    template_points,
    to_csv_bytes_from_rows,
    valid_coords,
    validate_points,
)
from app.core.geo import distance_matrix, estimate_time_minutes
from app.core.optimizer import solve_tsp_cycle
from app.ui.components import make_graph_figure, make_route_map

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

DEFAULT_NAME = "Sabor Express"
DEFAULT_LAT = -23.55052
DEFAULT_LON = -46.63331
DEFAULT_SPEED = 30
MAX_SPEED_KMH = 200
MAX_STOPS = 100            # o servidor público do OSRM aceita cerca de 100 coordenadas por pedido
MAX_BODY_BYTES = 1_000_000  # CSV e formulário maiores que isso são recusados
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"

app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))
app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES
app.config["CSV_PATH"] = os.path.join(DATA_DIR, "enderecos.csv")


@app.after_request
def _security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("X-Frame-Options", "DENY")  # nenhuma página deste app precisa ser exibida dentro de outro site
    resp.headers["Server"] = "Sabor-Express"             # não revela versões do Werkzeug/Python
    return resp


@app.errorhandler(413)
def _too_large(_e):
    return jsonify(ok=False, error="Arquivo grande demais (limite de 1 MB)."), 413


def _load_saved_rows() -> List[Dict]:
    path = app.config["CSV_PATH"]
    try:
        if os.path.exists(path):
            with open(path, "rb") as f:
                return read_points_csv(f.read())
    except (OSError, csv.Error):
        pass
    return template_points()


def _render_index(rows, name=DEFAULT_NAME, lat=DEFAULT_LAT, lon=DEFAULT_LON, speed=DEFAULT_SPEED, addr="", error=None):
    resp = make_response(
        render_template(
            "index.html",
            rows=rows,
            default_name=name,
            default_lat=lat,
            default_lon=lon,
            default_speed=int(speed),
            default_addr=addr,
            error=error,
        ),
        400 if error else 200,
    )
    return resp


def _float_field(form, key: str, default: float, label: str, low: float, high: float) -> float:
    raw = str(form.get(key, "")).strip().replace(",", ".")
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{label} inválido: “{raw}”.") from None
    if not (low <= value <= high) or value != value:
        raise ValueError(f"{label} deve estar entre {low:g} e {high:g}.")
    return value


def _osrm_route(seq: List[Tuple[float, float]]) -> Tuple[Optional[list], Optional[list]]:
    """Trajeto pelas ruas no OSRM. Devolve (polilinha, pernas) ou (None, None) se o serviço falhar."""
    coord_str = ";".join(f"{lon},{lat}" for lat, lon in seq)
    try:
        resp = requests.get(
            f"{OSRM_URL}{coord_str}",
            params={"overview": "full", "geometries": "geojson", "steps": "false"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        routes = data.get("routes") or []
        if data.get("code") != "Ok" or not routes:
            return None, None
        legs = routes[0].get("legs") or []
        if len(legs) != len(seq) - 1:  # perna faltando desalinharia as distâncias da tabela
            return None, None
        polyline = [(lat, lon) for lon, lat in routes[0]["geometry"]["coordinates"]]
        return polyline, legs
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None, None


@app.route("/", methods=["GET"])
def index():
    try:
        speed = float(request.args.get("speed") or request.cookies.get("speed") or DEFAULT_SPEED)
        if not 0 < speed <= MAX_SPEED_KMH:
            speed = DEFAULT_SPEED
    except ValueError:
        speed = DEFAULT_SPEED
    return _render_index(_load_saved_rows(), speed=speed)


@app.route("/optimize", methods=["POST"])
def optimize():
    form = request.form
    rname = (form.get("restaurant_name") or DEFAULT_NAME).strip()[:100] or DEFAULT_NAME
    raddr = (form.get("restaurant_addr") or "").strip()[:200]
    csv_text = form.get("csv_text", "")
    roads = form.get("roads") is not None

    try:
        points = read_points_csv(csv_text)
    except (csv.Error, TypeError) as e:
        return _render_index(template_points(), rname, addr=raddr, error=f"Erro ao ler o CSV: {e}")

    try:
        rlat = _float_field(form, "restaurant_lat", DEFAULT_LAT, "Latitude da loja", -90, 90)
        rlon = _float_field(form, "restaurant_lon", DEFAULT_LON, "Longitude da loja", -180, 180)
        speed = _float_field(form, "speed", DEFAULT_SPEED, "Velocidade", 1, MAX_SPEED_KMH)
    except ValueError as e:
        return _render_index(points, rname, addr=raddr, error=str(e))

    def voltar(msg: str):
        return _render_index(points, rname, rlat, rlon, speed, raddr, msg)

    problems = validate_points(points)
    if problems:
        return voltar(" ".join(problems))

    sel = [p for p in points if p["selecionado"] and valid_coords(p["latitude"], p["longitude"])]
    if not sel:
        return voltar("Marque pelo menos um ponto de entrega como selecionado.")
    if len(sel) > MAX_STOPS:
        return voltar(f"Há {len(sel)} pontos selecionados; o limite é {MAX_STOPS} por rota.")

    rlabel = f"{rname} ({raddr})" if raddr else rname
    names: List[str] = [rlabel] + [p["nome"] or f"Ponto {i}" for i, p in enumerate(sel, start=1)]
    coords: List[Tuple[float, float]] = [(rlat, rlon)] + [(p["latitude"], p["longitude"]) for p in sel]

    dm = distance_matrix(coords)
    route = solve_tsp_cycle(dm, range(1, len(coords)), start=0)

    polyline = osrm_legs = None
    aviso = None
    if roads:
        polyline, osrm_legs = _osrm_route([coords[i] for i in route])
        if polyline is None:
            aviso = "Não foi possível obter o trajeto pelas ruas (OSRM). Mostrando distâncias em linha reta."

    rows_out = []
    cum_km = cum_min = 0.0
    for i in range(len(route) - 1):
        a, b = route[i], route[i + 1]
        leg_km = float(osrm_legs[i]["distance"]) / 1000.0 if osrm_legs else dm[a][b]
        leg_min = estimate_time_minutes(leg_km, speed)
        cum_km += leg_km
        cum_min += leg_min
        rows_out.append({
            "ordem": i,
            "de": names[a],
            "para": names[b],
            "lat": coords[b][0],
            "lon": coords[b][1],
            "dist_km": round(leg_km, 3),
            "tempo_min": round(leg_min, 1),
            "acum_km": round(cum_km, 3),
            "acum_min": round(cum_min, 1),
        })

    map_html = make_route_map(coords, names, route, polyline=polyline)
    try:
        import plotly.io as pio

        graph_html = pio.to_html(make_graph_figure(coords, names, route), include_plotlyjs="cdn", full_html=False)
    except Exception:
        app.logger.exception("falha ao renderizar o grafo")
        graph_html = "<div>Falha ao renderizar o grafo.</div>"

    csv_bytes = to_csv_bytes_from_rows(
        rows_out,
        ["ordem", "de", "para", "lat", "lon", "dist_km", "tempo_min", "acum_km", "acum_min"],
        excel_safe=True,
    )

    resp = make_response(render_template(
        "result.html",
        rname=rname,
        speed=int(speed),
        roads=roads and polyline is not None,
        aviso=aviso,
        total_km=round(cum_km, 2),
        total_min=round(cum_min, 1),
        n_stops=len(sel),
        table=rows_out,
        csv_b64=base64.b64encode(csv_bytes).decode("ascii"),
        map_html=map_html,
        graph_html=graph_html,
        original_csv=csv_text,
        rlat=rlat,
        rlon=rlon,
        raddr=raddr,
    ))
    resp.set_cookie("speed", str(int(round(speed))), max_age=60 * 60 * 24 * 365, samesite="Lax", httponly=True)
    return resp


@app.route("/optimize", methods=["GET"])
def optimize_get():
    return redirect(url_for("index"))


@app.route("/download", methods=["POST"])
def download():
    try:
        data = base64.b64decode(request.form.get("csv_b64", ""), validate=True)
    except (binascii.Error, ValueError):
        return jsonify(ok=False, error="Arquivo inválido."), 400
    if not data:
        return jsonify(ok=False, error="Nada para baixar."), 400
    return send_file(BytesIO(data), mimetype="text/csv", as_attachment=True, download_name="rota_sabor_express.csv")


@app.route("/save_points", methods=["POST"])
def save_points():
    try:
        points = read_points_csv(request.form.get("csv_text", ""))
    except (csv.Error, TypeError) as e:
        return jsonify(ok=False, error=f"CSV inválido: {e}"), 400
    if not points:
        return jsonify(ok=False, error="Não há pontos para salvar."), 400
    if len(points) > 1000:
        return jsonify(ok=False, error="Pontos demais (limite de 1000)."), 400
    path = app.config["CSV_PATH"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:  # regrava só as colunas conhecidas, nunca o texto bruto recebido
        f.write(to_csv_bytes_from_rows(points, CANON_COLS))
    return jsonify(ok=True)


if __name__ == "__main__":
    # Debug e acesso pela rede ficam desligados por padrão (o modo debug permite executar código remotamente).
    app.run(
        host=os.environ.get("SABOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("SABOR_PORT", "8000")),
        debug=os.environ.get("SABOR_DEBUG") == "1",
    )
