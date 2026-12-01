import adsk.core
import adsk.fusion
import json

def point(x,y,z=0):
    return adsk.core.Point3D.create(x/10,y/10,z/10)

def plane_sketch(component,plane,offset,name):
    inp=component.constructionPlanes.createInput()
    inp.setByOffset(plane,adsk.core.ValueInput.createByString(offset))
    support=component.constructionPlanes.add(inp)
    support.name='Plan - '+name
    sketch=component.sketches.add(support)
    sketch.name=name
    support.isLightBulbOn=False
    return sketch

def rectangle(sketch,x0,y0,x1,y1):
    lines=sketch.sketchCurves.sketchLines.addTwoPointRectangle(point(x0,y0),point(x1,y1))
    for line in lines:line.isFixed=True

def polygon_world(sketch,points):
    points=[sketch.modelToSketchSpace(point(*p)) for p in points]
    first=None;previous=None
    for i,p in enumerate(points):
        if i==0:
            line=sketch.sketchCurves.sketchLines.addByTwoPoints(p,points[1])
            first=line.startSketchPoint;previous=line.endSketchPoint
        elif i>=2:
            line=sketch.sketchCurves.sketchLines.addByTwoPoints(previous,p)
            previous=line.endSketchPoint
    sketch.sketchCurves.sketchLines.addByTwoPoints(previous,first)
    for line in sketch.sketchCurves.sketchLines:line.isFixed=True

def extrude(component,sketch,distance,operation,name,annular=False):
    profiles=adsk.core.ObjectCollection.create()
    for profile in sketch.profiles:
        if not annular or profile.profileLoops.count==2:profiles.add(profile)
    assert profiles.count>0,name
    inp=component.features.extrudeFeatures.createInput(profiles,operation)
    inp.setDistanceExtent(False,adsk.core.ValueInput.createByString(distance))
    if operation==adsk.fusion.FeatureOperations.CutFeatureOperation:
        inp.participantBodies=[component.bRepBodies.item(0)]
    feature=component.features.extrudeFeatures.add(inp)
    feature.name=name
    sketch.isVisible=False
    return feature

from pathlib import Path
BASE=r'C:/Users/jgrelet/Projects/Github/jgrelet/micropython/Pico2/weather_web_sensors/hardware/Boitier electronique/BME680 clip PETG/V3'
def run(_context: str):
 app=adsk.core.Application.get();d=adsk.fusion.Design.cast(app.activeProduct)
 root=d.rootComponent;occ=root.occurrences.item(0);occ.activate();c=occ.component
 clear=plane_sketch(c,c.xYConstructionPlane,'-2.8 mm','Reconstruction native des picots - degagement')
 for x in [-5.65,5.65]:
  circle=clear.sketchCurves.sketchCircles.addByCenterRadius(point(x,-2.6),0.13);circle.isFixed=True
 extrude(c,clear,'4.6 mm',adsk.fusion.FeatureOperations.CutFeatureOperation,'Retrait complet des anciens picots facettes')
 base=c.bRepBodies.item(0)
 sketch=plane_sketch(c,c.xYConstructionPlane,'-3 mm','Deux picots cylindriques natifs diametre 2 mm')
 for x in [-5.65,5.65]:
  circle=sketch.sketchCurves.sketchCircles.addByCenterRadius(point(x,-2.6),0.1)
  circle.centerSketchPoint.isFixed=True
  dim=sketch.sketchDimensions.addDiameterDimension(circle,point(x+2,-1));dim.parameter.expression='picots_carte_diametre'
 feature=extrude(c,sketch,'4.7 mm',adsk.fusion.FeatureOperations.NewBodyFeatureOperation,'Picots cylindriques avec ancrage dans le fond')
 tools=adsk.core.ObjectCollection.create()
 for body in feature.bodies:tools.add(body)
 combine=c.features.combineFeatures.createInput(base,tools)
 combine.operation=adsk.fusion.FeatureOperations.JoinFeatureOperation
 result=c.features.combineFeatures.add(combine);result.name='Fusion volumique picots et fond'
 if hasattr(d,'activateRootComponent'):d.activateRootComponent()
 d.computeAll()
 assert c.bRepBodies.count==1
 body=c.bRepBodies.item(0)
 assert body.isSolid
 report=json.loads(Path(BASE+'/Verification_Fusion_V3.json').read_text(encoding='utf-8'))
 report['case_volume_mm3']=body.volume*1000
 report['pin_base_joined']=True
 report['pin_base_overlap_mm']=0.2
 report['pins_native_rebuilt']=True
 report['pins']=[]
 for face in body.faces:
  cylinder=adsk.core.Cylinder.cast(face.geometry)
  if cylinder and abs(cylinder.radius-0.1)<1e-6:report['pins'].append({'diameter_mm':cylinder.radius*20,'origin_mm':[v*10 for v in cylinder.origin.asArray()]})
 assert len(report['pins'])==2
 Path(BASE+'/Verification_Fusion_V3.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({'case_volume_mm3':body.volume*1000,'pins':report['pins'],'bodies':c.bRepBodies.count}))
