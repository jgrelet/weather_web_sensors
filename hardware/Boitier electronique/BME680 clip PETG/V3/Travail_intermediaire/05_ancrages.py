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
 root=d.rootComponent;case=root.occurrences.item(0);case.activate();c=case.component
 s=plane_sketch(c,c.xYConstructionPlane,'-2.8 mm','Ancrages des picots dans le fond')
 for x in [-5.65,5.65]:
  circle=s.sketchCurves.sketchCircles.addByCenterRadius(point(x,-2.6),0.1)
  circle.centerSketchPoint.isFixed=True
  dim=s.sketchDimensions.addDiameterDimension(circle,point(x+2,-1))
  dim.parameter.expression='picots_carte_diametre'
 extrude(c,s,'0.2 mm',adsk.fusion.FeatureOperations.JoinFeatureOperation,'Jonction continue picots diametre 2 mm et fond')
 if hasattr(d,'activateRootComponent'):d.activateRootComponent()
 d.computeAll()
 report=json.loads(Path(BASE+'/Verification_Fusion_V3.json').read_text(encoding='utf-8'))
 old=report['case_volume_mm3'];new=c.bRepBodies.item(0).volume*1000
 assert abs(new-old)<0.02
 assert c.bRepBodies.count==1 and c.bRepBodies.item(0).isSolid
 issues=[]
 for index in range(d.timeline.count):
  obj=d.timeline.item(index).entity
  if hasattr(obj,'healthState') and obj.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:issues.append(obj.name)
 assert not issues
 report['case_volume_mm3']=new
 report['pin_base_joined']=True
 report['pin_base_overlap_mm']=0.1
 Path(BASE+'/Verification_Fusion_V3.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({'old_volume_mm3':old,'case_volume_mm3':new,'issues':issues,'bodies':c.bRepBodies.count}))
