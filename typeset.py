"""Lay out the study's Markdown sections and check the resulting PDF."""
from pathlib import Path
import re
from html import escape

import matplotlib
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

OUT = Path('output/pdf/flywire.pdf')
WIDTH, HEIGHT, MARGIN = 612, 792, 47
COLUMN = WIDTH - 2*MARGIN
INK, TEAL, MUTED, RULE = map(HexColor, ['#122E41','#00675E','#405A69','#BFCCD0'])


def text(c, x, y, content, font='Sans', size=10, colour=INK, right=False):
    c.setFillColor(colour)
    c.setFont(font,size)
    (c.drawRightString if right else c.drawString)(x,y,content)


def table(c, y, block, scale):
    rows = [[x.strip() for x in s.strip('|').split('|')] for s in block.splitlines()]
    del rows[1]
    pitch=20.5*scale
    stops=[MARGIN+6, MARGIN+255, MARGIN+343, MARGIN+430, WIDTH-MARGIN-6]
    highlight=1 if rows[0][0]=='Male panel' else 5
    for i,row in enumerate(rows):
        y -= pitch
        if not c:
            continue
        if i in (0,highlight):
            c.setFillColor(INK if i==0 else HexColor('#E1F2ED'))
            c.rect(MARGIN,y,COLUMN,pitch,fill=1,stroke=0)
        elif i in (6,9):
            c.setStrokeColor(RULE)
            c.line(MARGIN,y+pitch,WIDTH-MARGIN,y+pitch)
        for j,cell in enumerate(row):
            text(c,stops[j],y+.31*pitch,cell,'SansB' if i in (0,highlight) else 'Sans',
                 10*scale, HexColor('#FFFFFF') if not i else TEAL if i==highlight else INK, j>0)
    return y-7


def layout(c, section, number, scale):
    y=HEIGHT-61
    for block in section.strip().split('\n\n'):
        if block.startswith('|'):
            y=table(c,y,block,scale)
            continue
        if block.startswith('!['):
            image_path=Path('results') / block.split('](')[1][:-1]
            w=COLUMN*min(1,scale)
            h=(.525 if image_path.name=='regions.png' else .425)*w
            y-=h
            if c:
                c.drawImage(str(image_path),(WIDTH-w)/2,y,w,h)
            y-=5
            continue
        font, size, leading, space, colour = 'Sans',10.5,15.1,9,INK
        if block.startswith('# '):
            block=block[2:]
            font,size,leading,space='SerifB', (29 if number==1 else 23), (34 if number==1 else 28),15
        elif block.startswith('## '):
            block=block[3:]
            y-=7*scale
            font,size,leading,space,colour='SansB',13,16,6,TEAL
        elif block.startswith('**Figure') or block.startswith('**Table'):
            size, leading, colour=9.6,13.6,MUTED
        elif block.startswith('[') or block.startswith('FlyWire Consortium'):
            size, leading, space=9.25,12.2,4
        elif block.startswith('**L =') or block.startswith('**q('):
            size,colour=10,TEAL
        markup=re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>',escape(block))
        markup=re.sub(r'\[([^]]+)\]\((https?://[^)]+)\)',
                      r'<a href="\2" color="#00675E"><u>\1</u></a>',markup)
        if number == 1 and font=='SerifB':
            markup=markup.replace('a fruit fly', '<br/>a fruit fly')
        p=Paragraph(markup,ParagraphStyle('study',fontName=font,fontSize=size*scale,
                                          leading=leading*scale,textColor=colour,splitLongWords=False))
        _,height=p.wrap(COLUMN,HEIGHT)
        y-=height
        if c:
            p.drawOn(c,MARGIN,y)
        y-=space*scale
    return y


def render(source,total):
    fonts = Path(matplotlib.get_data_path())/'fonts/ttf'
    for name,stem in [('Sans','Sans'),('SansB','Sans-Bold'),('SerifB','Serif-Bold')]:
        pdfmetrics.registerFont(TTFont(name,str(fonts/f'DejaVu{stem}.ttf')))
    pdfmetrics.registerFontFamily('Sans',normal='Sans',bold='SansB')
    OUT.parent.mkdir(exist_ok=True,parents=True)
    c=Canvas(str(OUT),pagesize=(WIDTH,HEIGHT),pageCompression=1,invariant=1)
    c.setTitle(source.splitlines()[0][2:])
    c.setAuthor('FlyArmy')
    sections=source.split('<!-- page -->')
    for number,section in enumerate(sections,1):
        title=section.strip().splitlines()[0][2:]
        scale=next((x/100 for x in range(104,83,-1) if layout(None,section,number,x/100)>43),None)
        if not scale:
            raise ValueError(f'section {number} overflows the page')
        c.bookmarkPage(str(number))
        c.addOutlineEntry(title,str(number))
        text(c,MARGIN,HEIGHT-35,'FlyWire v783   /   MaleCNS v1.0','SansB',9,TEAL)
        text(c,WIDTH-MARGIN,HEIGHT-35,'Connectome coding and prediction','Sans',9,MUTED,True)
        c.setStrokeColor(RULE)
        c.setLineWidth(.65)
        for y in (HEIGHT-45,39):
            c.line(MARGIN,y,WIDTH-MARGIN,y)
        bottom=layout(c,section,number,scale)
        print(f'Page {number}  scale {scale:.2f}  bottom {bottom:.0f}')
        text(c,MARGIN,24,'Adult Drosophila melanogaster','Sans',8.5,MUTED)
        text(c,WIDTH-MARGIN,24,f'{number}  /  {len(sections)}','SansB',8.5,TEAL,True)
        c.showPage()
    c.save()
    pdf=PdfReader(OUT)
    bodies=[p.extract_text() for p in pdf.pages]
    if len(bodies)!=len(sections) or f'{total:,}' not in bodies[0] or any(len(t)<550 for t in bodies):
        raise ValueError('incomplete PDF')
