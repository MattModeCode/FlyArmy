"""Pin the inputs, validate keys and make independent canonical truth files."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess

CODEX = 'https://storage.googleapis.com/flywire-data/codex/data/fafb/783/'
UCSC = 'https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/'

def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def fetch(url,path,expected):
    if not path.exists():
        tmp = path.with_suffix('.part')
        subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                        '--retry', '4', '-o', str(tmp), url], check=True)
        if digest(tmp) != expected:
            raise ValueError(f'download hash mismatch: {path}')
        tmp.replace(path)
    if digest(path) != expected:
        raise ValueError(f'cached file differs from pin: {path}')


def prepare():
    import duckdb
    for directory in ['data', 'work', 'results']:
        Path(directory).mkdir(exist_ok=True)
    sources = {}
    for name, generation, expected in csv.reader(Path('sources.tsv').read_text().splitlines(), delimiter='\t'):
        url = UCSC+name if generation == '-' else f'{CODEX}{name}?generation={generation}'
        path = Path('data') / name
        fetch(url,path,expected)
        sources[name] = dict(url=url, sha256=expected, bytes=path.stat().st_size)

    db = duckdb.connect(config={'threads': 2, 'memory_limit': '3GB', 'temp_directory': 'work/spill'})
    sql = db.execute

    def stats(query):
        result = sql(query)
        return dict(zip([c[0] for c in result.description], result.fetchone()))

    def write(query, name):
        sql(f"""COPY ({query}) TO 'work/{name}.tsv' (FORMAT CSV, DELIMITER '\t', HEADER FALSE)""")

    for table, name in zip(['neurons','classes','types','links'], list(sources)[:4]):
        sql(f"""CREATE TABLE {table} AS FROM read_csv('data/{name}', header=true, sample_size=100000)""")
        schema = {c[0]: c[1] for c in sql(f'DESCRIBE {table}').fetchall()}
        sources[name]['schema'] = schema
        sources[name]['rows'] = sql(f'SELECT count(*) FROM {table}').fetchone()[0]
        if table != 'links':
            n, unique = sql(f'SELECT count(*), count(distinct root_id) FROM {table}').fetchone()
            if n != unique or schema['root_id'] != 'BIGINT':
                raise ValueError(f'bad root IDs in {name}')
            if sql(f'SELECT count(*) FROM {table} ANTI JOIN neurons USING(root_id)').fetchone()[0]:
                raise ValueError(f'unmatched annotations in {name}')
    if schema != dict(pre_root_id='BIGINT',post_root_id='BIGINT',neuropil='VARCHAR',
                      syn_count='BIGINT',nt_type='VARCHAR'):
        raise ValueError(schema)
    sql("""CREATE TABLE cells AS
        SELECT root_id, (row_number() over(order by root_id)-1)::INTEGER AS idx,
          CASE WHEN primary_type IS NULL THEN 0 ELSE dense_rank() over(order by primary_type) END AS ty,
          dense_rank() over(order by class) AS cl, dense_rank() over(order by side) AS sd,
          side, primary_type FROM neurons LEFT JOIN classes USING(root_id) LEFT JOIN types USING(root_id)""")
    summary = stats("""SELECT count(*) AS nodes, count(distinct primary_type) AS types,
        countif(primary_type is null) AS missing_type, countif(side is null) AS missing_side,
        count(distinct cl) AS class_levels FROM cells""")
    summary.update(stats("""SELECT count(*) AS regional_rows, sum(syn_count) AS synapses,
        count(distinct neuropil) AS regions, count(distinct nt_type) AS transmitters,
        countif(pre_root_id=post_root_id) AS loops,
        countif(syn_count IS NULL OR syn_count<1 OR nt_type IS NULL OR neuropil IS NULL) AS invalid
        FROM links"""))
    if summary['invalid']:
        raise ValueError('invalid synapse records')
    summary.update(stats("""SELECT count(*) AS retained_types, sum(n) AS retained_neurons
        FROM (SELECT primary_type, count(*) n FROM cells WHERE primary_type IS NOT NULL
              GROUP BY 1 HAVING count(*) >= 16)"""))
    write('SELECT root_id,ty,cl,sd FROM cells ORDER BY root_id', 'nodes')
    write('SELECT root_id FROM cells ORDER BY root_id', 'ids')
    with open('work/names.tsv','w') as f:
        for field in ['neuropil', 'nt_type']:
            sql(f"""CREATE TABLE dict_{field} AS SELECT {field}, row_number() over(order by {field})-1 AS code
                   FROM (SELECT distinct {field} FROM links)""")
            print(*(x[0] for x in sql(f'SELECT {field} FROM dict_{field} ORDER BY code').fetchall()),sep='\t',file=f)
    # These two independent projections also detect orphan IDs or lost rows on a join:
    # the full decoded table must match the direct sort of the original below.
    write("""SELECT a.idx,b.idx,r.code,syn_count,t.code FROM links l
          JOIN cells a ON l.pre_root_id=a.root_id JOIN cells b ON l.post_root_id=b.root_id
          JOIN dict_neuropil r USING(neuropil) JOIN dict_nt_type t USING(nt_type) ORDER BY 1,2,3""", 'rows')
    write('SELECT * FROM links ORDER BY 1,2,3', 'original')
    sql("""CREATE TABLE pairs AS SELECT pre_root_id,post_root_id,sum(syn_count)::INTEGER AS w,
         count(*)::INTEGER AS k FROM links GROUP BY 1,2""")
    write('SELECT pre_root_id,post_root_id,w FROM pairs ORDER BY 1,2', 'pairs')
    summary.update(stats("""SELECT count(*) AS pairs, countif(w=1) AS singles, countif(w>=5) AS strong,
        max(w) AS max_weight, countif(k>1) AS multiregion, count(distinct pre_root_id) AS sources,
        count(distinct post_root_id) AS targets FROM pairs"""))
    db.close()
    chrom = [(a,int(b)) for a,b in (s.split() for s in Path('data/dm6.chrom.sizes').read_text().splitlines())]
    summary.update(sequences=len(chrom), assembly_bp=sum(b for _,b in chrom), mt_bp=dict(chrom)['chrM'])
    summary['capacity_bits'] = 2 * summary['assembly_bp']
    summary['files'] = sources
    summary['canonical_sha256'] = {name:digest(f'work/{name}.tsv') for name in ['ids','pairs','original']}
    Path('results/data.json').write_text(json.dumps(summary, indent=2)+'\n')
    print('Verified inputs and prepared canonical tables', flush=True)


if __name__ == '__main__':
    prepare()
