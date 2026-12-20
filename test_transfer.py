"""Exhaustive frozen transfer oracle. Build work/transfer_score first."""
import csv
import math
import subprocess
import tempfile
import unittest
from collections import Counter
from itertools import permutations, product
from pathlib import Path
from types import SimpleNamespace

from transfer import annotation_rows, panel


# Fine and coarse keys followed by the three source/target group assignments.
FEMALE = [(1, 1, 0, 1, 1, 0, 0, 0), (1, 1, 1, 0, 0, 1, 1, 0),
          (2, 1, 0, 0, 0, 1, 1, 1), (3, 2, 1, 1, 1, 0, 0, 1)]
MALE = [(1, 1), (2, 1), (1, 1), (3, 2), (0, 1), (0, 0)]
TRAIN = [(0, 1, 3, 1, 2), (0, 1, 4, 1, 3), (0, 2, 5, 2, 1),
         (1, 3, 4, 1, 2), (2, 0, 5, 2, 4), (2, 3, 3, 1, 2)]
TEST = [(0, 2, 3, 1, 2), (0, 2, 4, 1, 7), (0, 2, 5, 2, 4),
        (1, 0, 5, 2, 1), (3, 4, 3, 1, 8), (5, 3, 4, 1, 2)]
GROUPS = {'coarse': (1, 1), 'type': (2, 3), 'side': (4, 5), 'region': (6, 7)}


def aggregate(rows, layer):
    edges = Counter()
    for u, v, region, family, weight in rows:
        if layer in (0, family, region):
            edges[u, v] += weight
    return edges


FULL = aggregate(TRAIN, 0)
OUT, IN = [Counter(edge[k] for edge in FULL) for k in (0, 1)]


def frozen():
    yield len(FEMALE), len(FULL), 6
    for i, (fine, coarse, *groups) in enumerate(FEMALE):
        yield fine, coarse, OUT[i], IN[i], *groups
    for layer in range(6):
        edges = aggregate(TRAIN, layer)
        hist = Counter(edges.values())
        yield len(edges), sum(edges.values()), len(hist)
        yield from sorted(hist.items())
        for a, b in GROUPS.values():
            blocks = Counter((FEMALE[i][a], FEMALE[j][b]) for i, j in edges)
            yield (len(blocks),)
            for (i, j), count in sorted(blocks.items()):
                yield i, j, count


def rate(edges, model, u, v):
    key = int(model == 'coarse')
    uniform = len(edges) / len(FEMALE)**2
    if model == 'uniform' or not MALE[u][key] or not MALE[v][key]:
        return uniform
    donors = [[i for i, row in enumerate(FEMALE) if row[key] == MALE[x][key]]
              for x in (u, v)]
    rates = []
    for i, j in product(*donors):
        degree = len(edges)*(OUT[i]+1)*(IN[j]+1)/(len(FULL)+len(FEMALE))**2
        if model == 'degree':
            rates.append(degree)
            continue
        a, b = GROUPS[model]
        src = [k for k, row in enumerate(FEMALE) if row[a] == FEMALE[i][a]]
        dst = [k for k, row in enumerate(FEMALE) if row[b] == FEMALE[j][b]]
        count = sum(s in src and t in dst for s, t in edges)
        if model == 'coarse':
            rates.append(.05*uniform + .95*count/(len(src)*len(dst)))
        else:
            p = (OUT[i]+1)/sum(OUT[k]+1 for k in src)
            q = (IN[j]+1)/sum(IN[k]+1 for k in dst)
            rates.append(.05*degree + .95*count*p*q)
    return sum(rates)/len(rates)


def expected(layer, scope, model, rows):
    nodes = [i for i, (fine, _) in enumerate(MALE) if scope == 'all' or fine]
    edges = aggregate(TRAIN, layer)
    hist = Counter(edges.values())
    observed = aggregate(rows, layer)
    intensity = topology = weight = prior = 0.
    pairs = synapses = 0
    for u, v in permutations(nodes, 2):
        lam = rate(edges, model, u, v)
        intensity += lam
        w = observed[u, v]
        if w:
            pairs += 1
            synapses += w
            topology -= math.log2(-math.expm1(-lam))
            prior -= math.log2(1/(w*(w+1)))
            weight -= math.log2((hist[w]+1/(w*(w+1)))/(len(edges)+1))
        else:
            topology += lam/math.log(2)
    n = len(nodes)
    return dict(nodes=n, dyads=n*(n-1), pairs=pairs, synapses=synapses,
                intensity=intensity, topology_bits=topology, weight_bits=weight,
                total_bits=topology+weight, prior_weight_bits=prior)


class PreparationTest(unittest.TestCase):
    def test_exact_annotation_matches(self):
        base = dict(status='Traced', superclass='cb_intrinsic', somaSide='L',
                    rootSide='R', flywireType='A')
        changes = [
            {}, dict(somaSide=None), dict(somaSide=None, rootSide=None),
            dict(flywireType='A,B'), dict(flywireType=None),
            dict(flywireType='B', somaSide='R'), dict(superclass='vnc_intrinsic'),
            dict(status='Untraced'),
        ]
        rows = [dict(base, bodyId=i, **change) for i, change in enumerate(changes)]
        annotations = SimpleNamespace(to_pylist=lambda: rows[::-1])
        fine = {('A', 'left'): 1, ('A', 'right'): 2, ('B', 'left'): 3,
                ('A,B', 'left'): 4}
        broad = {('central', 'left'): 5, ('central', 'right'): 6}
        self.assertEqual(annotation_rows(annotations, fine, broad),
                         [(0, 1, 5), (1, 2, 6), (2, 0, 0), (3, 0, 5),
                          (4, 0, 5), (5, 0, 6)])

    def test_panel(self):
        regions = panel()
        for side in 'LR':
            for name in ('AME', 'LA', 'LO', 'LOP', 'ME'):
                self.assertEqual(regions[f'{name}_{side}'], (f'{name}({side})', 1))
            self.assertEqual(regions[f'AL_{side}'], (f'AL({side})', 2))
        self.assertEqual(regions['EB'], ('EB', 2))
        self.assertTrue(regions.keys().isdisjoint({'VNC', 'T1_L', 'ME', 'EB_L', 'IB_R'}))


class TransferTest(unittest.TestCase):
    def score(self, rows):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/name for name in ('frozen.tsv', 'male-tags.tsv', 'male-rows.tsv')]
            for path, data in zip(paths, (frozen(), MALE, rows)):
                with path.open('w') as f:
                    csv.writer(f, delimiter='\t', lineterminator='\n').writerows(data)
            output = subprocess.check_output(['work/transfer_score', *paths], text=True)
        result = {}
        for row in csv.DictReader(output.splitlines()):
            key = int(row['layer']), row['scope'], row['model']
            self.assertNotIn(key, result)
            result[key] = row
        self.assertEqual(set(result), set(product(range(6), ('all', 'matched'),
                                                  ('uniform', 'degree', *GROUPS))))
        return result

    def test_exhaustive(self):
        for key, row in self.score(TEST).items():
            for field, value in expected(*key, TEST).items():
                with self.subTest(key=key, field=field):
                    self.assertAlmostEqual(float(row[field]), value, delta=1e-8)

    def test_intensity_independent_of_male_edges(self):
        original = self.score(TEST)
        changed = self.score(TEST[1:] + [(5, 4, 5, 2, 91)])
        for key in original:
            self.assertEqual(original[key]['intensity'], changed[key]['intensity'], key)


if __name__ == '__main__':
    unittest.main()
