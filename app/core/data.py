from __future__ import annotations

import csv
from io import StringIO
from typing import Dict, Iterable, List, Optional


CANON_COLS = ["id", "nome", "endereco", "latitude", "longitude", "selecionado"]

COL_SYNONYMS: Dict[str, Iterable[str]] = {
    "id": ["id", "codigo", "código", "idx"],
    "nome": ["nome", "cliente", "ponto", "name"],
    "endereco": ["endereco", "endereço", "address", "rua"],
    "latitude": ["latitude", "lat"],
    "longitude": ["longitude", "lon", "lng", "long"],
    "selecionado": ["selecionado", "selecionar", "selected", "ativo"],
}


def _coerce_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "true", "t", "yes", "y", "sim"}


def _coerce_float(v) -> Optional[float]:
    try:
        # aceita vírgula decimal ("-23,55"), comum em planilhas brasileiras
        n = float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return n if n == n and abs(n) != float("inf") else None  # descarta NaN e infinito


def _coerce_int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):
        return None


def read_points_csv(content: bytes | str) -> List[Dict]:
    if isinstance(content, bytes):
        text = content.decode("utf-8-sig", errors="replace")  # utf-8-sig: o Excel grava um BOM no começo
    elif isinstance(content, str):
        text = content.lstrip("﻿")
    else:
        raise TypeError("Tipo de conteúdo CSV não suportado")

    reader = csv.DictReader(StringIO(text))
    lower_cols = {c.lower().strip(): c for c in reader.fieldnames or []}
    mapping: Dict[str, str] = {}
    for canon, synonyms in COL_SYNONYMS.items():
        for s in synonyms:
            if s in lower_cols:
                mapping[lower_cols[s]] = canon
                break

    rows: List[Dict] = []
    for raw in reader:
        row = {c: None for c in CANON_COLS}
        for k, v in raw.items():
            key = mapping.get(k)
            if key is not None:
                row[key] = v
        row["id"] = _coerce_int(row.get("id"))
        row["nome"] = (row.get("nome") or "").strip()
        row["endereco"] = (row.get("endereco") or "").strip()
        row["latitude"] = _coerce_float(row.get("latitude"))
        row["longitude"] = _coerce_float(row.get("longitude"))
        row["selecionado"] = _coerce_bool(row["selecionado"]) if row.get("selecionado") is not None else False
        rows.append(row)
    return rows


def valid_coords(lat, lon) -> bool:
    return lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180


def validate_points(rows: List[Dict]) -> List[str]:
    """Problemas nos pontos selecionados (cada um vira uma frase pronta para mostrar ao usuário)."""
    problems: List[str] = []
    for i, r in enumerate(rows, start=1):
        if not r.get("selecionado"):
            continue
        nome = r.get("nome") or f"linha {i}"
        if not valid_coords(r.get("latitude"), r.get("longitude")):
            problems.append(
                f"“{nome}” está selecionado, mas tem latitude/longitude ausente ou fora do intervalo "
                "(latitude -90 a 90, longitude -180 a 180)."
            )
    return problems


def to_csv_bytes_from_rows(rows: List[Dict], headers: List[str], excel_safe: bool = False) -> bytes:
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow({h: (_safe_cell(r.get(h)) if excel_safe else r.get(h)) for h in headers})
    return out.getvalue().encode("utf-8")


def _safe_cell(v):
    """Evita injeção de fórmula: o Excel executa células de texto que começam com = + - @."""
    if isinstance(v, str) and v[:1] in {"=", "+", "-", "@"}:
        return "'" + v
    return v


def to_csv_bytes(rows: List[Dict]) -> bytes:
    headers = list(rows[0].keys()) if rows else CANON_COLS
    return to_csv_bytes_from_rows(rows, headers)


def template_points() -> List[Dict]:
    return [
        {"id": 1, "nome": "Cliente A", "endereco": "Rua Exemplo 100", "latitude": -23.55052, "longitude": -46.63331, "selecionado": True},
        {"id": 2, "nome": "Cliente B", "endereco": "Av. Central 200", "latitude": -23.55900, "longitude": -46.63500, "selecionado": True},
        {"id": 3, "nome": "Cliente C", "endereco": "Rua das Flores 300", "latitude": -23.56250, "longitude": -46.64020, "selecionado": False},
    ]
