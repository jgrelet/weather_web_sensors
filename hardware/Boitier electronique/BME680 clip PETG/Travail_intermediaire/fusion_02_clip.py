import adsk.core
import adsk.fusion
import json

def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    assert app.activeDocument.name == 'BME680 - clip Stevenson PETG'
    component = design.rootComponent.occurrences.item(0).component
    assert component.bRepBodies.count == 1
    values = {
        'barre_largeur':'14 mm', 'barre_epaisseur':'5 mm',
        'jeu_largeur':'0.4 mm', 'jeu_epaisseur':'0.3 mm',
        'bras_epaisseur':'1.2 mm', 'crochet_saillie':'0.7 mm',
        'clip_hauteur':'14 mm', 'pas_gouttes':'10 mm',
        'pion_diametre':'2.4 mm', 'pion_hauteur':'0.6 mm',
        'rayon_racine':'0.8 mm', 'clip_depart':'11.3 mm',
    }
    for name, value in values.items():
        design.userParameters.add(name, adsk.core.ValueInput.createByString(value), 'mm', 'Clip PETG - cote en mm')
    plane_input = component.constructionPlanes.createInput()
    plane_input.setByOffset(component.xZConstructionPlane, adsk.core.ValueInput.createByString('clip_depart'))
    plane = component.constructionPlanes.add(plane_input)
    plane.name = 'Plan du clip'
    sketch = component.sketches.add(plane)
    sketch.name = 'Profil clip - cotes pilotantes'
    h = '(barre_largeur + jeu_largeur)/2'
    arm = '(' + h + ' + bras_epaisseur)'
    shoulder = '(-9.3 mm - barre_epaisseur - jeu_epaisseur)'
    tip = '(' + shoulder + ' - 1.4 mm)'
    points = [
        ('-9 mm','-3.3 mm'), ('9 mm','-3.3 mm'), ('9 mm','-5.1 mm'),
        (arm,'-5.1 mm'), (arm,tip), (h,tip),
        ('('+h+' - crochet_saillie)','('+shoulder+' - 0.4 mm)'),
        ('('+h+' - crochet_saillie)',shoulder), (h,shoulder), (h,'-5.1 mm'),
        ('5 mm','-5.1 mm'), ('5 mm','-9.3 mm'), ('-5 mm','-9.3 mm'),
        ('-5 mm','-5.1 mm'), ('-'+h,'-5.1 mm'), ('-'+h,shoulder),
        ('(-'+h+' + crochet_saillie)',shoulder),
        ('(-'+h+' + crochet_saillie)','('+shoulder+' - 0.4 mm)'),
        ('-'+h,tip), ('-'+arm,tip), ('-'+arm,'-5.1 mm'), ('-9 mm','-5.1 mm')
    ]
    unit = design.unitsManager
    def evaluate(expression):
        return unit.evaluateExpression(expression, 'mm')
    positions = [sketch.modelToSketchSpace(adsk.core.Point3D.create(evaluate(x), evaluate('clip_depart'), evaluate(z))) for x,z in points]
    sketch.isComputeDeferred = True
    first = None
    previous = None
    vertices = []
    for i, position in enumerate(positions):
        if i == 0:
            line = sketch.sketchCurves.sketchLines.addByTwoPoints(position, positions[1])
            first = line.startSketchPoint
            previous = line.endSketchPoint
            vertices.extend([first,previous])
        elif i >= 2:
            line = sketch.sketchCurves.sketchLines.addByTwoPoints(previous, position)
            previous = line.endSketchPoint
            vertices.append(previous)
    sketch.sketchCurves.sketchLines.addByTwoPoints(previous, first)
    # Les cotes de chaque sommet pilotent le profil ; retirer les contraintes
    # horizontales/verticales inferees evite leur redondance avec ces cotes.
    for constraint in list(sketch.geometricConstraints):
        constraint.deleteMe()
    for point, position, (x,z) in zip(vertices,positions,points):
        dx = sketch.sketchDimensions.addDistanceDimension(sketch.originPoint,point,adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation,position)
        dx.parameter.expression = x if position.x > 0 else '-(' + x + ')'
        dy = sketch.sketchDimensions.addDistanceDimension(sketch.originPoint,point,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,position)
        dy.parameter.expression = '-(' + z + ')'
    sketch.isComputeDeferred = False
    assert sketch.profiles.count == 1
    extrusion = component.features.extrudeFeatures.addSimple(sketch.profiles.item(0),adsk.core.ValueInput.createByString('-clip_hauteur'),adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    extrusion.name = 'Clip enveloppant PETG'
    clip = extrusion.bodies.item(0)
    clip.name = 'Clip PETG'
    roots = adsk.core.ObjectCollection.create()
    for edge in clip.edges:
        bb = edge.boundingBox
        if abs(abs(bb.minPoint.x)-0.72)<1e-6 and abs(bb.maxPoint.x-bb.minPoint.x)<1e-6 and abs(bb.minPoint.z+0.51)<1e-6 and abs(bb.maxPoint.z+0.51)<1e-6 and abs(bb.maxPoint.y-bb.minPoint.y-1.4)<1e-6:
            roots.add(edge)
    assert roots.count == 2, 'Deux racines de bras attendues'
    fillet_input = component.features.filletFeatures.createInput()
    fillet_input.edgeSetInputs.addConstantRadiusEdgeSet(roots,adsk.core.ValueInput.createByString('rayon_racine'),False)
    fillet = component.features.filletFeatures.add(fillet_input)
    fillet.name = 'Conges souples aux racines'
    pin_plane_input = component.constructionPlanes.createInput()
    pin_plane_input.setByOffset(component.xYConstructionPlane,adsk.core.ValueInput.createByString('-9.3 mm'))
    pin_plane = component.constructionPlanes.add(pin_plane_input)
    pin_plane.name = 'Plan appui sur barre'
    pins = component.sketches.add(pin_plane)
    pins.name = 'Deux pions antig lissement - pas 10 mm'
    for i in range(2):
        circle = pins.sketchCurves.sketchCircles.addByCenterRadius(adsk.core.Point3D.create(0,evaluate('pas_gouttes')*i,0),evaluate('pion_diametre')/2)
        if i == 0:
            pins.geometricConstraints.addCoincident(circle.centerSketchPoint,pins.originPoint)
        else:
            pins.geometricConstraints.addVerticalPoints(pins.originPoint,circle.centerSketchPoint)
            distance = pins.sketchDimensions.addDistanceDimension(pins.originPoint,circle.centerSketchPoint,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,adsk.core.Point3D.create(0.3,0.5,0))
            distance.parameter.expression = 'pas_gouttes'
        diameter = pins.sketchDimensions.addDiameterDimension(circle,adsk.core.Point3D.create(0.3,evaluate('pas_gouttes')*i,0))
        diameter.parameter.expression = 'pion_diametre'
    profiles = adsk.core.ObjectCollection.create()
    for profile in pins.profiles:
        profiles.add(profile)
    pin_extrusion = component.features.extrudeFeatures.addSimple(profiles,adsk.core.ValueInput.createByString('-pion_hauteur'),adsk.fusion.FeatureOperations.JoinFeatureOperation)
    pin_extrusion.name = 'Pions de maintien vertical'
    sketch.isVisible = False
    pins.isVisible = False
    plane.isLightBulbOn = False
    pin_plane.isLightBulbOn = False
    design.computeAll()
    print(json.dumps({'bodies':[(b.name,b.volume*1000,b.isSolid) for b in component.bRepBodies], 'profile_fully_constrained':sketch.isFullyConstrained,'pins_fully_constrained':pins.isFullyConstrained,'timeline':design.timeline.count}))
