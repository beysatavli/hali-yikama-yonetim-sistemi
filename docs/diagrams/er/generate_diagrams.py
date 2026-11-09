from pathlib import Path
import json, html, subprocess, csv, hashlib, zipfile, shutil
from collections import Counter
from pypdf import PdfReader, PdfWriter

import argparse
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--source',type=Path,default=ROOT/'kaynak_ER_diyagrami.pgerd')
parser.add_argument('--output',type=Path,default=ROOT/'generated')
args=parser.parse_args()
SOURCE=args.source.resolve()
OUT=args.output.resolve()
OUT.mkdir(parents=True,exist_ok=True)
raw=json.loads(SOURCE.read_text())
nodes=next(l['models'] for l in raw['data']['layers'] if l['type']=='diagram-nodes')
tables={n['otherInfo']['data']['name']:n['otherInfo']['data'] for n in nodes.values()}
oid_names={t['oid']:name for name,t in tables.items()}
relations=[]
for child,t in sorted(tables.items()):
    unique_sets=[]
    for key in ('primary_key','unique_constraint'):
        for u in t.get(key,[]):unique_sets.append({c['column'] for c in u['columns']})
    column_map={c['name']:c for c in t['columns']}
    for fk in t.get('original_foreign_keys',[]):
        local=[c['local_column'] for c in fk['columns']]
        remote=[c['referenced'] for c in fk['columns']]
        parent=fk['reftab']
        assert parent in tables,(child,parent)
        assert len(local)==len(remote)>0
        assert all(c in column_map for c in local)
        assert all(c in {col['name'] for col in tables[parent]['columns']} for c in remote)
        optional=not all(column_map[c].get('attnotnull',False) for c in local)
        one_child=any(u and u.issubset(set(local)) for u in unique_sets)
        relations.append(dict(id=f'F{len(relations)+1:02}',parent=parent,child=child,
            local=local,remote=remote,name=fk['name'],
            parent_card='0..1' if optional else '1',child_card='0..1' if one_child else '0..N'))

GROUPS=[
 ('01_kullanici_firma_personel','Kullanıcı, firma ve personel',
  ['users','roles','user_roles','vendors','vendor_staff','vendor_staff_roles'],[]),
 ('02_bolge_adres','Bölgeler, müşteri adresleri ve hizmet alanları',
  ['cities','districts','addresses','vendor_service_areas'],['users','vendors']),
 ('03_hizmet_tarife','Hizmet katalogları ve firma tarifeleri',
  ['carpet_types','stain_types','extra_services','vendor_carpet_prices','vendor_stain_prices','vendor_extra_service_prices'],['vendors']),
 ('04_hali_siparis','Halı kartı ve sipariş ilişkileri',
  ['carpets','orders','order_items','order_addresses','order_item_extra_services'],['users','vendors','carpet_types','extra_services']),
 ('05_kontrol_kanit_ai','Fiziksel kontrol, leke, hasar, fotoğraf ve AI',
  ['carpet_inspections','carpet_stains','carpet_damages','media_files','carpet_photos','carpet_observation_photos','ai_analyses'],['order_items','users','carpet_types','stain_types']),
 ('06_teklif_odeme','Teklif, müşteri kararı ve ödeme',
  ['quotes','quote_items','quote_decisions','payments','payment_events'],['orders','order_items','carpet_inspections','extra_services','users']),
 ('07_arac_randevu','Araç, müsaitlik ve randevular',
  ['vehicles','vendor_time_slots','appointments'],['vendors','orders','order_addresses','users'])
]
assert set(tables)==set().union(*(set(core) for _,_,core,_ in GROUPS))
PALETTE=['#dbeafe','#dcfce7','#fef3c7','#ede9fe','#cffafe','#ffe4e6','#ffedd5']
colors={name:PALETTE[i] for i,(_,_,core,_) in enumerate(GROUPS) for name in core}

def q(s):return json.dumps(str(s),ensure_ascii=False)
def esc(s):return html.escape(str(s),quote=True)
def node_html(name,mode='full',boundary=False):
    t=tables[name]
    primary={c['column'] for p in t.get('primary_key',[]) for c in p['columns']}
    foreign={c['local_column'] for fk in t.get('original_foreign_keys',[]) for c in fk['columns']}
    incoming={c for r in relations if r['parent']==name for c in r['remote']}
    cols=t['columns']
    if boundary:cols=[c for c in cols if c['name'] in primary|foreign|incoming]
    if mode=='overview':cols=[c for c in cols if c['name'] in primary]
    color='#f1f5f9' if boundary else colors[name]
    title=name+(' · referans' if boundary else '')
    rows=[f'<TR><TD COLSPAN="3" BGCOLOR="{color}" CELLPADDING="9"><B>{esc(title)}</B></TD></TR>']
    for c in cols:
        n=c['name']
        flags='/'.join(x for x,b in [('PK',n in primary),('FK',n in foreign)] if b) or ' '
        dtype=c.get('displaytypname') or c['typname']
        dtype=dtype.replace('character varying','varchar').replace('timestamp with time zone','timestamptz')
        required=' *' if c.get('attnotnull') else ''
        rows.append(f'<TR><TD ALIGN="LEFT"><FONT COLOR="#2563eb">{esc(flags)}</FONT></TD><TD ALIGN="LEFT">{esc(n)}</TD><TD ALIGN="LEFT"><FONT COLOR="#475569">{esc(dtype+required)}</FONT></TD></TR>')
    return '<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="5" COLOR="#94a3b8">'+''.join(rows)+'</TABLE>>'

def render(stem,title,core,boundary=(),mode='full',all_edges=False):
    selected=set(core)|set(boundary)
    relevant=[r for r in relations if r['parent'] in selected and r['child'] in selected
              and (all_edges or r['parent'] in core or r['child'] in core)]
    legend='PK: birincil anahtar  |  FK: yabancı anahtar  |  *: NOT NULL'
    legend+='\n1: tek kayıt  |  0..1: isteğe bağlı tek kayıt  |  0..N: sıfır veya çok kayıt'
    subtitle='36 tablo · 74 FK bağıntısı · Kaynak: yüklenen .pgerd dosyası' if mode=='overview' else f'{len(selected)} tablo · {len(relevant)} FK bağıntısı · Gri kutular: diğer bölümlere referans'
    lines=['digraph ER {',
      'graph [rankdir=LR, bgcolor="white", pad="0.4", nodesep="0.5", ranksep="1.0", splines=spline, overlap=false, outputorder=edgesfirst, fontname="DejaVu Sans", fontsize=18, labelloc=t, label='+q(title+'\n'+subtitle+'\n\n'+legend)+'];',
      'node [shape=plain, fontname="DejaVu Sans", fontsize=11];',
      'edge [color="#334155", penwidth=1.45, arrowsize=0.6, dir=none, fontname="DejaVu Sans", fontsize=9, labelfontname="DejaVu Sans", labelfontsize=11, labeldistance=2.0, labelangle=28];']
    for name in sorted(selected):
        lines.append(f'{q(name)} [label={node_html(name,mode,name in boundary)}];')
    for r in relevant:
        label=r['id']
        if mode!='overview':
            label+='\n'+', '.join(r['local'])
        tip=f"{r['child']}({', '.join(r['local'])}) → {r['parent']}({', '.join(r['remote'])})"
        lines.append(f'{q(r["parent"])} -> {q(r["child"])} [label={q(label)},taillabel={q(r["parent_card"])},headlabel={q(r["child_card"])},tooltip={q(tip)}];')
    lines.append('}')
    dot=OUT/(stem+'.dot');dot.write_text('\n'.join(lines))
    for fmt in ['svg','png','pdf']:
        p=subprocess.run(['dot','-T'+fmt,'-Gdpi=120',str(dot),'-o',str(OUT/(stem+'.'+fmt))],text=True,capture_output=True)
        if p.returncode:raise RuntimeError(p.stderr)
        if p.stderr:print(stem,fmt,p.stderr.strip())
    return relevant

overview=render('00_genel_er','Akıllı Halı Yıkama — Genel ER Diyagramı',set(tables),mode='overview',all_edges=True)
assert len(overview)==74
for stem,title,core,boundary in GROUPS:render(stem,title,set(core),set(boundary))

# Detaylı bütün şema: yakınlaştırılabilir vektör dosyası ve PDF.
render('08_tam_sema','Akıllı Halı Yıkama — Tam Şema',set(tables),mode='full',all_edges=True)
pdf=PdfWriter()
for stem in ['00_genel_er']+[g[0] for g in GROUPS]:
    pdf.append(str(OUT/(stem+'.pdf')))
with (OUT/'ER_Diyagramlari.pdf').open('wb') as f:pdf.write(f)

with (OUT/'iliski_listesi.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.writer(f)
    writer.writerow(['Kod','Ana tablo','Ana kolonlar','Ana uç','Bağlı tablo','FK kolonları','Bağlı uç','FK kısıtı'])
    for r in relations:writer.writerow([r['id'],r['parent'],', '.join(r['remote']),r['parent_card'],r['child'],', '.join(r['local']),r['child_card'],r['name']])

source_hash=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
facts=dict(source=SOURCE.name,sha256=source_hash,table_count=len(tables),foreign_key_count=len(relations),tables=sorted(tables),relations=relations,missing_from_source=['refunds'])
(OUT/'schema_manifest.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2))
shutil.copy2(SOURCE,OUT/'kaynak_ER_diyagrami.pgerd')

readme='''# Halı yıkama veritabanı — ER diyagramları

Bu görseller, kullanıcının yüklediği `ER diyagramı.pgerd` dosyasındaki şema metadata'sından programatik olarak üretilmiştir. Gerçek veritabanı verisi içermez. Öğrencinin kendi hazırladığı yerleşimi ve tablo/ilişki adlarını kaynak olarak kullanır; yerleşim Graphviz ile yeniden düzenlenmiştir.

## Açılacak dosyalar

- **ER_Diyagramlari.pdf:** genel şema ve yedi bölümün bir araya getirildiği 8 sayfalık vektör PDF. Yazılar yakınlaştırıldığında net kalır.
- **00_genel_er.svg / .png:** 36 tablo ve 74 yabancı anahtarın genel görünümü. Genel görünüm kutularında yalnızca PK alanları listelenir; ayrıntılar bölüm dosyalarındadır.
- **01–07:** okunaklı bölüm görselleri (SVG, PNG, PDF) ve yeniden üretim için DOT kaynakları.
- **08_tam_sema.svg / .pdf:** tüm sütunları ve bütün 74 FK'yi gösteren büyük şema; yakınlaştırarak kullanın.
- **iliski_listesi.csv:** her çizginin alanları ve kardinalitesi.
- **kaynak_ER_diyagrami.pgerd:** kullanıcıdan gelen özgün pgAdmin diyagram dosyası.

## Çizgiler nasıl okunur?

- **PK:** birincil anahtar. **FK:** yabancı anahtar. **\*:** NOT NULL alan.
- Her çizgi bir FK kısıtıdır; çok sütunlu FK tek çizgi olarak çizilir.
- Çizgideki **F01…F74** kodu ilişki listesinde aynı FK'yi bulmanızı sağlar.
- Ana tablonun yanındaki **1**, bağlı kaydın bir ana kayda bağlanmasını ifade eder. FK nullable ise ana uç **0..1** olarak gösterilir.
- Bağlı tablonun yanındaki **0..N**, ana kayda sıfır veya birden fazla kayıt bağlanabilmesini ifade eder.
- Bağlı FK kolonları bir UNIQUE/PK anahtarı içeriyorsa bağlı uç **0..1** olur. Örneğin `quotes → quote_decisions` böyle çizilmiştir.
- Bir ebeveynin mutlaka bir çocuğu olmasını sağlayan ayrıca bir kural bulunmadığından, N tarafında alt sınır genellikle 0'dır.
- Gri kutular başka bölümlere referanstır; aynı tabloyu tekrar oluşturmuyoruz.
- Sadece PK ve UNIQUE kısıtları metadata'sı kullanılmıştır; koşullu benzersiz indeksler ve trigger/servis kuralları genel kardinaliteyi değiştirmiş gibi gösterilmemiştir.

## Kaynaktaki önemli eksik

Yüklenen dosyada **36 tablo ve 74 FK kısıtı** var. **`refunds` tablosu bu dosyada bulunmuyor.** Bu, yerel veritabanında da olmadığı anlamına gelmez; ERD daha önce oluşturulmuş veya tablo diyagrama alınmamış olabilir. pgAdmin'de `Tables` altında kontrol edilip varsa ERD'ye eklenerek yeniden kaydedilmelidir. Mevcut kaynakta bulunmayan tablo veya ilişki bu görsellere uydurularak eklenmemiştir.

`quote_totals` bir görünüm olduğundan kaynak ERD'deki tablo listesinde bulunmaması olağandır.

## Kontrol

36 tablo adı ve 74 FK'nin her yerel/uzak sütunu kaynak dosyaya karşı doğrulandı. Genel ve tam şema tüm bağlantıları içerir; bölümler ilgili alt kümeleri gösterir. Kardinalite, pgAdmin'deki bütün çizgilerin `onetomany` etiketi aynen kopyalanarak değil, kaynak UNIQUE/PK ve nullability bilgileriyle hesaplandı.

Bu dosyalar mevcut şemayı belgeler; önceki incelemede bulunan iş akışı/veri bütünlüğü eksiklerinin giderildiği anlamına gelmez. Diyagramın SQL ve backend ile son eşleştirmesi ekip tarafından kontrol edilmelidir.
'''
(OUT/'README.md').write_text(readme)
zip_path=ROOT/'Hali_Yikama_ER_Diyagramlari.zip'
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(OUT.iterdir()):z.write(p,p.name)
print('Built',len(list(OUT.iterdir())),'files;',len(tables),'tables;',len(relations),'FK constraints')
print('PDF pages:',len(PdfReader(OUT/'ER_Diyagramlari.pdf').pages))
print('ZIP bytes:',zip_path.stat().st_size)
