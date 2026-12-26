# -*- coding: utf-8 -*-
"""Run inside desktop Revit. A full pass requires real native execution.

Conversion installs constraints once. Each subsequent flex changes only the
native Width/Height parameters. Family forms and opening identities must persist.
"""
from __future__ import division
import datetime
import hashlib
import io
import json
import os
import traceback
from pyrevit import DB, forms, revit
from coordinate_rules import BASE_SIZE, PROOF_SIZES, check_size, shifted_plans
from constraints import install
import baseline_helpers as native
from contract import native_specs
from authoring import authoring_checks, shared_family_checks, shared_schedule, shared_project_checks
from quantity_audit import inspect as quantity_checks, cells
from acceptance import schedule_result, host_result, complete

VERSION = 'lithic-fixed-parametric-proof/0.1'
MM = 1/304.8
HERE = os.path.dirname(os.path.abspath(__file__))

def sha(path):
    with open(path, 'rb') as stream:
        return hashlib.sha256(stream.read()).hexdigest()

def write(path, value):
    with io.open(path, 'w', encoding='utf-8') as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False))

def identity(document):
    return {'forms':sorted(e.UniqueId for e in DB.FilteredElementCollector(document).OfClass(DB.GenericForm)),
            'openings':sorted(e.UniqueId for e in DB.FilteredElementCollector(document).OfClass(DB.Opening)),
            'symbols':sorted(e.UniqueId for e in DB.FilteredElementCollector(document).OfClass(DB.CurveElement) if isinstance(e, DB.SymbolicCurve))}

def elements_for(document, specs, source, materials, exterior):
    candidates = list(DB.FilteredElementCollector(document).OfClass(DB.CombinableElement))
    result = {}
    for spec in specs:
        found = []
        for element in candidates:
            if element.GetType().Name != spec['nativeType']:
                continue
            try:
                check = native.family_checks(document, [spec], {spec['id']:element}, exterior, materials, source)[0]
                if check['passed']:
                    found.append(element)
            except Exception:
                continue
        if len(found) != 1:
            raise ValueError('No unambiguous measured native component: '+spec['id'])
        result[spec['id']] = found[0]
        candidates.remove(found[0])
    return result

def commit(transaction):
    if transaction.Commit() != DB.TransactionStatus.Committed:
        raise ValueError('The native transaction was not committed.')

def set_family_size(document, width, height):
    check_size(width, height)
    manager = document.FamilyManager
    # Acceptance rule: these are the ONLY state changes during a family flex.
    manager.Set(manager.get_Parameter(DB.BuiltInParameter.FAMILY_WIDTH_PARAM), width*MM)
    manager.Set(manager.get_Parameter(DB.BuiltInParameter.FAMILY_HEIGHT_PARAM), height*MM)
    document.Regenerate()

def new_dimension_schedule(project):
    view = DB.ViewSchedule.CreateSchedule(project, DB.ElementId(DB.BuiltInCategory.OST_Windows))
    view.Name = 'LITHIC native window sizes'
    view.Definition.IsItemized = True
    fields = {f.ParameterId.IntegerValue:f for f in view.Definition.GetSchedulableFields()}
    bip = DB.BuiltInParameter
    for param in [bip.ALL_MODEL_MARK, bip.FAMILY_WIDTH_PARAM, bip.FAMILY_HEIGHT_PARAM]:
        field = view.Definition.AddField(fields[DB.ElementId(param).IntegerValue])
        if param != bip.ALL_MODEL_MARK:
            fmt = DB.FormatOptions(DB.UnitTypeId.Millimeters)
            fmt.UseDefault = False
            fmt.Accuracy = .01
            fmt.SetSymbolTypeId(DB.ForgeTypeId())
            field.SetFormatOptions(fmt)
    return view

def new_quantity_schedule(project):
    view = DB.ViewSchedule.CreateMaterialTakeoff(project, DB.ElementId(DB.BuiltInCategory.OST_Windows))
    view.Name = 'LITHIC parametric quantity evidence'
    view.Definition.IsItemized = True
    available = {f.GetName(project):f for f in view.Definition.GetSchedulableFields()}
    for name, unit in [('Mark', None), ('Material: Name', None), ('Material: Volume', DB.UnitTypeId.CubicMeters), ('Material: Area', DB.UnitTypeId.SquareMeters)]:
        field = view.Definition.AddField(available[name])
        if unit is not None:
            fmt = DB.FormatOptions(unit)
            fmt.UseDefault = False
            fmt.Accuracy = 1e-9
            fmt.SetSymbolTypeId(DB.ForgeTypeId())
            field.SetFormatOptions(fmt)
    return view

def family_state(document, source, width, height, exterior, materials, ids, expected_identity, plans):
    elements = {name:document.GetElement(uid) for name, uid in ids.items()}
    if any(e is None for e in elements.values()):
        raise ValueError('A source component disappeared during native flex.')
    specs = native_specs(source, width, height)
    parts = native.family_checks(document, specs, elements, exterior, materials, source)
    authored = authoring_checks(document, source, width, height, exterior, elements, [])
    current_plans = native.family_plan_signatures(document)
    shared = shared_family_checks(document, source)
    manager = document.FamilyManager
    controls = [manager.get_Parameter(p) for p in (DB.BuiltInParameter.FAMILY_WIDTH_PARAM, DB.BuiltInParameter.FAMILY_HEIGHT_PARAM)]
    actual = [manager.CurrentType.AsDouble(p)/MM for p in controls]
    editable = all(not p.IsInstance and not p.IsDeterminedByFormula for p in controls)
    checks = {'typeDimensionsMm':actual, 'editable':editable, 'sameNativeElements':identity(document) == expected_identity,
              'parts':parts, 'planCoordinatesPassed':current_plans == shifted_plans(plans, width, height),
              'authoring':authored, 'sharedParameters':shared, 'warnings':native.warning_text(document)}
    checks['passed'] = (editable and all(abs(a-b) < .1 for a, b in zip(actual, [width, height]))
                        and checks['sameNativeElements'] and len(parts) == 22 and all(p['passed'] for p in parts)) and checks['planCoordinatesPassed'] and all(p['passed'] for p in shared) and not checks['warnings'] and all(authored[k] for k in ['nativeAuthoringPassed', 'materialsBoundPassed', 'cornerChecksPassed', 'cavitiesEmptyPassed', 'planVisibilityPassed'])
    return checks

def project_state(project, symbol, source, width, height, exterior, instances, hosts, uncut, views, plans, shared_view, quantity_view, dimension_view):
    specs = native_specs(source, width, height)
    expected_plans = shifted_plans(plans, width, height)
    states = []
    for instance, host, initial_volume in zip(instances, hosts, uncut):
        geometry = native.hosted_geometry_checks(instance, specs, exterior)
        symbols = native.hosted_plan_checks(instance, views, expected_plans)
        thickness = project.GetElement(host.GetTypeId()).Width/MM
        expected = width*height*thickness
        removed = initial_volume-native.volume(host)
        opening = abs(removed-expected) <= max(1, expected*.001)
        facing = instance.FacingOrientation.DotProduct(host.Orientation) > .999
        states.append({'exteriorPassed':facing, 'instanceId':instance.UniqueId, 'wallThicknessMm':thickness, 'geometry':geometry, 'plans':symbols,
                       'removedMm3':removed, 'expectedOpeningMm3':expected,
                       'sameType':instance.GetTypeId() == symbol.Id, 'openingPassed':opening, 'hostPassed':instance.Host is not None and instance.Host.Id == host.Id,
                       'passed':facing and geometry['passed'] and opening and instance.Host is not None and instance.Host.Id == host.Id and all(p['passed'] for p in symbols.values())})
    schedule = schedule_result(cells(dimension_view), width, height)
    quantity = quantity_checks(project, quantity_view)
    shared = shared_project_checks(project, symbol, source, shared_view)
    dimensions = [symbol.get_Parameter(p).AsDouble()/MM for p in [DB.BuiltInParameter.FAMILY_WIDTH_PARAM, DB.BuiltInParameter.FAMILY_HEIGHT_PARAM]]
    warnings = native.warning_text(project)
    return {'hosts':states, 'quantities':quantity, 'sharedParameters':shared, 'warnings':warnings,
            'typeDimensionsMm':dimensions, 'dimensionSchedule':schedule,
            'passed':schedule['passed'] and host_result(states) and quantity['passed'] and shared['passed'] and not warnings and all(abs(a-b) < .1 for a, b in zip(dimensions, [width, height]))}

def run(application, active, output):
    if int(application.VersionNumber) != 2024:
        raise ValueError('The first native acceptance target is Revit 2024.')
    if active is None or active.IsFamilyDocument:
        raise ValueError('Run the proof from a blank project, with the input family closed.')
    for name in ['acceptance', 'coordinate_rules', 'constraints', 'baseline_helpers', 'contract', 'authoring', 'drawings', 'quantity_audit']:
        module = __import__(name)
        if os.path.normcase(os.path.dirname(os.path.abspath(module.__file__))) != os.path.normcase(HERE):
            raise ValueError('A cached module from another pyRevit command is active: '+name)
    with io.open(os.path.join(HERE, 'package.json'), encoding='utf-8') as stream:
        package = json.load(stream)
    if package.get('builder') != VERSION:
        raise ValueError('This is not the supported experimental proof package.')
    for name, expected in package['files'].items():
        if sha(os.path.join(HERE, name)) != expected:
            raise ValueError('The pinned proof input changed: '+name)
    with io.open(os.path.join(HERE, 'afkc-source.json'), encoding='utf-8') as stream:
        source = json.load(stream)
    with io.open(os.path.join(HERE, 'baseline-report.json'), encoding='utf-8') as stream:
        baseline_report = json.load(stream)
    baseline = baseline_report['cases'][0]
    if baseline_report.get('geometryChecksPassed') is not True or baseline.get('status') != 'passed' or baseline.get('sizeMm') != list(BASE_SIZE) or baseline['familySha256'] != sha(os.path.join(HERE, 'baseline.rfa')):
        raise ValueError('The input family lacks its exact checked baseline report.')
    if os.path.isdir(output) and os.listdir(output):
        raise ValueError("Use a new proof output directory.")
    if not os.path.isdir(output):
        os.makedirs(output)
    report_path = os.path.join(output, 'parametric-report.json')
    report = {'kind':'lithic-native-parametric-proof', 'schemaVersion':'0.1', 'builder':VERSION,
              'createdAt':datetime.datetime.utcnow().isoformat()+'Z', 'revitVersion':application.VersionNumber,
              'inputFamilySha256':baseline['familySha256'], 'baselineRequestSha256':baseline_report['requestSha256'],
              'sourceBuilder':baseline_report['sourceBuilder'], 'nativeParameterFlex':False, 'manufacturerApproved':False,
              'visualReviewPassed':False, 'status':'running', 'familyCases':[], 'projectCases':[], 'artifacts':[]}
    active_before = {'modified':active.IsModified, 'elements':DB.FilteredElementCollector(active).WhereElementIsNotElementType().GetElementCount()}
    family = project = transaction = None
    try:
        family = application.OpenDocumentFile(os.path.join(HERE, 'baseline.rfa'))
        host = next(iter(DB.FilteredElementCollector(family).OfClass(DB.Wall)))
        exterior = 1 if host.Orientation.Y > 0 else -1
        manager = family.FamilyManager
        materials = {role:manager.CurrentType.AsElementId(next(p for p in manager.Parameters if p.Definition.Name == name)) for role, name in source['authoringRules']['materialParameters'].items()}
        elements = elements_for(family, native_specs(source, *BASE_SIZE), source, materials, exterior)
        ids = {name:e.UniqueId for name, e in elements.items()}
        original_identity = identity(family)
        original_plans = native.family_plan_signatures(family)
        transaction = DB.Transaction(family, 'LITHIC isolated parametric constraint candidate')
        transaction.Start()
        report['constraints'] = install(family)
        for name, value in [('LITHIC Builder', VERSION), ('LITHIC Geometry Mode', 'native-parametric-proof')]:
            native.text_parameter(family, name, value)
        commit(transaction)
        report['editableControlsPassed'] = all(not manager.get_Parameter(p).IsDeterminedByFormula for p in [DB.BuiltInParameter.FAMILY_WIDTH_PARAM, DB.BuiltInParameter.FAMILY_HEIGHT_PARAM])
        def flex_family(group):
            report[group] = []
            for width, height in PROOF_SIZES:
                transaction = DB.Transaction(family, 'LITHIC native Width and Height flex')
                transaction.Start()
                try:
                    set_family_size(family, width, height)
                    commit(transaction)
                finally:
                    if transaction.GetStatus() == DB.TransactionStatus.Started:
                        transaction.RollBack()
                state = family_state(family, source, width, height, exterior, materials, ids, original_identity, original_plans)
                report[group].append({'sizeMm':[width, height], 'checks':state, 'passed':state['passed']})
                write(report_path, report)
                if not state['passed']:
                    raise ValueError('Family flex failed at '+str(width)+' x '+str(height))
        flex_family('familyCases')
        candidate = os.path.join(output, 'LITHIC-Fixed-parametric-CANDIDATE.rfa')
        native.save(family, candidate)
        family.Close(False)
        family = application.OpenDocumentFile(candidate)
        state = family_state(family, source, *BASE_SIZE, exterior=exterior, materials=materials, ids=ids, expected_identity=original_identity, plans=original_plans)
        report['reopenedFamily'] = state
        if not state['passed']:
            raise ValueError('The saved family lost its baseline constraints or geometry.')
        # Exercise the serialized constraints, then return to the saved size.
        flex_family('reopenedFamilyCases')
        project = application.NewProjectDocument(DB.UnitSystem.Metric)
        loaded = family.LoadFamily(project)
        symbol_id, = list(loaded.GetFamilySymbolIds())
        symbol = project.GetElement(symbol_id)
        transaction = DB.Transaction(project, 'LITHIC isolated parametric host and quantity proof')
        transaction.Start()
        level = DB.Level.Create(project, 0)
        symbol.Activate()
        host_cases, view_ids = native.create_host_cases(project, symbol, level, *BASE_SIZE, specs=native_specs(source, *BASE_SIZE), exterior=exterior, expected_plans=original_plans)
        # A fifth placement retains the released shared-schedule and quantity
        # audit cardinality; it uses the same symbol in a separate test wall.
        base_host = project.GetElement(host_cases[1]['wallId'])
        wall = DB.Wall.Create(project, DB.Line.CreateBound(DB.XYZ(-4000*MM, 0, 0), DB.XYZ(4000*MM, 0, 0)), base_host.GetTypeId(), level.Id, 5000*MM, 0, False, False)
        project.Regenerate()
        volume = native.volume(wall)
        instance = project.Create.NewFamilyInstance(DB.XYZ(0, 0, 900*MM), symbol, wall, level, DB.Structure.StructuralType.NonStructural)
        project.Regenerate()
        instances = [project.GetElement(c['instanceId']) for c in host_cases]+[instance]
        hosts = [project.GetElement(c['wallId']) for c in host_cases]+[wall]
        uncut = [c['uncutWallMm3'] for c in host_cases]+[volume]
        for i, placed in enumerate(instances):
            if placed.FacingOrientation.DotProduct(hosts[i].Orientation) < 0:
                if not placed.CanFlipFacing or not placed.flipFacing():
                    raise ValueError('Unable to orient a window towards the exterior.')
            placed.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK).Set('Q'+str(i+1))
        project.Regenerate()
        shared_view = shared_schedule(project, source)
        quantity_view = new_quantity_schedule(project)
        dimension_view = new_dimension_schedule(project)
        dimension_id = dimension_view.UniqueId
        commit(transaction)
        views = {lod:project.GetElement(uid) for lod, uid in view_ids.items()}
        instance_ids = [i.UniqueId for i in instances]
        host_ids = [h.UniqueId for h in hosts]
        symbol_id, shared_id, quantity_id = symbol.UniqueId, shared_view.UniqueId, quantity_view.UniqueId
        for width, height in PROOF_SIZES:
            transaction = DB.Transaction(project, 'LITHIC placed native type flex')
            transaction.Start()
            # Acceptance rule: actual native type controls, without a family
            # reload, updater, or rebuilding any form/opening/symbolic curve.
            symbol.get_Parameter(DB.BuiltInParameter.FAMILY_WIDTH_PARAM).Set(width*MM)
            symbol.get_Parameter(DB.BuiltInParameter.FAMILY_HEIGHT_PARAM).Set(height*MM)
            project.Regenerate()
            for view in views.values():
                vr = view.GetViewRange()
                vr.SetOffset(DB.PlanViewPlane.TopClipPlane, (900+height+100)*MM)
                vr.SetOffset(DB.PlanViewPlane.CutPlane, (900+height/2)*MM)
                view.SetViewRange(vr)
            commit(transaction)
            state = project_state(project, symbol, source, width, height, exterior, instances, hosts, uncut, views, original_plans, shared_view, quantity_view, dimension_view)
            report['projectCases'].append({'sizeMm':[width, height], 'checks':state, 'passed':state['passed']})
            write(report_path, report)
            if not state['passed']:
                raise ValueError('Placed family flex failed at '+str(width)+' x '+str(height))
            path = os.path.join(output, 'parametric-'+str(width)+'x'+str(height)+'-'+str(len(report['projectCases']))+'.rvt')
            native.save(project, path)
            project.Close(False)
            project = application.OpenDocumentFile(path)
            symbol = project.GetElement(symbol_id)
            instances = [project.GetElement(uid) for uid in instance_ids]
            hosts = [project.GetElement(uid) for uid in host_ids]
            views = {lod:project.GetElement(uid) for lod, uid in view_ids.items()}
            shared_view, quantity_view = project.GetElement(shared_id), project.GetElement(quantity_id)
            dimension_view = project.GetElement(dimension_id)
            reopened = project_state(project, symbol, source, width, height, exterior, instances, hosts, uncut, views, original_plans, shared_view, quantity_view, dimension_view)
            report['projectCases'][-1]['reopened'] = reopened
            report['projectCases'][-1]['passed'] = state['passed'] and reopened['passed']
            report['artifacts'].append({'file':os.path.basename(path), 'sha256':sha(path)})
            if not reopened['passed']:
                raise ValueError('Saved/reopened placed flex checks failed.')
        project.Close(False)
        project = None
        family.Close(False)
        family = None
        report['familyFile'] = os.path.basename(candidate)
        report['familySha256'] = sha(candidate)
        report['status'] = 'native-checks-passed-awaiting-visual-review'
    except Exception:
        report['status'] = 'failed'
        report['error'] = traceback.format_exc()
    finally:
        if transaction is not None and transaction.GetStatus() == DB.TransactionStatus.Started:
            transaction.RollBack()
        for document in [project, family]:
            if document is not None and document.IsValidObject:
                document.Close(False)
        active_after = {'modified':active.IsModified, 'elements':DB.FilteredElementCollector(active).WhereElementIsNotElementType().GetElementCount()}
        report['activeProjectPreserved'] = active_before == active_after
        if not report['activeProjectPreserved']:
            report['status'] = 'failed'
        report['nativeParameterFlex'] = report['status'] == 'native-checks-passed-awaiting-visual-review' and report['editableControlsPassed'] and complete(report, PROOF_SIZES)
        if report['status'] != 'failed' and not report['nativeParameterFlex']:
            report['status'] = 'failed'
        write(report_path, report)
    return report

def main():
    folder = forms.pick_folder(title='Choose an empty output folder for the isolated parametric proof')
    if not folder:
        return
    output = os.path.join(folder, 'LITHIC-parametric-'+datetime.datetime.utcnow().strftime('%Y%m%d-%H%M%S'))
    result = run(revit.doc.Application, revit.doc, output)
    forms.alert('Parametric proof: '+result['status']+'\n\n'+output+'\n\nKeep parametric-report.json. A failed candidate is not a usable release.', title='LITHIC Fixed Window flex proof')

if __name__ == '__main__':
    main()
