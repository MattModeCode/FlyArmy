"""All reported measurements flow from the validated files and fold scores."""
import csv
import json
from pathlib import Path
import matplotlib.pyplot as plt

R = Path('results')
D = json.loads((R/'data.json').read_text())
E = json.loads((R/'supplement.json').read_text())
FOLDS = list(csv.DictReader((R/'heldout.csv').read_text().splitlines()))
NAMES = {
    'm0.fly':'Uniform',
    'm1.fly':'Degrees',
    'm2.fly':'Add types',
    'm3.fly':'Add side',
    'm4.fly':'Add region',
    'm2-fine.fly':'All types',
    'm3-fine.fly':'All types + side',
    'm4-fine.fly':'All types + side + region',
    'm4-region.fly':'Degrees + region only',
}


def collect():
    rows = []
    for line in csv.DictReader((R/'archives.csv').read_text().splitlines()):
        f = line['file']
        scores = [x for x in FOLDS if (x['level'],x['cutoff']) == (line['level'],line['cutoff'])]
        if (sorted(int(x['fold']) for x in scores) != list(range(5)) or
            sum(int(x['test_dyads']) for x in scores) != D['nodes']**2 or
            sum(int(x['test_pairs']) for x in scores) != D['pairs'] or
            any(int(x['test_pairs'])+int(x['train_pairs']) != D['pairs'] for x in scores)):
            raise ValueError('incomplete test coverage')
        bits = {k:int(line[k]) for k in ('rule_bits','residual_bits','total_bits')}
        loss = sum(float(x['total_bits']) for x in scores)
        row = dict(model=NAMES[f],file=f, **bits,
                   bits_per_pair=bits['total_bits']/D['pairs'],
                   saved_pct=100*(1-bits['total_bits']/(rows[0]['total_bits'] if rows else bits['total_bits'])),
                   rules_pct_dm6=100*bits['rule_bits']/D['capacity_bits'],
                   cv_bits=loss,cv_bits_per_pair=loss/D['pairs'],
                   cv_topology_bits=sum(float(x['topology_bits']) for x in scores),
                   cv_weight_bits=sum(float(x['weight_bits']) for x in scores))
        rows.append(row)
    if [r['file'] for r in rows] != list(NAMES):
        raise ValueError('unexpected models')
    with (R/'results.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        for row in rows:
            w.writerow({k:round(x,6) if isinstance(x,float) else x for k,x in row.items()})
    return rows


ink, pale, teal, ochre, slate = '#122E41','#DCE5E9','#00766B','#BE5408','#506879'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':ink,'axes.labelcolor':slate,
                     'xtick.color':slate,'ytick.color':ink,'font.size':12})


def panel(labels, limits, ticks, xlabel):
    fig, ax = plt.subplots(figsize=(10,4.25))
    fig.subplots_adjust(left=.225, right=.955, top=.825, bottom=.185)
    ax.set(xlim=limits, ylim=(len(labels)-.44,-.56), xticks=ticks, yticks=range(len(labels)), yticklabels=labels)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=8)
    ax.set_axisbelow(True)
    ax.grid(axis='x',color=pale,linewidth=.85)
    ax.set_xlabel(xlabel, labelpad=8, fontsize=12)
    return fig,ax


def save(fig, ax, name, cols):
    ax.legend(frameon=False, loc='lower left', ncols=cols, bbox_to_anchor=(0,1.025),
              borderaxespad=0, handlelength=1.3, handletextpad=.5, columnspacing=1.6)
    fig.savefig(R/name, dpi=210, facecolor='white',metadata={'Software':'Matplotlib'})
    plt.close(fig)


def figures(rows):
    main = rows[:5]
    labels = ['Uniform','Degrees','+ Cell type','+ Side','+ Region']
    fig, ax = panel(labels,(0,245),range(0,226,50),'File size in millions of bits')
    base = [0.]*5
    for key,label,c in [('rule_bits','Rules',ochre),('residual_bits','Residual',teal)]:
        lengths = [x[key]/1e6 for x in main]
        ax.barh(range(5),lengths,left=base,height=.59,color=c,label=label)
        base = [a+b for a,b in zip(base,lengths)]
    for i,x in enumerate(base):
        ax.text(x+2.8,i,f'{x:.2f}',va='center',fontweight='bold')
    save(fig,ax,'lengths.png',2)

    labels += ['Degrees + region']
    fig, ax = panel(labels,(8.5,15.35),range(9,16),'Held-out bits per observed pair, including absent-pair costs')
    for i in range(6):
        a = (main[i] if i<5 else rows[-1])['cv_bits_per_pair']
        b = rows[i+3]['cv_bits_per_pair'] if 2<=i<5 else None
        if b:
            ax.plot([a,b],[i,i],color='#A8BBC4',lw=2,zorder=1)
            ax.scatter(b,i,s=74,marker='D',color=ochre,zorder=3,label='Unpooled types' if i==2 else '')
            ax.text(b+(.16 if b>a else -.16),i,f'{b:.2f}',ha='left' if b>a else 'right',
                    va='center',color=ochre,fontsize=11)
        c = teal if i!=5 else ink
        ax.scatter(a,i,s=86,color=c,zorder=3,marker='o' if i!=5 else 's',
                   label='Main series' if i==0 else 'Region control' if i==5 else '')
        left = b and b>a
        ax.text(a+(-.16 if left else .16),i,f'{a:.2f}',ha='right' if left else 'left',
                va='center',color=c,fontweight='bold',fontsize=11)
    save(fig,ax,'prediction.png',3)


def publish(rows):
    base, degree, types, side, best = rows[:5]
    fine = rows[7]
    control = rows[8]
    if min(rows,key=lambda r:r['total_bits'])!=best or min(rows,key=lambda r:r['cv_bits'])!=best:
        raise ValueError('revisit interpretation, model ranking changed')
    archive = next(x for x in csv.DictReader((R/'archives.csv').read_text().splitlines()) if x['file']==best['file'])
    total = best['total_bits']
    table = ['| Model | Rules | Residual | File | Test |','| :--- | ---: | ---: | ---: | ---: |']
    for r in rows:
        table.append('| '+r['model']+' | '+' | '.join(f'{r[k]/1e6:.3f}' for k in
                     ('rule_bits','residual_bits','total_bits','cv_bits'))+' |')
    by_fold = {(x['level'],x['fold']):float(x['total_bits']) for x in FOLDS if x['cutoff']=='16'}
    wins = sum(all(by_fold[str(i),str(f)]<by_fold[str(i-1),str(f)] for i in range(1,5)) for f in range(5))
    stats = {**D, **best, **E,
             'table':'\n'.join(table), 'models':len(rows), 'file_mb':total/8e6,
             'baseline':base['total_bits'], 'reduction':base['total_bits']-total,
             'file_mbits':total/1e6, 'residual_pct':100*best['residual_bits']/total,
             'rule_mbits':best['rule_bits']/1e6, 'residual_mbits':best['residual_bits']/1e6,
             'degree_saving':100*(1-total/degree['total_bits']),
             'singles_pct':D['singles']*100/D['pairs'], 'dyads':D['nodes']**2,
             'fine_cost':fine['total_bits']-total,'fine_rules':fine['rule_bits'],
             'fine_gain':best['residual_bits']-fine['residual_bits'],
             'rule_increase':fine['rule_bits']-best['rule_bits'],
             'direct_gain':(base['residual_bits']-best['residual_bits']),
             'cv_null':base['cv_bits']/1e6, 'cv_deg':degree['cv_bits']/1e6, 'cv_main':best['cv_bits']/1e6,
             'cv_control':control['cv_bits']/1e6,'cv_weight':best['cv_weight_bits']/1e6,
             'cv_improvement':100*(1-best['cv_bits']/base['cv_bits']), 'wins':wins,
             'fine_rate':sum(float(x['expected_intensity']) for x in FOLDS if x['level']=='4' and x['cutoff']=='1')/1e6,
             'main_rate':sum(float(x['expected_intensity']) for x in FOLDS if x['level']=='4' and x['cutoff']=='16')/1e6,
             'observed':D['pairs']/1e6,
             'ideal_topology':float(archive['ideal_topology_bits']),
             'overhead':int(archive['topology_bits'])-float(archive['ideal_topology_bits']),
             'extra_pct':100*D['multiregion']/D['pairs'],
             'main_classes':int(list(csv.DictReader((R/'archives.csv').read_text().splitlines()))[2]['source_groups']),
             'new_rules':best['rule_bits']-base['rule_bits']}
    stats.update({k:int(archive[k]) for k in ['topology_bits','weight_bits','label_bits','block_bits',
                 'id_bits','header_bits','degree_bits','histogram_bits','source_groups','target_groups','occupied_blocks']})
    from transfer_report import transfer_results
    stats.update(transfer_results(panel,save,(ink,pale,teal,ochre,slate)))
    for name in ('paper','summary'):
        body = Path(name+'.template.md').read_text().format(**stats)
        (R/(name+'.md')).write_text(body)
    from typeset import render
    render((R/'paper.md').read_text(),total)


if __name__=='__main__':
    rows=collect()
    figures(rows)
    publish(rows)
