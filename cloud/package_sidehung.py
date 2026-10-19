"""Package the pinned desktop side-hung authoring code for headless Revit 2024.

Uses the existing tested DBApplication/IronPython host. Templates remain private.
"""
from pathlib import Path
import argparse, hashlib, json, shutil, zipfile

parser = argparse.ArgumentParser()
parser.add_argument('--window-template', required=True)
parser.add_argument('--generic-template', required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parent
native = root.parent / 'public/native/sidehung'
contents = root / 'package-sidehung/LithicWindowSideHungCloud.bundle/Contents'
contents.mkdir(parents=True, exist_ok=True)
binary = root / 'bin/Release/net48'
for file in binary.glob('*.dll'):
    if not file.name.lower().startswith('revitapi') and file.name != 'Lithic.Afkc.Cloud.dll':
        shutil.copy2(file, contents / file.name)
if not (contents / 'Lithic.WindowFixed.Cloud.dll').exists():
    raise ValueError('Build the existing .NET DBApplication before packaging.')
shutil.copytree(binary / 'Lib', contents / 'Lib', dirs_exist_ok=True)
names = ['desktop_contract.py','fixed_contract.py','authoring.py','build_closed.py',
         'corner_math.py','build_native.py','wrap_hosted.py','material_controls.py',
         'export_builder.py','definition.json','source.json','hinge-reference.json']
for name in names:
    text = (native / name).read_text(encoding='utf-8')
    if name.endswith('.py'):
        text = text.replace('from pyrevit import DB', 'import Autodesk.Revit.DB as DB')
        if 'pyrevit' in text: raise ValueError('Desktop dependency remains: '+name)
    (contents / name).write_text(text, encoding='utf-8')
shutil.copy2(root / 'sidehung_entry.py', contents / 'cloud_entry.py')
shutil.copy2(root / 'Lithic.WindowFixed.Cloud.addin', contents / 'Lithic.WindowFixed.Cloud.addin')
(contents.parent / 'PackageContents.xml').write_text(
    (root / 'PackageContents.xml').read_text().replace('Fixed Window','Side-Hung Outward Window')
    .replace('LithicWindowFixedCloud','LithicWindowSideHungCloud'), encoding='utf-8')
artifacts = root / 'artifacts'
with zipfile.ZipFile(artifacts / 'sidehung-appbundle.zip','w',zipfile.ZIP_DEFLATED) as archive:
    for file in sorted(contents.parent.rglob('*')):
        if file.is_file(): archive.write(file,file.relative_to(contents.parent.parent).as_posix())
for name, source in [('sidehung-window.rft',args.window_template),('sidehung-generic.rft',args.generic_template)]:
    shutil.copy2(source,artifacts / name)
files = ['sidehung-appbundle.zip','sidehung-window.rft','sidehung-generic.rft']
manifest = {'adapter':'lithic-window-sidehung-aps-browser/0.1.0',
            'sourceBuilder':'lithic-window-sidehung-desktop/0.1.0',
            'engine':'Autodesk.Revit+2024','files':{n:hashlib.sha256((artifacts/n).read_bytes()).hexdigest() for n in files},
            'sourceFiles':{n:hashlib.sha256((native/n).read_bytes()).hexdigest() for n in names}}
(root/'sidehung-artifacts-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('Private side-hung APS payload packaged; licensed templates excluded from public assets.')
