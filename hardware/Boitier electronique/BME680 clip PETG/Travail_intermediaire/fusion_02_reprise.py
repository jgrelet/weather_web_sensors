import adsk.core
import adsk.fusion
import json
from pathlib import Path

def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    assert app.activeDocument.name == 'BME680 - clip Stevenson PETG'
    component = design.rootComponent.occurrences.item(0).component
    assert component.bRepBodies.count == 1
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
    sketch = component.sketches.itemByName('Profil clip - cotes pilotantes')
    plane = component.constructionPlanes.itemByName('Plan du clip')
    positions = [sketch.modelToSketchSpace(adsk.core.Point3D.create(evaluate(x), evaluate('clip_depart'), evaluate(z))) for x,z in points]
    vertices = [min(list(sketch.sketchPoints), key=lambda p:p.geometry.distanceTo(position)) for position in positions]
    sketch.isComputeDeferred = False
    modes = {1:'x',2:'y',3:'x',4:'y',5:'x',6:'xy',7:'y',8:'x',9:'y',10:'x',11:'y',12:'x',13:'y',14:'x',15:'y',16:'x',17:'y',18:'xy',19:'x',20:'y',21:''}
    for index, (point, position, (x,z)) in enumerate(zip(vertices,positions,points)):
        if index == 0 or point.isFullyConstrained: continue
        mode = modes[index]
        if 'x' in mode:
            Path(r'C:/Users/jgrelet/Projects/Github/jgrelet/micropython/Pico2/weather_web_sensors/hardware/Boitier electronique/BME680 clip PETG/fusion_progress.json').write_text(json.dumps({'index':index,'step':'dx'}))
            dx = sketch.sketchDimensions.addDistanceDimension(sketch.originPoint,point,adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation,adsk.core.Point3D.create(position.x+0.2,position.y+0.2,0))
            dx.parameter.expression = x if position.x > 0 else '-(' + x + ')'
        if 'y' in mode and not point.isFullyConstrained:
            Path(r'C:/Users/jgrelet/Projects/Github/jgrelet/micropython/Pico2/weather_web_sensors/hardware/Boitier electronique/BME680 clip PETG/fusion_progress.json').write_text(json.dumps({'index':index,'step':'dy'}))
            dy = sketch.sketchDimensions.addDistanceDimension(sketch.originPoint,point,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,adsk.core.Point3D.create(position.x+0.3,position.y+0.3,0))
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
