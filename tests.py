"""Run after building work/predict and work/codec."""
import csv
import math
import random
import subprocess
import tempfile
import unittest
from collections import Counter
from itertools import product
from pathlib import Path


def colour(root):
    mask = 2**64 - 1
    z = (root + 0x9e3779b97f4a7c15) & mask
    z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & mask
    z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & mask
    return (z ^ (z >> 31)) % 5


def fixture(n):
    rng = random.Random(23)
    nodes = [(720575940379279361 + 17*i, 1 if i < 16 else i % 3 + 2 if i % 2 else 0,
              i % 3, i % 2) for i in range(n)]
    rows = [(0, 1, 0, 4, 0), (0, 1, 1, 4, 1), (1, 0, 2, 65535, 0)]
    for u, v in product(range(1, n-1), range(n-1)):
        if (u, v) == (1, 0):
            continue
        if u == 2 or v == 3 or rng.random() < min(.2, 8/n):
            rows.append((u, v, rng.randrange(3), rng.randint(1, 9), rng.randrange(2)))
    return nodes, sorted(rows)


def aggregate(rows):
    pairs = Counter()
    for u, v, _, w, _ in rows:
        pairs[u, v] += w
    return pairs


def brute_force(nodes, rows, fold, level, cutoff):
    n = len(nodes)
    colours = [colour(node[0]) for node in nodes]
    test = {(u, v) for u, v in product(range(n), repeat=2)
            if (colours[u] + colours[v]) % 5 == fold}
    pairs = aggregate(rows)
    training = [r for r in rows if r[:2] not in test]
    train = aggregate(training)
    m = len(train)
    weights = Counter(train.values())
    types = Counter(node[1] for node in nodes)

    def endpoints(role):
        degree = [1 + sum(p[role] == i for p in train) for i in range(n)]
        groups = []
        for i, (_, t, cls, side) in enumerate(nodes):
            mass = Counter()
            for r in training:
                if r[role] == i:
                    mass[r[2]] += r[3]
            region = min(mass, key=lambda k: (-mass[k], k), default=None)
            label = ('type', t) if t and types[t] >= cutoff else ('class', cls)
            groups.append((label, side if level >= 3 else None, region if level >= 4 else None) if cutoff else region)
        total = Counter()
        for group, d in zip(groups, degree):
            total[group] += d
        return degree, groups, total

    out, src, a = endpoints(0)
    inc, dst, b = endpoints(1)
    blocks = Counter((src[u], dst[v]) for u, v in train)
    intensity = topology = weight = 0.
    for u, v in test:
        prob = out[u] * inc[v] / (m+n)**2
        if level == 0:
            prob = 1 / n**2
        elif level >= 2:
            block = blocks[src[u], dst[v]] / m
            prob = .05 * prob + .95 * block * out[u] / a[src[u]] * inc[v] / b[dst[v]]
        rate = prob * m / .8
        intensity += rate
        w = pairs[u, v]
        if w:
            topology -= math.log2(-math.expm1(-rate))
            weight -= math.log2((weights[w] + 1/(w*(w+1))) / (m+1))
        else:
            topology -= math.log2(math.exp(-rate))
    return m, len(pairs)-m, len(test), intensity, topology, weight, topology+weight


def tsv(records):
    return ''.join('\t'.join(map(str, record)) + '\n' for record in records)


class Study(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def inputs(self, nodes, rows):
        files = self.path/'nodes.tsv', self.path/'rows.tsv'
        for file, records in zip(files, (nodes, rows)):
            file.write_text(tsv(records))
        return files

    def test_prediction(self):
        nodes, rows = fixture(30)
        result = subprocess.check_output(['work/predict', *self.inputs(nodes, rows)], text=True)
        remaining = {(l,c,f) for l,c in [*( (l,16) for l in range(5)), (2,1), (3,1), (4,1), (4,0)] for f in range(5)}
        for record in csv.DictReader(result.splitlines()):
            level, fold = int(record['level']), int(record['fold'])
            cutoff = int(record['cutoff'])
            remaining.remove((level, cutoff, fold))
            expected = brute_force(nodes, rows, fold, level, cutoff)
            for i, (name, value) in enumerate(zip(
                    ('train_pairs', 'test_pairs', 'test_dyads', 'expected_intensity',
                     'topology_bits', 'weight_bits', 'total_bits'), expected)):
                with self.subTest(level=level, fold=fold, column=name):
                    if i < 3:
                        self.assertEqual(int(record[name]), value)
                    else:
                        self.assertAlmostEqual(float(record[name]), value, delta=1e-9)
        self.assertFalse(remaining)

    def test_codec(self):
        regions, nts = ('A', 'B', 'C'), ('DA', 'GABA')
        names = self.path/'names.tsv'
        names.write_text(tsv([regions, nts]))
        for n in (30, 320):
            nodes, rows = fixture(n)
            roots = [node[0] for node in nodes]
            out = self.path/str(n)
            out.mkdir()
            subprocess.check_output(['work/codec', 'encode', *self.inputs(nodes, rows), names, out])
            archives = sorted(out.glob('*.fly'))
            self.assertEqual(len(archives), 9)
            for archive in archives:
                with self.subTest(n=n, archive=archive.name):
                    ids, pairs, full = (archive.with_suffix(s) for s in ('.ids', '.pairs', '.rows'))
                    subprocess.check_call(['work/codec', 'decode', archive, ids, pairs,
                                           out/'extra.bin', full], stdout=subprocess.DEVNULL)
                    self.assertEqual(ids.read_text(), tsv((r,) for r in roots))
                    self.assertEqual(pairs.read_text(), tsv((roots[u], roots[v], w)
                                                            for (u, v), w in aggregate(rows).items()))
                    self.assertEqual(full.read_text(), tsv((roots[u], roots[v], regions[r], w, nts[t])
                                                           for u, v, r, w, t in rows))
            base = ['work/codec', 'decode', archives[0], out/'ids', out/'pairs']
            subprocess.check_call(base, stdout=subprocess.DEVNULL)
            self.assertEqual((out/'ids').read_bytes(), ids.read_bytes())
            self.assertEqual((out/'pairs').read_bytes(), pairs.read_bytes())
            broken = self.path/'broken.fly'
            data = archives[0].read_bytes()
            broken.write_bytes(data[:len(data)//2])
            failure = subprocess.run(['work/codec', 'decode', broken, out/'bad_ids',
                                      out/'bad_pairs'], capture_output=True)
            self.assertGreater(failure.returncode, 0)


if __name__ == '__main__':
    unittest.main()
