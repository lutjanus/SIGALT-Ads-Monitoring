from pathlib import Path
import zipfile, hashlib, csv, re, threading, queue, random, shutil, json
from datetime import datetime

EXT={'.jpg','.jpeg','.png','.heic','.heif','.webp','.gif','.bmp','.tif','.tiff'}
DATE=re.compile(r'(?<!\d)(20\d{2})[-_]?([01]\d)[-_]?([0-3]\d)(?!\d)')
def date_of(name):
    m=DATE.search(name)
    if m:
        try:return datetime(*map(int,m.groups())).date().isoformat()
        except ValueError:pass
    return ''
def process(src,dest,notify=lambda *a:None):
    dest=Path(dest); dest.mkdir(exist_ok=False); images=dest/'images'; images.mkdir(); pilot=dest/'pilot'; pilot.mkdir()
    rows=[]; seen={}; unique=[]; excluded=0; errors=0
    with zipfile.ZipFile(src) as z:
        entries=[i for i in z.infolist() if not i.is_dir() and not i.filename.startswith('__MACOSX/')]
        candidates=[i for i in entries if Path(i.filename).suffix.lower() in EXT and 'sticker' not in Path(i.filename).name.lower()]
        excluded=len(entries)-len(candidates)
        for n,i in enumerate(candidates,1):
            ext=Path(i.filename).suffix.lower(); date=date_of(Path(i.filename).name); tmp=dest/'temporary_image'; h=hashlib.sha256()
            try:
                with z.open(i) as f,tmp.open('wb') as out:
                    for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk);out.write(chunk)
                digest=h.hexdigest(); duplicate=digest in seen
                if duplicate: ident=seen[digest];tmp.unlink()
                else:
                    ident=f'IMG_{len(unique)+1:06d}{ext}';tmp.rename(images/ident);seen[digest]=ident;unique.append(ident)
                rows.append([n,ident,date,'filename' if date else '',i.file_size,digest,'duplicate' if duplicate else 'unique'])
            except Exception:
                errors+=1;tmp.unlink(missing_ok=True);rows.append([n,'',date,'filename' if date else '',i.file_size,'','error'])
            notify(n,len(candidates))
    with (dest/'inventory.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['record_id','image_id','date_candidate','date_source','bytes','sha256','status']);w.writerows(rows)
    sample=random.Random(42).sample(unique,min(200,len(unique)))
    for name in sample:shutil.copyfile(images/name,pilot/name)
    with (dest/'pilot.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['image_id','advertising','origin_category','confidence','notes']);w.writerows([[n,'','','',''] for n in sample])
    dates=sorted(r[2] for r in rows if r[2]); summary={'candidates':len(candidates),'unique':len(unique),'duplicates':len(candidates)-len(unique)-errors,'excluded':excluded,'errors':errors,'pilot':len(sample),'first_candidate_date':dates[0] if dates else None,'last_candidate_date':dates[-1] if dates else None}
    (dest/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');return summary

if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description='SIGALT Ads Monitoring V1.0 - Terminal')
    parser.add_argument('zip', nargs='?')
    args=parser.parse_args()
    import shlex
    raw=args.zip
    if not raw:
        raw=input('Arrastra el ZIP de WhatsApp aqui y pulsa Enter: ').strip()
        if not Path(raw).is_file():
            parts=shlex.split(raw)
            if len(parts)==1: raw=parts[0]
    src=Path(raw).expanduser()
    if not src.is_file() or not zipfile.is_zipfile(src):
        parser.error('No se encontro un ZIP valido')
    dest=src.parent/('SIGALT_dataset_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    print('Procesando:',src.name,flush=True)
    def progress(n,t):
        if n==1 or n%25==0 or n==t: print(f'Imagenes: {n}/{t}',flush=True)
    summary=process(src,dest,progress)
    print(json.dumps(summary,indent=2))
    print('Resultados:',dest)
