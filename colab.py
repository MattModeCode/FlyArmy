"""Package the exact sources in a readable, standalone Jupyter notebook."""
import json
from pathlib import Path

SOURCES = ['reproduce.sh', 'requirements.txt', 'sources.tsv', 'pipeline.py',
           'prepare.py', 'graph.hpp', 'coding.hpp', 'topology.hpp', 'archive.hpp', 'codec.cpp',
           'predict.cpp', 'tests.py', 'report.py', 'typeset.py', 'paper.template.md',
           'summary.template.md', 'male-sources.tsv', 'transfer.py', 'transfer_fit.cpp',
           'transfer_score.cpp', 'test_transfer.py', 'transfer_report.py','transfer-plan.md']


def pack():
    cells = []
    def add(kind, source):
        cell = dict(cell_type=kind, id=f'fly-{len(cells)}', metadata={},
                    source=source.splitlines(keepends=True))
        if kind=='code':
            compile(source, 'FlyWire.ipynb', 'exec')
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    add('markdown', '''# FlyWire compression and transfer to the male CNS
Choose **Run all** in a fresh Colab runtime. CPU is sufficient on a GPU instance.
The notebook creates a separate directory, installs local packages and downloads the pinned
public FlyWire v783, MaleCNS v1.0 and UCSC dm6 files. No repository login, Drive mount or external
data upload is needed. See the final cell for output paths. FlyWire data are
[CC BY-NC 4.0](https://home.flywire.ai/guidelines). The [Janelia MaleCNS](https://male-cns.janelia.org/download/) data are CC BY.
The paper includes credits and limitations.''')
    add('code', '''from pathlib import Path
import subprocess
import tempfile
project = Path(tempfile.mkdtemp(prefix="flyarmy-", dir=Path.cwd()))
print(project)''')
    for name in SOURCES:
        body = Path(name).read_text()
        add('code', f'''# {name}
_ = (project / "{name}").write_text(r\'\'\'{body}\'\'\', encoding="utf-8")''')
    add('markdown', '## Reproduce and verify all results')
    add('code', '''subprocess.run(["bash", "reproduce.sh"], cwd=project, check=True)
print((project / "results/summary.md").read_text())
print((project / "work/runtime.json").read_text())
print("Paper", project / "output/pdf/flywire.pdf")
print("Tables and figures", project / "results")
print("Archives", project / "work/archives")''')
    doc = dict(nbformat=4,nbformat_minor=5,cells=cells,
               metadata=dict(kernelspec=dict(name='python3',display_name='Python 3',language='python')))
    Path('FlyWire.ipynb').write_text(json.dumps(doc,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':
    pack()
