"""Draw aligned throughput and latency panels from the published results CSV."""
import csv,math,sys
from pathlib import Path
from html import escape
from aggregate import cs,tests,modes

Q,P,T='#006d72','#465ac1','#ba481f'
INK,MUTED,GRID='#142c43','#4d6277','#d8e2e6'
def text(x,y,v,size=18,fill=INK,anchor='start',weight=400):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(v))}</text>'
def line(x,y,x2,y2,stroke=GRID,w=1):
    return f'<path d="M{x} {y} L{x2} {y2}" stroke="{stroke}" stroke-width="{w}"/>'
def panel(x,y,name,rows,top,lo,hi):
    W,H=710,413
    L,R=66,W-34
    def px(i):return round(L+i*(R-L)/(len(cs)-1),2)
    def qy(v):return round(199-114*v/1e6/top,2)
    def ly(v):return round(363-124*(math.log10(v)-lo)/(hi-lo),2)
    peak=max(rows,key=lambda a:a['qps'])
    ipeak=rows.index(peak)
    a=[f'<g transform="translate({x} {y})">',f'<rect width="{W}" height="{H}" rx="11" fill="#fff" stroke="{GRID}"/>',
       text(20,34,name,24,INK,'start',700),text(W-22,33,f"Peak  {peak['qps']:,.0f}  @  {int(peak['connections']):,}",20,Q,'end',600),
       text(20,66,'Million QPS',17,Q,'start',600),text(20,226,'Tail latency · ms · log scale',17,MUTED,'start',600)]
    a.append(f'<rect x="{px(ipeak)-8}" y="81" width="16" height="118" fill="#e6f4f3"/>')
    for j in range(4):
        v=top*j/3
        t=qy(v*1e6)
        a.extend([line(L,t,R,t),text(L-10,t+6,format(v,'.2g'),16,MUTED,'end')])
    for k in range(lo,hi+1):
        t=ly(10**k)
        a.extend([line(L,t,R,t),text(L-10,t+6,format(10**k,'g'),16,MUTED,'end')])
    for i,c in enumerate(cs):
        if i%2==0:
            a.extend([line(px(i),85,px(i),199,'#e6ecf0'),line(px(i),239,px(i),363,'#e6ecf0')])
        a.append(text(px(i),391,c,17,INK,'middle'))
    for field,f,color in [('qps',qy,Q),('p99_ms',ly,P),('p99_9_ms',ly,T)]:
        pts=[(px(i),f(r[field])) for i,r in enumerate(rows)]
        path=' '.join(f'{p},{v}' for p,v in pts)
        dash=' stroke-dasharray="7 4"' if color==P else ''
        a.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round"{dash}/>')
        for i,(p,v) in enumerate(pts):
            title=f'<title>{name} · {cs[i]} connections · '+(f"{rows[i][field]:,.0f} QPS" if color==Q else f"{'P99' if color==P else 'P99.9'} {rows[i][field]:.3f} ms")+'</title>'
            if color==P:
                a.append(f'<rect x="{p-4}" y="{v-4}" width="8" height="8" fill="{color}">{title}</rect>')
            else:
                r=6 if color==Q and i==ipeak else 3.8
                a.append(f'<circle cx="{p}" cy="{v}" r="{r}" fill="{color}" stroke="white" stroke-width="1.2">{title}</circle>')
    return '\n'.join(a+['</g>'])
def draw(data,root):
    for op,size in tests:
        sub=[r for r in data if r['command']==op.upper() and int(r['value_bytes'])==size]
        top=1.5*math.ceil(max(r['qps'] for r in sub)/1.5e6)
        lo=math.floor(math.log10(min(r['p99_ms'] for r in sub)))
        hi=math.ceil(math.log10(max(r['p99_9_ms'] for r in sub)))
        description=op.upper()+'   /   '+'128 B'
        items=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1480 1404" width="1480" height="1404" font-family="Arial,DejaVu Sans,sans-serif" role="img"><title>{description} · Median throughput and tail latency by connection count</title>',
               '<rect width="1480" height="1404" fill="#f3f7f9"/>',text(24,47,description,31,INK,'start',700),text(311,46,'10M keys   /   16 cores   /   3 runs per point',21,MUTED)]
        for j,(s,color) in enumerate([('QPS',Q),('P99',P),('P99.9',T)]):
            x=1052+j*134
            items.extend([line(x,39,x+32,39,color,4),text(x+41,46,s,20,color,'start',700)])
        for i,(mode,name) in enumerate(modes.items()):
            rows=sorted([r for r in sub if r['mode']==mode],key=lambda r:r['connections'])
            assert [r['connections'] for r in rows]==cs
            items.append(panel(20+730*(i%2),74+430*(i//2),name,rows,top,lo,hi))
        items.append(text(740,1383,'Total connections · equally spaced categories · peak selected by median QPS',20,MUTED,'middle'))
        items.append('</svg>')
        (root/f'{op}-{size}.svg').write_text('\n'.join(items)+'\n')
if __name__=='__main__':
    root=Path(sys.argv[1] if len(sys.argv)>1 else '.')
    data=[{k:(v if k in ('command','mode') else float(v)) for k,v in r.items()} for r in csv.DictReader((root/'results.csv').open())]
    draw(data,root)
