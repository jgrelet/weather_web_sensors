"""Run in Fusion through its local MCP server. All geometric API lengths are cm."""
import adsk.core
import adsk.fusion
import json
from pathlib import Path


def run(_context: str):
    app = adsk.core.Application.get()
    doc = app.activeDocument
    existing = adsk.fusion.Design.cast(app.activeProduct)
    if not (doc and doc.name == 'Platine acquisition PETG - 150x100x70 - V4'
            and existing and existing.timeline.count == 0 and existing.userParameters.count == 0):
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.name = 'Platine acquisition PETG - 150x100x70 - V4'
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.unitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = design.rootComponent
    val = adsk.core.ValueInput.createByString
    point = lambda x, y, z=0: adsk.core.Point3D.create(x / 10, y / 10, z / 10)
    params = [('Longueur', '150 mm'), ('Profondeur', '100 mm'),
              ('Epaisseur', '4 mm'), ('Hauteur_totale', '70 mm'),
              ('Gousset', '25 mm'), ('Diam_fixation', '4 mm'),
              ('Diam_CI', '3.4 mm')]
    for name, expression in params:
        design.userParameters.add(name, val(expression), 'mm', '')
    ops = adsk.fusion.FeatureOperations
    dims = adsk.fusion.DimensionOrientations

    def rectangle(name, width, depth, width_expr, depth_expr):
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.name = name
        lines = sk.sketchCurves.sketchLines.addTwoPointRectangle(point(0, 0), point(width, depth))
        lines.item(0).startSketchPoint.isFixed = True
        d = sk.sketchDimensions.addDistanceDimension(
            lines.item(0).startSketchPoint, lines.item(0).endSketchPoint,
            dims.HorizontalDimensionOrientation, point(width / 2, -8))
        d.parameter.expression = width_expr
        d = sk.sketchDimensions.addDistanceDimension(
            lines.item(1).startSketchPoint, lines.item(1).endSketchPoint,
            dims.VerticalDimensionOrientation, point(width + 8, depth / 2))
        d.parameter.expression = depth_expr
        return sk

    sk = rectangle('01 - Semelle 150 x 100', 150, 100, 'Longueur', 'Profondeur')
    base = root.features.extrudeFeatures.addSimple(sk.profiles.item(0), val('Epaisseur'), ops.NewBodyFeatureOperation)
    base.name = 'Semelle - epaisseur 4 mm'
    sk.isVisible = False
    sk = rectangle('02 - Retour sur bord de 100', 4, 100, 'Epaisseur', 'Profondeur')
    wall = root.features.extrudeFeatures.addSimple(sk.profiles.item(0), val('Hauteur_totale'), ops.JoinFeatureOperation)
    wall.name = 'Retour - hauteur totale 70 mm'
    sk.isVisible = False

    for y, name in [(0, 'avant'), (96, 'arriere')]:
        plane = root.xZConstructionPlane
        if y:
            inp = root.constructionPlanes.createInput()
            inp.setByOffset(plane, val('-Profondeur + Epaisseur'))
            plane = root.constructionPlanes.add(inp)
            plane.name = 'Plan gousset arriere'
        sk = root.sketches.add(plane)
        sk.name = '03 - Gousset ' + name
        vertices = [sk.modelToSketchSpace(point(4, y, 4)),
                    sk.modelToSketchSpace(point(29, y, 4)),
                    sk.modelToSketchSpace(point(4, y, 29))]
        for i in range(3):
            line = sk.sketchCurves.sketchLines.addByTwoPoints(vertices[i], vertices[(i+1) % 3])
            line.isFixed = True
        f = root.features.extrudeFeatures.addSimple(sk.profiles.item(0), val('Epaisseur'), ops.JoinFeatureOperation)
        f.name = 'Renfort triangulaire ' + name + ' - 25 x 25'
        sk.isVisible = False
        if y:
            plane.isLightBulbOn = False

    def holes(name, centers, diameter, diameter_expr):
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.name = name
        sk.isComputeDeferred = True
        for x, y in centers:
            circle = sk.sketchCurves.sketchCircles.addByCenterRadius(point(x, y), diameter / 20)
            circle.centerSketchPoint.isFixed = True
            d = sk.sketchDimensions.addDiameterDimension(circle, point(x+3, y+3))
            d.parameter.expression = diameter_expr
        sk.isComputeDeferred = False
        profiles = adsk.core.ObjectCollection.create()
        for i in range(sk.profiles.count):
            profiles.add(sk.profiles.item(i))
        f = root.features.extrudeFeatures.addSimple(profiles, val('Epaisseur'), ops.CutFeatureOperation)
        f.name = name
        sk.isVisible = False

    holes('04 - Fixations boitier - entraxe 130', [(10, 50), (140, 50)], 4, 'Diam_fixation')
    # In top view, the horizontal 100 mm direction is model Y.
    # Each left-hand row has a matching row exactly 66 mm farther along Y.
    # Five board centers: 40, 45, 50 (centered), 55 and 60 mm.
    rows = [7 + 5*i for i in range(5)] + [73 + 5*i for i in range(5)]
    centers = [(17.5 + 11.5*i, y) for i in range(11) for y in rows]
    center_set = set(centers)
    for x in (17.5, 29, 40.5, 52, 63.5, 75, 86.5):
        for y in (7, 12, 17, 22, 27):
            assert all(p in center_set for p in ((x,y),(x+46,y),(x,y+66),(x+46,y+66)))
    holes('05 - CI 46 x 66 - pas horizontal 5 et vertical 11.5 mm', centers, 3.4, 'Diam_CI')
    root.bRepBodies.item(0).name = 'Platine PETG monobloc'
    app.activeViewport.fit()
    camera = app.activeViewport.camera
    camera.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
    app.activeViewport.camera = camera
    app.activeViewport.fit()
    app.activeViewport.refresh()
    body = root.bRepBodies.item(0)
    box = body.boundingBox
    assert all(abs((getattr(box.maxPoint, a)-getattr(box.minPoint, a))*10 - expected) < 0.001
               for a, expected in zip(('x','y','z'), (150,100,70)))
    report = {'body_count': root.bRepBodies.count, 'is_solid': body.isSolid,
              'size_mm': [(getattr(box.maxPoint, a)-getattr(box.minPoint, a))*10 for a in ('x','y','z')],
              'volume_mm3': body.volume*1000,
              'mount_centers_mm': [[10,50],[140,50]], 'pcb_centers_mm': centers,
              'timeline': [{'name':design.timeline.item(i).entity.name,
                            'health':str(design.timeline.item(i).entity.healthState)}
                           for i in range(design.timeline.count)
                           if hasattr(design.timeline.item(i).entity, 'healthState')]}
    print(json.dumps(report))

