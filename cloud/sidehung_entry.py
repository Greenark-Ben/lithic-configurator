# -*- coding: utf-8 -*-
"""One isolated side-hung snapshot build, using the desktop authoring code."""
import os,io,json,datetime,tempfile,shutil
import Autodesk.Revit.DB as DB
from System import Console
from System.Threading import Timer,TimerCallback
import authoring,export_builder
from desktop_contract import validate

here=os.path.dirname(__file__)
with open(os.path.join(input_root,'request.json'),'rb') as stream:raw=stream.read()
with io.open(os.path.join(input_root,'manifest.json'),encoding='utf-8') as stream:manifest=json.load(stream)
with io.open(os.path.join(here,'definition.json'),encoding='utf-8') as stream:definition=json.load(stream)
request,digest=validate(raw,manifest,definition)
owned=None
work=tempfile.mkdtemp(prefix='lithic-sidehung-cloud-',dir=os.getcwd())
# APS restricts file writes to the job workspace, including shared-parameter temps.
tempfile.tempdir=work
# Only console output runs on this timer. Every Revit API call stays on the DB thread.
heartbeat=Timer(TimerCallback(lambda state:Console.WriteLine('LITHIC side-hung proof running')),None,15000,15000)
try:
    # The desktop builder snapshots this isolated sentinel, never a user's project.
    owned=application.NewProjectDocument(DB.UnitSystem.Metric)
    result=export_builder.build(application,owned,request,digest,os.path.join(here,'source.json'),
        os.path.join(input_root,'window.rft'),os.path.join(input_root,'generic.rft'),
        os.path.join(work,'build'),authoring,here)
    cloud_geometry_passed=result.get('status')=='passed'
    report={'kind':'lithic-cloud-proof-report','schemaVersion':'0.1',
        'adapter':'lithic-window-sidehung-aps-browser/0.1.0',
        'productId':'lithic.window.side-hung-outward','sourceBuilder':manifest['builder'],
        'requestSha256':digest,'bundleSha256':manifest['bundleSha256'],'createdAt':datetime.datetime.utcnow().isoformat()+'Z',
        'revitVersion':application.VersionNumber,'geometryMode':'fixed-size-snapshot',
        'nativeParameterFlex':False,'manufacturerApproved':False,'visualReviewPassed':False,
        'geometryChecksPassed':cloud_geometry_passed,
        'status':'geometry-passed-awaiting-visual-review' if cloud_geometry_passed else 'failed',
        'isolationScope':'headless-owned-sentinel','cases':[result]}
    if cloud_geometry_passed:
        base=os.path.join(work,'build')
        project=os.path.join(base,result['reviewProject'])
        result['projectFile']=os.path.basename(project)
        result['projectSha256']=export_builder.file_hash(project)
        shutil.copy2(os.path.join(base,result['familyFile']),os.path.join(output_root,result['familyFile']))
        shutil.copy2(project,os.path.join(output_root,result['projectFile']))
    # Remove machine-specific paths; retain check results and file hashes.
    result.pop('activeBefore',None)
    result.pop('reviewProject',None)
    with io.open(os.path.join(output_root,'cloud-proof-report.json'),'w',encoding='utf-8') as stream:
        stream.write(json.dumps(report,indent=2))
    print('LITHIC side-hung cloud proof: '+report['status'])
finally:
    heartbeat.Dispose()
    if owned is not None and owned.IsValidObject:owned.Close(False)
    shutil.rmtree(work,ignore_errors=True)
