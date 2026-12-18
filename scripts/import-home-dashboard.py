"""Import literal Kasa mappings from a dashboard ZIP or main.py, without executing it."""
import argparse
import ast
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin, urlsplit
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from server.local_home import DEFAULT_CONFIG,validate_config,local_url

FRIENDLY={'masterlamps':'master lamps','patio':'patio lights','cabinets':'cabinet lights',
          'family':'family room lights','front':'front lights','hallway':'hallway lights',
          'kitchen':'kitchen lights','living':'living room lights','master':'master bedroom lights',
          'masterfan':'master fan'}

def read_source(path):
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as archive:
            matches=[i for i in archive.infolist() if i.filename.replace('\\','/').endswith('python-backend/main.py')]
            if len(matches)!=1:raise ValueError('Expected one python-backend/main.py in ZIP.')
            if matches[0].file_size>2_000_000:raise ValueError('Source too large.')
            return archive.read(matches[0]).decode('utf-8-sig')
    if path.stat().st_size>2_000_000:raise ValueError('Source too large.')
    return path.read_text(encoding='utf-8-sig')

def mapping(source,camera_base=None):
    values={}
    for node in ast.parse(source).body:
        if isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target,ast.Name) and target.id in {'LIGHT_MAP','CAMERAS'}:
                    values[target.id]=ast.literal_eval(node.value)
    lights=values.get('LIGHT_MAP')
    if not isinstance(lights,dict) or not lights:raise ValueError('No literal LIGHT_MAP found.')
    groups={}
    for key,members in lights.items():
        if not isinstance(key,str):raise ValueError('Invalid group ID')
        name=FRIENDLY.get(key,re.sub(r'[_-]+',' ',key).strip().lower())
        if name in groups:raise ValueError('Duplicate imported group name.')
        groups[name]=members
    cameras={};skipped=0
    if camera_base:local_url(camera_base)
    for camera in values.get('CAMERAS',[]):
        if not isinstance(camera,dict):continue
        alias=str(camera.get('name') or camera.get('id') or '').strip().lower()
        if not alias:skipped+=1;continue
        raw=camera.get('streamUrl') or camera.get('thumbnail')
        if not isinstance(raw,str) or not raw:skipped+=1;continue
        try:
            parsed=urlsplit(raw)
            if not parsed.scheme:
                if not camera_base or parsed.netloc:skipped+=1;continue
                raw=urljoin(camera_base.rstrip('/')+'/',raw)
            cameras[alias]={'status_url':local_url(raw)}
        except ValueError:skipped+=1
    return validate_config({'lights':groups,'cameras':cameras}),skipped

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path,help='Dashboard ZIP or python-backend/main.py')
    p.add_argument('--output',type=Path,default=DEFAULT_CONFIG)
    p.add_argument('--camera-base',help='Optional local camera reverse proxy URL')
    p.add_argument('--force',action='store_true',help='Replace existing configuration')
    args=p.parse_args()
    try:
        config,skipped=mapping(read_source(args.source),args.camera_base)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open('w' if args.force else 'x',encoding='utf-8') as f:json.dump(config,f,indent=2)
    except (ValueError,OSError,SyntaxError,zipfile.BadZipFile) as exc:
        p.exit(1,f'Import failed: {type(exc).__name__}. Check source/output paths; use --force only to replace existing configuration.\n')
    print(f"Imported {len(config['lights'])} light groups and {len(config['cameras'])} camera status entries.")
    if skipped:print(f'Skipped {skipped} camera entries that need a local URL or --camera-base.')
    print(f'Local configuration saved to {args.output}.')

if __name__=='__main__':main()
