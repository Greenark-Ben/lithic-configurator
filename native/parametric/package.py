"""Package the isolated proof against an exact, measured native baseline.

No licensed template, APS credentials, cloud bundle or new production release.
Run with Python 3; the packaged command remains IronPython 2.7 compatible.
"""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def package(native_root, family, report_path, output):
    root = Path(__file__).resolve().parent
    native_root, family, report_path, output = map(Path, [native_root, family, report_path, output])
    report = json.loads(report_path.read_text())
    if report.get('geometryChecksPassed') is not True or report.get('sourceBuilder') != 'lithic-window-fixed-desktop/0.3.1':
        raise ValueError('Use the checked current fixed-window cloud baseline (0.3.1).')
    case = report['cases'][0]
    if case.get('status') != 'passed' or case.get('sizeMm') != [1200, 1500] or case.get('familySha256') != digest(family):
        raise ValueError('Baseline family bytes or native checks do not match.')
    accepted = json.loads((native_root.parents[1] / 'docs/evidence/lithic-coarse-plans-0.3.1.json').read_text())
    source_files = ['script.py', 'authoring.py', 'drawings.py', 'contract.py', 'afkc-source.json', 'coarse_plan.py']
    for name in source_files:
        raw = (native_root/name).read_bytes().replace(b'\r\n', b'\n')
        if accepted['packageHashes'][name] not in [hashlib.sha256(raw).hexdigest(), hashlib.sha256(raw.replace(b'\n', b'\r\n')).hexdigest()]:
            raise ValueError('The release source lacks its accepted native hash: '+name)
    files = {name:(root/name).read_bytes() for name in ['acceptance.py', 'coordinate_rules.py', 'constraints.py', 'proof.py']}
    for name in source_files[1:]:
        files[name] = (native_root/name).read_bytes()
    snapshot = (native_root/'script.py').read_text(encoding='utf-8')
    if '\ndef main():\n' not in snapshot:
        raise ValueError('Expected production helper boundary was not found.')
    files['baseline_helpers.py'] = snapshot.split('\ndef main():\n')[0].encode()
    files['quantity_audit.py'] = (root.parent/'material_quantities.py').read_bytes()
    files['baseline.rfa'] = family.read_bytes()
    files['baseline-report.json'] = report_path.read_bytes()
    files['script.py'] = b'''# -*- coding: utf-8 -*-
import os,sys,traceback
from pyrevit import forms
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
try:
    from proof import main
    main()
except Exception:
    forms.alert(traceback.format_exc(),title='LITHIC parametric proof stopped')
'''
    files['bundle.yaml'] = b'title: Fixed Flex Proof\ntooltip: Isolated experimental Width and Height proof; requires Revit 2024.\nauthor: LITHIC\n'
    manifest = {'builder':'lithic-fixed-parametric-proof/0.1', 'status':'native-execution-pending',
                'sourceBuilder':report['sourceBuilder'], 'requestSha256':report['requestSha256'],
                'files':{name:hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    files['package.json'] = json.dumps(manifest, indent=2).encode()
    prefix = 'LITHICParametricProof.extension/LITHIC.tab/Native.panel/Fixed Flex Proof.pushbutton/'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(prefix+name, data)
        archive.writestr('README.txt', (root/'README.txt').read_bytes())
        archive.writestr('Install.ps1', b'''$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot 'LITHICParametricProof.extension'
$extensions = Join-Path $env:APPDATA 'pyRevit\\Extensions'
if (!(Test-Path (Join-Path $env:APPDATA 'pyRevit'))) { throw 'pyRevit is required before installing this isolated proof.' }
if (Test-Path (Join-Path $extensions 'LITHICParametricProof.extension')) { throw 'The experimental proof is already installed. Retain its report before replacing it.' }
New-Item -ItemType Directory -Force -Path $extensions | Out-Null
Copy-Item -LiteralPath $source -Destination $extensions -Recurse
Write-Host 'Reload pyRevit, open a blank project, then LITHIC > Native > Fixed Flex Proof.'
Read-Host 'Press Enter to close'
''')
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError('The proof package failed its ZIP CRC check.')
    return {'path':str(output.resolve()), 'sha256':digest(output), 'bytes':output.stat().st_size, 'files':len(files), 'nativeExecution':'pending'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--native-root', required=True)
    parser.add_argument('--family', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.native_root, args.family, args.report, args.output), indent=2))
