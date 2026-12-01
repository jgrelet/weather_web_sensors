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

def run(_context: str):
    app=adsk.core.Application.get()
    assert app.activeDocument.name=='BME680 - fermeture a glissieres V3'
    design=adsk.fusion.Design.cast(app.activeProduct)
    case_occ=design.rootComponent.occurrences.item(0)
    case_occ.activate()
    case=case_occ.component
    for name,value,comment in [
        ('picots_carte_diametre','2 mm','Diametre des deux picots internes de la carte'),
        ('glissiere_jeu_z','0.4 mm','Jeu vertical total autour des bords de capot de 0.8 mm'),
        ('capot_epaisseur_centre','1.2 mm','Epaisseur renforcee au centre du capot'),
    ]:
        design.userParameters.add(name,adsk.core.ValueInput.createByString(value),'mm',comment)
    before=case.bRepBodies.item(0).volume*1000
    pins=plane_sketch(case,case.xYConstructionPlane,'-2.7 mm','Reduction picots carte a diametre 2 mm')
    for x in [-5.65,5.65]:
        outer=pins.sketchCurves.sketchCircles.addByCenterRadius(point(x,-2.6),0.13)
        outer.isFixed=True
        inner=pins.sketchCurves.sketchCircles.addByCenterRadius(point(x,-2.6),0.1)
        inner.centerSketchPoint.isFixed=True
        dimension=pins.sketchDimensions.addDiameterDimension(inner,point(x+2,-1))
        dimension.parameter.expression='picots_carte_diametre'
    extrude(case,pins,'4.5 mm',adsk.fusion.FeatureOperations.CutFeatureOperation,'Picots carte diametre 2 mm',True)
    after_pins=case.bRepBodies.item(0).volume*1000
    for name,offset in [('Appuis inferieurs','1.7 mm - glissiere_jeu_z/2 - 0.8 mm'),('Lev res de retenue superieures','2.5 mm + glissiere_jeu_z/2')]:
        sketch=plane_sketch(case,case.xYConstructionPlane,offset,name+' des deux glissieres')
        rectangle(sketch,-9.75,-7,-8.75,10.5)
        rectangle(sketch,8.75,-7,9.75,10.5)
        extrude(case,sketch,'0.8 mm',adsk.fusion.FeatureOperations.JoinFeatureOperation,name)
    entry=plane_sketch(case,case.xZConstructionPlane,'-11.6 mm','Entree des glissieres et du capot renforce')
    polygon_world(entry,[(-9.5,-11.6,1.5),(9.5,-11.6,1.5),(9.5,-11.6,2.7),(7.9,-11.6,2.7),(7.9,-11.6,3.1),(-7.9,-11.6,3.1),(-7.9,-11.6,2.7),(-9.5,-11.6,2.7)])
    extrude(case,entry,'5.8 mm',adsk.fusion.FeatureOperations.CutFeatureOperation,'Passage entree de capot')
    window=plane_sketch(case,case.yZConstructionPlane,'8.7 mm','Fenetre laterale de deverrouillage')
    corners=[(8.7,-4.6,1.3),(8.7,-1.2,1.3),(8.7,-1.2,2.9),(8.7,-4.6,2.9)]
    polygon_world(window,corners)
    extrude(case,window,'1.9 mm',adsk.fusion.FeatureOperations.CutFeatureOperation,'Logement et acces au cran lateral')
    design.computeAll()
    cylinders=[]
    for face in case.bRepBodies.item(0).faces:
        cylinder=adsk.core.Cylinder.cast(face.geometry)
        if cylinder and abs(cylinder.radius-0.1)<1e-6:
            cylinders.append({'diameter_mm':cylinder.radius*20,'origin_mm':[v*10 for v in cylinder.origin.asArray()]})
    assert len(cylinders)==2
    assert case.bRepBodies.count==1 and case.bRepBodies.item(0).isSolid
    print(json.dumps({'pin_material_removed_mm3':before-after_pins,'pins':cylinders,'case_volume_mm3':case.bRepBodies.item(0).volume*1000,'case_solid_count':case.bRepBodies.count,'entry_constrained':entry.isFullyConstrained,'window_constrained':window.isFullyConstrained}))
