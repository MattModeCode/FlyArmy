"""Freeze female predictions, then prepare the Janelia MaleCNS holdout."""
import csv
import gzip
import json
from pathlib import Path
import subprocess

from prepare import digest, fetch

W, R = Path('work'), Path('results')
BASE = 'https://storage.googleapis.com/flyem-male-cns/v1.0/connectome-data/flat-connectome/'
# Exact primary names only. In particular no inferred mapping of split MB
# lobes, the asymmetric bodies, IB, GA, AMMC, ocellar or unspecified tissue.
OPTIC = 'AME LA LO LOP ME'
PAIRED = 'AL AOTU ATL AVLP BU CAN CRE EPA FLA GOR ICL IPS LAL LH PLP PVLP SCL SIP SLP SMP SPS VES WED'
MIDLINE = 'EB FB GNG NO PB PRW SAD'
COARSE = {
    'cb_intrinsic':'central', 'ol_intrinsic':'optic',
    'visual_projection':'visual_projection', 'visual_centrifugal':'visual_centrifugal',
    'cb_sensory':'sensory', 'ol_sensory':'sensory', 'cb_motor':'motor',
    'cb_endocrine':'endocrine', 'ascending_neuron':'ascending', 'descending_neuron':'descending',
    'sensory_ascending':'sensory_ascending',
}
SIDE = {'L':'left','R':'right','M':'center'}


def dump(path, rows):
    with path.open('w',newline='') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)


def panel():
    pairs = {name+'_'+s:(f'{name}({s})', 1 if name in OPTIC.split() else 2)
             for name in (OPTIC+' '+PAIRED).split() for s in 'LR'}
    pairs.update({name:(name,2) for name in MIDLINE.split()})
    return pairs


def source_labels():
    def read(name):
        with gzip.open('data/'+name+'.csv.gz','rt',newline='') as f:
            yield from csv.DictReader(f)
    primary = {x['root_id']:x['primary_type'] for x in read('consolidated_cell_types')}
    labels = {x['root_id']:(x['super_class'],x['side']) for x in read('classification')}
    fine, broad = {}, {}
    with (W/'female-tags.tsv').open('w') as out:
        for line in (W/'ids.tsv').read_text().splitlines():
            cls, side = labels[line]
            fk = (primary.get(line,''),side)
            bk = (cls,side)
            print(line,fine.setdefault(fk,len(fine)+1),broad.setdefault(bk,len(broad)+1),sep='\t',file=out)
    return fine, broad


def freeze():
    fine,broad = source_labels()
    female = (W/'names.tsv').read_text().splitlines()[0].split('\t')
    names = panel()
    regions = [('All shared','',0),('Optic','',1),('Other brain','',2)]
    rows = []
    for label,(male,family) in sorted(names.items()):
        rows.append((female.index(label),len(regions),family))
        regions.append((label,male,family))
    dump(W/'panel.tsv',rows)
    subprocess.run([W/'transfer_fit', W],check=True)
    counts = [list(map(int,x.split())) for x in (W/'female-counts.tsv').read_text().splitlines()]
    if len(counts)!=len(regions) or sum(s for _,s in counts[3:])!=counts[0][1]:
        raise ValueError('regional mass mismatch')
    info = dict(frozen_sha256=digest(W/'frozen.tsv'), female_regions=len(female),
                layers=[dict(layer=i,region=r,male_region=m,family=f,female_pairs=p,female_synapses=s)
                        for i,((r,m,f),(p,s)) in enumerate(zip(regions,counts))],
                excluded_female_regions=sorted(set(female)-names.keys()))
    print('Frozen female statistics', info['frozen_sha256'],flush=True)
    return fine,broad,info


def annotation_rows(annotations,fine,broad):
    rows=[]
    for x in annotations.to_pylist():
        if x['status']!='Traced' or x['superclass'] not in COARSE:
            continue
        side = SIDE.get(x['somaSide'] or x['rootSide'])
        name = x['flywireType']
        key = fine.get((name,side),0) if name and ',' not in name else 0
        rows.append((x['bodyId'], key, broad.get((COARSE[x['superclass']],side),0)))
    rows.sort()
    if not rows or len(rows)!=len(set(x[0] for x in rows)):
        raise ValueError('non-unique or missing male population')
    return rows


def target(fine,broad,info):
    import pyarrow as pa
    import duckdb
    sources={}
    for name,obj,version,sha in csv.reader(Path('male-sources.tsv').read_text().splitlines(),delimiter='\t'):
        url=BASE+obj+'?generation='+version
        path=Path('data')/name
        fetch(url,path,sha)
        sources[name]=dict(url=url,sha256=sha,bytes=path.stat().st_size)
    ann=pa.ipc.open_file('data/male-nodes.feather').read_all().select(
        ['bodyId','status','superclass','somaSide','rootSide','flywireType'])
    rows=annotation_rows(ann,fine,broad)
    dump(W/'male-tags.tsv',((a,b) for _,a,b in rows))
    info.update(male_annotation_rows=ann.num_rows, male_nodes=len(rows), male_fine=sum(k>0 for _,k,_ in rows),
                male_coarse=sum(b>0 for _,_,b in rows), donor_sets=len({k for _,k,_ in rows if k}),
                superclasses=COARSE, sources=sources)
    sources['male-nodes.feather']['used_schema']=str(ann.schema.remove_metadata())
    # The full source is larger than the graph. Decode one Arrow batch at a
    # time, use the publisher's category indices, and check that they stay fixed.
    reader=pa.ipc.open_file('data/male-partners.feather')
    fields=['body_pre','body_post','primary_post']
    schema=reader.get_batch(0).select(fields).schema.remove_metadata()
    sources['male-partners.feather']['used_schema']=str(schema)
    labels=reader.get_batch(0)['primary_post'].dictionary.to_pylist()
    matches=[(labels.index(x['male_region']),x['layer'],x['family']) for x in info['layers'][3:]]
    info['excluded_male_regions']=sorted(set(labels)-{x['male_region'] for x in info['layers']})
    def batches():
        total=0
        for i in range(reader.num_record_batches):
            b=reader.get_batch(i)
            roi=b['primary_post']
            if roi.dictionary.to_pylist()!=labels or roi.null_count:
                raise ValueError('changed or missing region labels')
            total+=len(b)
            yield pa.record_batch([b['body_pre'],b['body_post'],roi.indices],names=['pre','post','roi'])
        info['male_raw_contacts']=total
    stream=pa.RecordBatchReader.from_batches(
        pa.schema([('pre',pa.int64()),('post',pa.int64()),('roi',pa.int16())]),batches())
    db=duckdb.connect(config={'threads':2,'memory_limit':'3GB','temp_directory':'work/spill'})
    db.register('incoming',stream)
    db.register('lookup',pa.table(dict(body=[x[0] for x in rows],idx=range(len(rows)))))
    db.register('selected',pa.table(dict(roi=[x[0] for x in matches],r=[x[1] for x in matches],
                                         family=[x[2] for x in matches])))
    db.execute('SET preserve_insertion_order=false')
    db.execute("""CREATE TABLE events AS
        SELECT a.idx::INTEGER AS u,b.idx::INTEGER AS v,r::SMALLINT AS r,family::SMALLINT AS family,
               count(*)::INTEGER AS w FROM incoming l JOIN selected USING(roi)
        JOIN lookup a ON l.pre=a.body JOIN lookup b ON l.post=b.body GROUP BY ALL""")
    info['male_self_contacts']=db.execute('SELECT coalesce(sum(w),0) FROM events WHERE u=v').fetchone()[0]
    info['male_rows'],info['male_synapses']=db.execute('SELECT count(*),sum(w) FROM events WHERE u!=v').fetchone()
    db.execute("""COPY (SELECT * FROM events WHERE u!=v ORDER BY u,v,r)
               TO 'work/male-rows.tsv' (FORMAT CSV, DELIMITER '\t', HEADER FALSE)""")
    db.close()
    if digest(W/'frozen.tsv')!=info['frozen_sha256']:
        raise ValueError('female model was modified')
    info['target_sha256']={name:digest(W/name) for name in ('male-tags.tsv','male-rows.tsv')}
    (R/'transfer_data.json').write_text(json.dumps(info,indent=2)+'\n')
    print('Male target prepared',info['male_nodes'],info['male_rows'],flush=True)


if __name__=='__main__':
    target(*freeze())
