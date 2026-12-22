# -*- coding: utf-8 -*-
"""Experimental constraint installation. A successful call is not a flex pass.

No updater, event hook, DirectShape or rebuild-on-size-change mechanism.
All geometry edits below occur once, during conversion of an isolated copy.
"""
from __future__ import division
from pyrevit import DB
from coordinate_rules import BASE_SIZE, coordinate, distance_rule, formula, dimension_origin

MM = 1/304.8
AXES = {'x':DB.XYZ.BasisX, 'y':DB.XYZ.BasisY, 'z':DB.XYZ.BasisZ}

def curves_in(document, sketch):
    if sketch is None:
        raise ValueError('A required editable native sketch is unavailable.')
    result = [document.GetElement(i) for i in sketch.GetAllElements()]
    result = [e for e in result if isinstance(e, DB.ModelCurve)]
    if not result:
        raise ValueError('The native sketch has no editable model curves.')
    if any(not isinstance(e.GeometryCurve, DB.Line) for e in result):
        raise ValueError('This converter only supports the reviewed straight sketch edges.')
    return result

class Datums(object):
    def __init__(self, document):
        self.doc = document
        self.manager = document.FamilyManager
        self.views = [v for v in DB.FilteredElementCollector(document).OfClass(DB.View) if not v.IsTemplate and v.ViewType in [DB.ViewType.FloorPlan, DB.ViewType.Elevation]]
        refs = list(DB.FilteredElementCollector(document).OfClass(DB.ReferencePlane))
        self.center = {'x':next(p for p in refs if p.Name == 'Center (Left/Right)'),
                       'y':next(p for p in refs if p.Name == 'Center (Front/Back)')}
        self.center['z'] = self.new_plane('z', 0, 'LITHIC Parametric Base')
        self.center['z'].Pinned = True
        self.planes = {('x', 0.0):self.center['x'], ('y', 0.0):self.center['y'], ('z', 0.0):self.center['z']}
        self.anchors = {}
        self.parameters = {}
        self.alignments = []
        self.endpoint_dimensions = []
        # The released plan curves already align to these planes. Relabel their
        # X dimensions instead of adding conflicting independent constraints.
        for plane in refs:
            if not plane.Name.startswith('LITHIC plan x '):
                continue
            value = plane.BubbleEnd.X/MM
            if abs(value) < 1e-7:
                continue
            dimensions = []
            for d in DB.FilteredElementCollector(document).OfClass(DB.Dimension):
                ids = [r.ElementId for r in d.References]
                if plane.Id in ids and self.center['x'].Id in ids:
                    dimensions.append(d)
            if len(dimensions) != 1:
                raise ValueError('A released plan datum has no unambiguous centre dimension.')
            self.label(dimensions[0], distance_rule(coordinate('x', value), 0))
            self.planes[('x', round(value, 6))] = plane

    def view(self, normal):
        result = next((v for v in self.views if abs(v.ViewDirection.Normalize().DotProduct(normal.Normalize())) > .9999), None)
        if result is None:
            raise ValueError('The family lacks the required orthogonal authoring view.')
        return result

    def new_plane(self, axis, value, name):
        v = value*MM
        a, b, cut, view = ((DB.XYZ(v, -10, 0), DB.XYZ(v, 10, 0), DB.XYZ.BasisZ, self.view(DB.XYZ.BasisZ)) if axis == 'x'
                            else (DB.XYZ(-10, v, 0), DB.XYZ(10, v, 0), DB.XYZ.BasisZ, self.view(DB.XYZ.BasisZ)) if axis == 'y'
                            else (DB.XYZ(-10, 0, v), DB.XYZ(10, 0, v), DB.XYZ.BasisY, self.view(DB.XYZ.BasisY)))
        plane = self.doc.FamilyCreate.NewReferencePlane(a, b, cut, view)
        plane.Name = name
        self.doc.Regenerate()
        return plane

    def parameter(self, rule):
        key = formula(rule)
        if key not in self.parameters:
            parameter = self.manager.AddParameter('LITHIC Constraint '+str(len(self.parameters)+1), DB.GroupTypeId.Constraints, DB.SpecTypeId.Length, False)
            self.manager.SetFormula(parameter, key)
            self.parameters[key] = parameter
        return self.parameters[key]

    def label(self, dimension, rule):
        if dimension.IsLocked:
            dimension.IsLocked = False
        dimension.FamilyLabel = self.parameter(rule)

    def anchor(self, axis, value):
        origin = dimension_origin(axis, value)
        if not origin:
            return self.center[axis], 0
        key = (axis, origin)
        if key not in self.anchors:
            plane = self.new_plane(axis, origin, 'LITHIC fixed origin '+axis+' '+str(origin))
            plane.Pinned = True
            self.anchors[key] = plane
        return self.anchors[key], origin

    def datum(self, axis, value):
        key = (axis, round(value, 6))
        if key in self.planes:
            return self.planes[key]
        plane = self.new_plane(axis, value, 'LITHIC Parametric '+axis+' '+str(round(value, 6)))
        references = DB.ReferenceArray()
        anchor, origin = self.anchor(axis, value)
        references.Append(anchor.GetReference())
        references.Append(plane.GetReference())
        direction = AXES[axis]
        line = DB.Line.CreateBound(-10*direction, 10*direction)
        view = self.view(DB.XYZ.BasisZ if axis in ['x', 'y'] else DB.XYZ.BasisY)
        dimension = self.doc.FamilyCreate.NewDimension(view, line, references)
        self.label(dimension, distance_rule(coordinate(axis, value), origin))
        self.planes[key] = plane
        return plane

    def align(self, view, axis, value, reference):
        if reference is None:
            raise ValueError('A required geometric reference is missing.')
        dimension = self.doc.FamilyCreate.NewAlignment(view, self.datum(axis, value).GetReference(), reference)
        self.alignments.append(dimension.UniqueId)

    def endpoint(self, view, model, end, axis):
        curve = model.GeometryCurve
        point = curve.GetEndPoint(end)
        value = point[{'x':0, 'y':1, 'z':2}[axis]]/MM
        anchor, origin = self.anchor(axis, value)
        ref = curve.GetEndPointReference(end)
        if ref is None:
            raise ValueError('A sketch endpoint has no dimension reference.')
        refs = DB.ReferenceArray()
        refs.Append(anchor.GetReference())
        refs.Append(ref)
        direction = AXES[axis]
        line = DB.Line.CreateBound(point-10*direction, point+10*direction)
        dimension = self.doc.FamilyCreate.NewDimension(view, line, refs)
        self.label(dimension, distance_rule(coordinate(axis, value), origin))
        self.endpoint_dimensions.append(dimension.UniqueId)

    def constrain_sketch(self, sketch, path=False):
        normal = sketch.SketchPlane.GetPlane().Normal.Normalize()
        view = self.view(normal)
        models = curves_in(self.doc, sketch)
        endpoints = {}
        # A joined horizontal or vertical edge already drives one coordinate
        # of its neighbouring diagonal. Avoid a second label on that vertex.
        driven = set()
        for model in models:
            edge = model.GeometryCurve
            points = [edge.GetEndPoint(i) for i in [0, 1]]
            for index in [0, 2]:
                if abs(points[0][index]-points[1][index]) < 1e-8:
                    for point in points:
                        driven.add((tuple(round(point[i], 8) for i in range(3)), index))
        for model in models:
            curve = model.GeometryCurve
            a, b = [curve.GetEndPoint(i) for i in [0, 1]]
            for end, point in enumerate([a, b]):
                key = tuple(round(point[i], 8) for i in range(3))
                endpoints.setdefault(key, []).append((model, end))
            aligned = False
            for axis, index in [('x', 0), ('z', 2)]:
                if abs(normal[index]) > .9999:
                    continue
                if abs(a[index]-b[index]) < 1e-8:
                    self.align(view, axis, a[index]/MM, curve.Reference)
                    aligned = True
            if not aligned and not path:
                # Sloped source edges must retain both endpoint coordinates.
                # This also preserves the mitre triangles as Width changes.
                for end in [0, 1]:
                    for axis, index in [('x', 0), ('z', 2)]:
                        vertex = tuple(round(curve.GetEndPoint(end)[i], 8) for i in range(3))
                        if abs(normal[index]) < .9999 and (vertex, index) not in driven:
                            driven.add((vertex, index))
                            self.endpoint(view, model, end, axis)
        if path:
            for refs in endpoints.values():
                if len(refs) != 1:
                    continue
                model, end = refs[0]
                direction = model.GeometryCurve.Direction
                # Open path endpoints need a constraint along the path itself.
                axis = 'x' if abs(direction.X) > .9999 else 'z' if abs(direction.Z) > .9999 else None
                if axis is None:
                    raise ValueError('Unsupported sweep path endpoint direction.')
                self.endpoint(view, model, end, axis)

    def extrusion(self, element):
        sketch = element.Sketch
        plane = sketch.SketchPlane.GetPlane()
        normal = plane.Normal.Normalize()
        axis = 'x' if abs(normal.X) > .9999 else 'z' if abs(normal.Z) > .9999 else None
        if axis:
            if element.ExtrusionStart != 0 or element.ExtrusionEnd <= 0:
                raise ValueError('The released positive, zero-start extrusion rule was changed.')
            index = 0 if axis == 'x' else 2
            # Cap alignment moves the work plane; the remaining two profile
            # coordinates are controlled by sketch datums.
            options = DB.Options()
            options.ComputeReferences = True
            faces = [f for g in element.get_Geometry(options) if isinstance(g, DB.Solid) for f in g.Faces
                     if isinstance(f, DB.PlanarFace) and abs(f.FaceNormal.DotProduct(normal)) > .9999 and abs((f.Origin-plane.Origin).DotProduct(normal)) < 1e-7]
            if len(faces) != 1:
                raise ValueError('The extrusion start cap is not unambiguous.')
            self.align(self.view(DB.XYZ.BasisY), axis, plane.Origin[index]/MM, faces[0].Reference)
            dimension = 'Width' if axis == 'x' else 'Height'
            size = BASE_SIZE[0 if axis == 'x' else 1]
            rule = (dimension, 1, element.ExtrusionEnd/MM-size)
            parameter = element.get_Parameter(DB.BuiltInParameter.EXTRUSION_END_PARAM)
            self.manager.AssociateElementParameterToFamilyParameter(parameter, self.parameter(rule))
        self.constrain_sketch(sketch)

def install(document):
    manager = document.FamilyManager
    width = manager.get_Parameter(DB.BuiltInParameter.FAMILY_WIDTH_PARAM)
    height = manager.get_Parameter(DB.BuiltInParameter.FAMILY_HEIGHT_PARAM)
    if width is None or height is None or width.IsInstance or height.IsInstance:
        raise ValueError('The reviewed Width/Height type parameters are required.')
    if [round(manager.CurrentType.AsDouble(p)/MM, 4) for p in [width, height]] != list(BASE_SIZE):
        raise ValueError('Use the checked 1200 x 1500 baseline family for conversion.')
    manager.SetFormula(width, None)
    manager.SetFormula(height, None)
    datums = Datums(document)
    forms = list(DB.FilteredElementCollector(document).OfClass(DB.GenericForm))
    for form in forms:
        if isinstance(form, DB.Extrusion):
            datums.extrusion(form)
        elif isinstance(form, DB.Sweep):
            datums.constrain_sketch(form.PathSketch, path=True)
            # The native sweep profile remains rigid in its own local frame.
            # Only the path is driven by Width and Height.
        else:
            raise ValueError('Unsupported native form in the released family.')
    openings = list(DB.FilteredElementCollector(document).OfClass(DB.Opening))
    if len(openings) != 1:
        raise ValueError('One native host opening is required.')
    datums.constrain_sketch(document.GetElement(openings[0].SketchId))
    symbols = [e for e in DB.FilteredElementCollector(document).OfClass(DB.CurveElement) if isinstance(e, DB.SymbolicCurve)]
    base = DB.SketchPlane.Create(document, DB.Plane.CreateByNormalAndOrigin(DB.XYZ.BasisZ, DB.XYZ.Zero))
    for symbol in symbols:
        curve = symbol.GeometryCurve
        a, b = [curve.GetEndPoint(i) for i in [0, 1]]
        # Conversion-only rehosting: the plan remains a projection at the base.
        symbol.SetSketchPlaneAndCurve(base, DB.Line.CreateBound(DB.XYZ(a.X, a.Y, 0), DB.XYZ(b.X, b.Y, 0)))
        for axis, index in [('x', 0), ('y', 1)]:
            if abs(a[index]-b[index]) < 1e-8:
                continue  # The released orthogonal datum alignment already owns this coordinate.
            for end in [0, 1]:
                datums.endpoint(datums.view(DB.XYZ.BasisZ), symbol, end, axis)
    document.Regenerate()
    return {'method':'native reference-plane and sketch constraints', 'parameterFormulas':sorted(datums.parameters),
            'alignments':datums.alignments, 'endpointDimensions':datums.endpoint_dimensions,
            'forms':sorted(e.UniqueId for e in forms), 'opening':openings[0].UniqueId,
            'symbols':sorted(e.UniqueId for e in symbols), 'widthParameterId':width.Id.IntegerValue, 'heightParameterId':height.Id.IntegerValue}
