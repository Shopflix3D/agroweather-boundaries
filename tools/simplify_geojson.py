#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Simplifica as camadas de divisas administrativas, no lugar.

Motivo: o aplicativo desenha apenas linhas de contorno, em escala de tela de
celular. A geometria entregue pelo geoBoundaries tem resolução muito acima do
que qualquer zoom do aplicativo consegue mostrar, e o excesso custa download,
memória e tempo de desenho — sem nenhum ganho visual.

Duas reduções, ambas conservadoras:

1. Douglas-Peucker por anel, com tolerância em graus por nível administrativo.
   Pontos que não deslocam a linha além da tolerância são descartados.
2. Arredondamento das coordenadas para 4 casas decimais (~11 m no equador),
   bem abaixo da espessura de um traço na tela.

Sem dependências externas: roda com Python puro, inclusive no runner do
GitHub Actions.

Uso:
    python tools/simplify_geojson.py --root .            # aplica
    python tools/simplify_geojson.py --root . --dry-run  # só relatório
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

# Tolerância de simplificação, em graus, por nível administrativo.
# Quanto mais detalhado o nível, menor o zoom em que ele aparece no
# aplicativo, e mais fina precisa ser a tolerância.
TOLERANCE_BY_LEVEL = {
    'ADM0': 0.010,   # países      — visíveis a partir do globo
    'ADM1': 0.008,   # estados     — zoom 4,5 a 8,5
    'ADM2': 0.004,   # municípios  — zoom 8,5 em diante
}

# Casas decimais mantidas nas coordenadas. 4 casas ≈ 11 m no equador.
COORDINATE_DECIMALS = 4

# Um anel nunca é reduzido abaixo disto, para não degenerar em linha.
MIN_RING_POINTS = 4

# Teto por arquivo. Países muito extensos (Rússia, Brasil, Canadá) ficam
# grandes mesmo na tolerância do nível, porque têm muitos municípios, não
# porque cada um seja detalhado. Acima deste teto a tolerância é dobrada e o
# arquivo é refeito, até caber — o celular baixa isso uma vez por país.
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_TOLERANCE_STEPS = 6


def perpendicular_distance(point, start, end) -> float:
    """Distância do ponto ao segmento start–end, em graus."""
    x, y = point[0], point[1]
    x1, y1 = start[0], start[1]
    x2, y2 = end[0], end[1]

    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(x - x1, y - y1)

    # Projeção escalar do ponto sobre o segmento, limitada ao trecho.
    t = ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))


def douglas_peucker(points: list, tolerance: float) -> list:
    """Douglas-Peucker iterativo (sem recursão: há anéis muito longos)."""
    if len(points) <= 2:
        return list(points)

    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]

    while stack:
        first, last = stack.pop()
        if last <= first + 1:
            continue
        worst_distance = -1.0
        worst_index = first
        for i in range(first + 1, last):
            distance = perpendicular_distance(points[i], points[first], points[last])
            if distance > worst_distance:
                worst_distance = distance
                worst_index = i
        if worst_distance > tolerance:
            keep[worst_index] = True
            stack.append((first, worst_index))
            stack.append((worst_index, last))

    return [p for p, k in zip(points, keep) if k]


def round_point(point: list) -> list:
    return [round(float(point[0]), COORDINATE_DECIMALS),
            round(float(point[1]), COORDINATE_DECIMALS)]


def drop_consecutive_duplicates(points: list) -> list:
    out = []
    for p in points:
        if not out or p != out[-1]:
            out.append(p)
    return out


def simplify_ring(ring: list, tolerance: float) -> list | None:
    """Simplifica um anel, mantendo-o fechado. None = descartar o anel."""
    if not isinstance(ring, list) or len(ring) < MIN_RING_POINTS:
        return None

    closed = len(ring) > 1 and ring[0] == ring[-1]
    simplified = douglas_peucker(ring, tolerance)
    simplified = drop_consecutive_duplicates([round_point(p) for p in simplified])

    if closed:
        if simplified[0] != simplified[-1]:
            simplified.append(list(simplified[0]))
        # Um anel fechado precisa de ao menos 3 vértices distintos.
        if len(simplified) < 4:
            return None
    elif len(simplified) < 2:
        return None

    return simplified


def simplify_rings(rings: object, tolerance: float) -> list:
    out = []
    if not isinstance(rings, list):
        return out
    for ring in rings:
        simplified = simplify_ring(ring, tolerance)
        if simplified is not None:
            out.append(simplified)
    return out


def simplify_geometry(geometry: object, tolerance: float) -> dict | None:
    if not isinstance(geometry, dict):
        return None
    kind = geometry.get('type')
    coordinates = geometry.get('coordinates')

    if kind == 'Polygon':
        rings = simplify_rings(coordinates, tolerance)
        # Sem anel externo, o polígono deixa de existir.
        return {'type': 'Polygon', 'coordinates': rings} if rings else None

    if kind == 'MultiPolygon':
        polygons = []
        if isinstance(coordinates, list):
            for polygon in coordinates:
                rings = simplify_rings(polygon, tolerance)
                if rings:
                    polygons.append(rings)
        return {'type': 'MultiPolygon', 'coordinates': polygons} if polygons else None

    # Outros tipos não são desenhados pelo aplicativo.
    return None


def count_points(geometry: object) -> int:
    if not isinstance(geometry, dict):
        return 0
    coordinates = geometry.get('coordinates')
    kind = geometry.get('type')
    total = 0
    if kind == 'Polygon' and isinstance(coordinates, list):
        for ring in coordinates:
            if isinstance(ring, list):
                total += len(ring)
    elif kind == 'MultiPolygon' and isinstance(coordinates, list):
        for polygon in coordinates:
            if isinstance(polygon, list):
                for ring in polygon:
                    if isinstance(ring, list):
                        total += len(ring)
    return total


def simplify_collection(data: object, level: str) -> tuple[str, int, int] | None:
    """Simplifica uma FeatureCollection já carregada.

    Devolve (payload JSON, vértices antes, vértices depois), ou None se o
    nível não for simplificável ou o conteúdo não for uma coleção válida.
    Usada tanto por este script quanto pelo atualizador semanal, para que o
    repositório nunca receba geometria bruta.
    """
    tolerance = TOLERANCE_BY_LEVEL.get(level)
    if tolerance is None or not isinstance(data, dict):
        return None
    features_in = data.get('features')
    if not isinstance(features_in, list):
        return None

    def build(current_tolerance: float) -> tuple[str, int]:
        features_out = []
        points = 0
        for feature in features_in:
            if not isinstance(feature, dict):
                continue
            simplified = simplify_geometry(feature.get('geometry'), current_tolerance)
            if simplified is None:
                continue
            points += count_points(simplified)
            # O aplicativo lê apenas a geometria; properties fica vazio de
            # propósito, para não carregar peso que nunca é usado.
            features_out.append({
                'type': 'Feature',
                'properties': {},
                'geometry': simplified,
            })
        return json.dumps(
            {'type': 'FeatureCollection', 'features': features_out},
            ensure_ascii=False,
            separators=(',', ':'),
        ), points

    points_before = sum(count_points(f.get('geometry'))
                        for f in features_in if isinstance(f, dict))
    payload, points_after = build(tolerance)

    # Teto por arquivo: dobra a tolerância e refaz enquanto não couber.
    steps = 0
    while len(payload.encode('utf-8')) > MAX_FILE_BYTES and steps < MAX_TOLERANCE_STEPS:
        steps += 1
        tolerance *= 2
        payload, points_after = build(tolerance)

    return payload, points_before, points_after


def simplify_file(path: Path, dry_run: bool) -> tuple[int, int, int, int]:
    """Devolve (bytes antes, bytes depois, vértices antes, vértices depois)."""
    size_before = path.stat().st_size
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)

    result = simplify_collection(data, path.stem)
    if result is None:
        return size_before, size_before, 0, 0
    payload, points_before, points_after = result

    if dry_run:
        return size_before, len(payload.encode('utf-8')), points_before, points_after

    # Gravação atômica: nunca deixar um arquivo pela metade no repositório.
    temporary = path.with_suffix('.geojson.part')
    with open(temporary, 'w', encoding='utf-8') as handle:
        handle.write(payload)
    os.replace(temporary, path)
    return size_before, path.stat().st_size, points_before, points_after


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.', help='Raiz do repositório.')
    parser.add_argument('--dry-run', action='store_true',
                        help='Calcula a redução sem gravar nada.')
    args = parser.parse_args()

    root = Path(args.root)
    paths = sorted(root.glob('countries/*/ADM*.geojson'))
    paths += sorted(root.glob('world/*.geojson'))

    total_before = total_after = 0
    points_before = points_after = 0
    biggest = []

    for path in paths:
        before, after, p_before, p_after = simplify_file(path, args.dry_run)
        total_before += before
        total_after += after
        points_before += p_before
        points_after += p_after
        biggest.append((after, path))

    biggest.sort(reverse=True)

    def mb(value: int) -> str:
        return '%.1f MB' % (value / 1048576.0)

    print('arquivos processados: %d' % len(paths))
    print('tamanho:  %s  ->  %s  (-%.0f%%)' % (
        mb(total_before), mb(total_after),
        0 if not total_before else 100.0 * (total_before - total_after) / total_before))
    if points_before:
        print('vértices: %d  ->  %d  (-%.0f%%)' % (
            points_before, points_after,
            100.0 * (points_before - points_after) / points_before))
    print('maiores arquivos depois:')
    for size, path in biggest[:8]:
        print('  %9s  %s' % (mb(size), path))
    if args.dry_run:
        print('\n(--dry-run: nada foi gravado)')


if __name__ == '__main__':
    main()
