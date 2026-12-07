"""Produce source previews to fill the review configuration without guessing headers."""
import argparse,json,zipfile
from pathlib import Path
from source.acquisition import ROOT,manifest,verified

def inspect(raw,output):
    output.mkdir(parents=True,exist_ok=True); inventory=[]
    for item in manifest()['files']:
        path=raw/item['name']
        if item['kind']=='optional_meter' or not path.exists(): continue
        if not verified(path,item): raise ValueError(f'Checksum failure: {path.name}')
        if item['kind']=='metadata' and path.suffix=='.csv':
            (output/path.name).write_bytes(path.read_bytes())
        elif item['kind']=='measurements_and_events':
            with zipfile.ZipFile(path) as z:
                for member in z.namelist():
                    if not member.lower().endswith('.csv'): continue
                    with z.open(member) as stream:
                        preview=[stream.readline(65536).decode('utf-8-sig',errors='replace').rstrip() for _ in range(15)]
                    inventory.append({'archive':path.name,'member':member,'preview':preview})
    (output/'source_previews.json').write_text(json.dumps(inventory,indent=2),encoding='utf-8')
    print(f'{len(inventory)} file previews written to {output}')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--raw',type=Path,default=ROOT/'data/raw'); p.add_argument('--output',type=Path,default=ROOT/'reports/source_review'); a=p.parse_args(); inspect(a.raw,a.output)
