"""Validate frozen transfer scores and publish the two cross-animal panels."""
import csv
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt

R = Path('results')
MODELS = ('uniform','coarse','degree','type','side','region')


def saving(a, b):
    return 100*(1-a/b)


def direction(value):
    if not value:
        return 'unchanged'
    return f"{abs(value):.2f}% {'lower' if value>0 else 'higher'}"


def collect_transfer():
    meta = json.loads((R/'transfer_data.json').read_text())
    layers = meta['layers']
    raw = {}
    for row in csv.DictReader((R/'transfer_raw.csv').read_text().splitlines()):
        key = (int(row['layer']),row['scope'],row['model'])
        if key in raw or not math.isclose(float(row['topology_bits']) + float(row['weight_bits']),
                                          float(row['total_bits']),rel_tol=1e-12):
            raise ValueError('duplicate or inconsistent transfer score')
        raw[key] = row
    scores = {}
    for i,layer in enumerate(layers):
        for scope,n in [('all',meta['male_nodes']),('matched',meta['male_fine'])]:
            group = [raw.pop((i,scope,m)) for m in MODELS]
            ref = group[0]
            same = ('nodes','dyads','pairs','synapses','weight_bits','prior_weight_bits')
            if (any(r[k]!=ref[k] for r in group for k in same) or
                    int(ref['nodes'])!=n or int(ref['dyads'])!=n*(n-1) or layer['layer']!=i):
                raise ValueError('different target populations')
            total = {r['model']+'_bits':float(r['total_bits']) for r in group}
            u, c, d, t, s, g = total.values()
            w, prior = float(ref['weight_bits']),float(ref['prior_weight_bits'])
            pairs = int(ref['pairs'])
            scores[i,scope] = dict(**layer,scope=scope,male_nodes=n,dyads=n*(n-1),male_pairs=pairs,
                male_synapses=int(ref['synapses']),**total,weight_bits=w,prior_weight_bits=prior,
                region_intensity=float(group[-1]['intensity']),region_bits_per_pair=g/pairs,
                saving_pct=saving(g,u),over_side_pct=saving(g,s),coarse_saving_pct=saving(c,u),
                weight_saving_pct=saving(w,prior))
    if raw or scores[0,'all']['male_synapses']!=meta['male_synapses']:
        raise ValueError('inconsistent transfer coverage')
    for scope in ('all','matched'):
        for family in range(3):
            parts = [scores[i,scope] for i in range(3,len(layers))
                     if not family or layers[i]['family']==family]
            for k in ('male_synapses','female_synapses'):
                if sum(x[k] for x in parts)!=scores[family,scope][k]:
                    raise ValueError('missing regional contacts')
    with (R/'transfer.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=scores[0,'all'].keys(),lineterminator='\n')
        writer.writeheader()
        for row in scores.values():
            writer.writerow({k:round(x,6) if isinstance(x,float) else x for k,x in row.items()})
    return scores,meta


def plot_regions(regions, palette):
    ink,pale,teal,ochre,slate = palette
    grouped = {}
    for r in regions:
        name,_,side = r['region'].partition('_')
        grouped.setdefault(name,{})[side]=r['saving_pct']
    fig, axes = plt.subplots(1,3,figsize=(10,5.25))
    fig.subplots_adjust(left=.08,right=.975,bottom=.15,top=.89,wspace=.46)
    legend = {}
    ordered = sorted(grouped)
    n = math.ceil(len(ordered)/len(axes))
    left=min(0,20*math.floor(min(r['saving_pct'] for r in regions)/20))
    right=max(60,20*math.ceil(max(r['saving_pct'] for r in regions)/20))
    for j,ax in enumerate(axes):
        labels = ordered[n*j:n*(j+1)]
        ax.set(xlim=(left,right+1),ylim=(n-.5,-.5),xticks=range(left,right+1,20),
               yticks=range(len(labels)),yticklabels=labels)
        ax.tick_params(length=0,pad=6,labelsize=11)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis='x',color=pale,lw=.9)
        for i,label in enumerate(labels):
            values=grouped[label]
            if len(values)==2:
                ax.plot([values['L'],values['R']],[i-.11,i+.11],lw=1.6,color=slate,zorder=1)
            for side,offset,mark,c,name in [('L',-.11,'o',teal,'Left'),('R',.11,'^',ochre,'Right'),
                                             ('',0,'s',ink,'Unpaired label')]:
                if side in values:
                    legend[name]=ax.scatter(values[side],i+offset,color=c,s=48,marker=mark,
                                            edgecolors='white',linewidths=.6,zorder=2)
    fig.legend(legend.values(),legend.keys(),loc='upper center',ncols=3,frameon=False,
               handlelength=1,handletextpad=.4,columnspacing=1.8)
    fig.supxlabel('Reduction in male prediction loss relative to uniform (%)',fontsize=12,color=slate,y=.025)
    fig.savefig(R/'regions.png',dpi=210,facecolor='white',metadata={'Software':'Matplotlib'})
    plt.close(fig)


def transfer_results(panel,save,palette):
    scores,meta = collect_transfer()
    primary = scores[0,'all']
    regions = [r for (i,s),r in scores.items() if i>=3 and s=='all']
    ink,pale,teal,ochre,slate = palette
    labels = ['Uniform','Superclass + side','Projected degrees','+ Cell type','+ Side','+ Region']
    fig,ax = panel(labels,(0,344),range(0,301,50),'Prediction loss on the male brain in millions of bits')
    w = primary['weight_bits']/1e6
    totals = [primary[k+'_bits']/1e6 for k in MODELS]
    ax.barh(range(len(labels)),[x-w for x in totals],color=teal,height=.58,label='Presence or absence')
    ax.barh(range(len(labels)),[w]*len(labels),left=[x-w for x in totals],
            color='#AEC5CE',height=.58,label='Positive synapse counts')
    ax.axhline(1.5,color=slate,lw=.7,ls=':')
    for i,x in enumerate(totals):
        ax.text(x+3,i,f'{x:.2f}',va='center',fontweight='bold')
    save(fig,ax,'transfer.png',2)
    plot_regions(regions,palette)

    table=['| Male panel | Pairs | Uniform | Region | Saving |','| :--- | ---: | ---: | ---: | ---: |']
    for i,s,name in [(0,'all','All shared regions'),(1,'all','Optic regions'),(2,'all','Other brain regions'),
                     (0,'matched','Both endpoints matched')]:
        r=scores[i,s]
        table.append(f"| {name} | {r['male_pairs']:,} | {r['uniform_bits']/1e6:.3f} | "
                     f"{r['region_bits']/1e6:.3f} | {r['saving_pct']:.2f}% |")
    low,high = (fn(regions,key=lambda x:x['saving_pct']) for fn in (min,max))
    p = primary
    gap=saving(p['region_intensity'],p['male_pairs'])
    calibration=(f'the expected number of connections fell at least {math.floor(gap*10)/10:.1f}% '
                 'short of the observed count' if gap>0 else
                 'the rate sum alone does not establish whether the expected count was too low')
    controls = [r['region'] for r in regions if r['coarse_bits']<r['region_bits']]
    return dict(**{k:meta[k] for k in ('male_nodes','male_raw_contacts','male_fine','male_coarse',
                'male_self_contacts','donor_sets','female_regions')},
                male_pairs=p['male_pairs'],male_synapses=p['male_synapses'],male_dyads=p['dyads'],
                train_pairs=p['female_pairs'],train_synapses=p['female_synapses'],
                transfer_table='\n'.join(table),transfer_change=direction(p['saving_pct']),
                side_change=direction(p['over_side_pct']),broad_change=direction(p['coarse_saving_pct']),
                weight_change=direction(p['weight_saving_pct']),calibration=calibration,
                transfer_mbit=p['region_bits']/1e6,
                transfer_null=p['uniform_bits']/1e6,transfer_bpp=p['region_bits_per_pair'],
                transfer_null_bpp=p['uniform_bits']/p['male_pairs'],
                transfer_weight=w,prior_weight=p['prior_weight_bits']/1e6,
                male_rate=p['region_intensity']/1e6,
                matched_pct=100*meta['male_fine']/meta['male_nodes'],
                n_roi=len(regions),n_optic=sum(r['family']==1 for r in regions),
                n_other=sum(r['family']==2 for r in regions),
                better_weight=sum(r['weight_saving_pct']>0 for r in regions),
                better_uniform=sum(r['saving_pct']>0 for r in regions),
                better_side=sum(r['over_side_pct']>0 for r in regions),
                coarse_wins=', '.join(controls) if controls else 'no individual region',
                weakest=low['region'],weak_gain=low['saving_pct'],strongest=high['region'],strong_gain=high['saving_pct'])


if __name__=='__main__':
    from report import panel,save,ink,pale,teal,ochre,slate
    print(transfer_results(panel,save,(ink,pale,teal,ochre,slate)))
