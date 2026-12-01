import adsk.core
import adsk.fusion
import json

def run(_context: str):
    app = adsk.core.Application.get()
    assert app.activeDocument.name == 'BME680 - clip Stevenson PETG V2'
    design = adsk.fusion.Design.cast(app.activeProduct)
    changes = {'jeu_largeur':'0.2 mm','jeu_epaisseur':'0.1 mm','crochet_saillie':'1.7 mm','pion_hauteur':'3.6 mm','clip_hauteur':'16 mm'}
    for name,value in changes.items():
        design.userParameters.itemByName(name).expression=value
    case = design.rootComponent.occurrences.item(0).component
    pins = case.sketches.item(1)
    pins.timelineObject.rollTo(True)
    for constraint in list(pins.geometricConstraints):
        if constraint.objectType == 'adsk::fusion::CoincidentConstraint':
            constraint.deleteMe()
    for dimension in list(pins.sketchDimensions):
        if dimension.parameter.expression == 'pas_gouttes':
            dimension.deleteMe()
    circles = list(pins.sketchCurves.sketchCircles)
    first = circles[0].centerSketchPoint
    second = circles[1].centerSketchPoint
    assert first.move(adsk.core.Vector3D.create(0,-0.17-first.geometry.y,0))
    assert second.move(adsk.core.Vector3D.create(0,0.83-second.geometry.y,0))
    pins.geometricConstraints.addVerticalPoints(pins.originPoint,first)
    dimension = pins.sketchDimensions.addDistanceDimension(pins.originPoint,first,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,adsk.core.Point3D.create(-0.4,-0.1,0))
    dimension.parameter.expression = '-(clip_depart - clip_hauteur/2 - pas_gouttes/2)'
    distance = pins.sketchDimensions.addDistanceDimension(first,second,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,adsk.core.Point3D.create(0.5,0.4,0))
    distance.parameter.expression='pas_gouttes'
    pins.name='Pions centres - entraxe 10 mm'
    design.timeline.moveToEnd()
    design.computeAll()
    root = design.rootComponent
    support = root.occurrences.item(3)
    matrix=adsk.core.Matrix3D.create()
    matrix.setWithArray([1,0,0,0, 0,0,1,-0.265, 0,-1,0,-2.004980927, 0,0,0,1])
    support.transform2=matrix
    design.snapshots.add()
    design.computeAll()
    health=[]
    for i in range(design.timeline.count):
        obj=design.timeline.item(i).entity
        if hasattr(obj,'healthState') and obj.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            health.append({'name':obj.name,'message':obj.errorOrWarningMessage})
    print(json.dumps({'changes':changes,'pin_centres_mm':[p.centerSketchPoint.geometry.y*10 for p in circles],'pins_constrained':pins.isFullyConstrained,'profile_constrained':case.sketches.item(0).isFullyConstrained,'bodies':[(o.component.name,[(b.name,b.volume*1000) for b in o.component.bRepBodies]) for o in root.occurrences],'issues':health}))
