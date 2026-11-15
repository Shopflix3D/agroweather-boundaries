#!/usr/bin/env python3
"""Shrink oversized boundary GeoJSON files for mobile download.

Each file above --max-bytes is simplified (gap-free coverage simplification when
available, otherwise topology-preserving per feature), coordinates rounded to 4
decimals, and written compactly. Tolerance grows until the file fits.
Files already small are left untouched. Properties and feature order are kept.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import shapely
from shapely.geometry import shape, mapping
from shapely import GeometryCollection

def n_coords(c):
    return sum(n_coords(x) for x in c) if c and isinstance(c[0], list) else 1

def rnd(c, nd=4):
    return [round(c[0], nd), round(c[1], nd)] if not isinstance(c[0], list) else [rnd(x, nd) for x in c]

def simplify(geoms, tol):
    if hasattr(shapely, 'coverage_simplify'):
        try:
            arr = shapely.coverage_simplify(geoms, tol)
            return list(arr)
        except Exception:
            pass
    return [g.simplify(tol, preserve_topology=True) for g in geoms]

def build(data, geoms, tol):
    out = {'type': 'FeatureCollection', 'features': []}
    simp = simplify(geoms, tol)
    for ft, g in zip(data['features'], simp):
        if g.is_empty:
            g = shape(ft['geometry'])  # never drop a feature
        geo = mapping(g)
        geo = {'type': geo['type'], 'coordinates': json.loads(json.dumps(geo['coordinates']))}
        geo['coordinates'] = rnd(geo['coordinates']) if geo['coordinates'] else geo['coordinates']
        out['features'].append({'type': 'Feature', 'properties': ft.get('properties', {}), 'geometry': geo})
    return json.dumps(out, separators=(',', ':'))

def process(path: Path, max_bytes: int):
    size = path.stat().st_size
    if size <= max_bytes:
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    geoms = [shape(f['geometry']).buffer(0) if not shape(f['geometry']).is_valid else shape(f['geometry']) for f in data['features']]
    tol = 0.002
    while True:
        text = build(data, geoms, tol)
        if len(text.encode()) <= max_bytes or tol > 0.3:
            break
        tol *= 2
    path.write_text(text, encoding='utf-8')
    return size, len(text.encode()), tol

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--max-bytes', type=int, default=3_000_000)
    a = ap.parse_args()
    root = Path(a.root)
    for p in sorted(list((root / 'countries').rglob('*.geojson')) + [root / 'world' / 'ADM0.geojson']):
        r = process(p, a.max_bytes)
        if r:
            print(f'{p.relative_to(root)}: {r[0]/1e6:.2f} MB -> {r[1]/1e6:.2f} MB (tol {r[2]:.4f})', flush=True)

if __name__ == '__main__':
    sys.exit(main())
