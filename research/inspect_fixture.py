"""Read-only inspection of the supplied synthetic ksTFL fixture. No R execution.
Usage: python inspect_fixture.py /path/to/fixture-directory
"""
import hashlib, json, re, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
p = Path(sys.argv[1])
files = ['09b_table_ae_complex_periods.docx','a308212ac3efae22.json','0001_01d0b716c43d77bf.json','09b_table_ae_complex_periods.R']
for name in files:
    print(name, hashlib.sha256((p/name).read_bytes()).hexdigest())
meta=json.loads((p/files[1]).read_text()); data=json.loads((p/files[2]).read_text())
spec=meta['table_spec_01d0b716c43d77bf']; assert spec['dataRef']==['0001_01d0b716c43d77bf']
assert set(map(len,data.values()))=={24}; assert len(data)==9
assert sum(c['isVisible'] for c in spec['columns'].values())==8
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
with zipfile.ZipFile(p/files[0]) as z: root=ET.fromstring(z.read('word/document.xml'))
tables=root.findall('.//w:tbl',ns); assert len(tables)==2
rows=[]; spacer=0; headers=0
for t in tables:
    tr=t.findall('w:tr',ns); grid=t.findall('w:tblGrid/w:gridCol',ns)
    print('physical rows/grid/merge elements:',len(tr),len(grid),len(t.findall('.//w:gridSpan',ns)))
    assert len(grid)==8
    for row in tr:
        cells=[''.join(n.text or '' for n in c.findall('.//w:t',ns)) for c in row.findall('w:tc',ns)]
        if row.find('w:trPr/w:tblHeader',ns) is not None: headers+=1; continue
        if not any(cells): spacer+=1; continue
        rows.append(cells)
assert len(rows)==24 and headers==6 and spacer==4
cols=['TRTP_N','TRTP_E','FUP_N','FUP_E','TOTAL_N','TOTAL_E']
for i,r in enumerate(rows):
    assert r[-6:]==[str(data[c][i]) for c in cols], (i,r)
obs=[]
for i in range(24):
    for c in cols:
        v=data[c][i]
        if c.endswith('_N'):
            m=re.fullmatch(r'(\d+) \(([\d.]+)%\)',v); assert m
            obs.extend([int(m[1]),m[2]])
        else: obs.append(v)
assert len(obs)==216
assert data['SOC_GROUP'][21]=='Nervous system disorders' and data['TERM'][21]=='Dizziness'
print('Matched measure-bearing cells:',len(rows)*6,'candidate typed observations:',len(obs),'headers:',headers,'spacers:',spacer)
print('Top-level subject counts:',data['TRTP_N'][0],data['FUP_N'][0],data['TOTAL_N'][0])
print('PASS: fixture structural inspection only; not a parser or clinical validation.')
