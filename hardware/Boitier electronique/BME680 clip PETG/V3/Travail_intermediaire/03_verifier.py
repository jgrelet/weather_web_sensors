import adsk.core
import adsk.fusion
import json
from pathlib import Path

BASE=r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG\V3'

def run(_context: str):
    app=adsk.core.Application.get()
    design=adsk.fusion.Design.cast(app.activeProduct)
    if hasattr(design,'activateRootComponent'):design.activateRootComponent()
    root=design.rootComponent
    case,test,lid,support=[root.occurrences.item(i) for i in range(4)]
    design.computeAll()
    def interference(first,second):
        entities=adsk.core.ObjectCollection.create()
        entities.add(first);entities.add(second)
        inp=design.createInterferenceInput(entities)
        inp.areCoincidentFacesIncluded=False
        results=design.analyzeInterference(inp)
        return sum(result.interferenceBody.volume*1000 for result in results)
    closed=interference(case,lid)
    support_overlap=interference(case,support)
    latch=lid.component.features.extrudeFeatures.itemByName('Cran de verrouillage lateral - appuyer pour ouvrir')
    latch.isSuppressed=True
    design.computeAll()
    slide=[]
    for offset in [-18,-16,-14,-12,-10,-8,-6,-4,-2,0]:
        matrix=adsk.core.Matrix3D.create()
        matrix.translation=adsk.core.Vector3D.create(0,offset/10,0.21)
        lid.transform2=matrix
        adsk.doEvents()
        slide.append({'offset_y_mm':offset,'overlap_mm3':interference(case,lid)})
    matrix=adsk.core.Matrix3D.create()
    matrix.translation=adsk.core.Vector3D.create(0,0,0.21)
    lid.transform2=matrix
    if design.snapshots.hasPendingSnapshot:design.snapshots.add()
    latch.isSuppressed=False
    design.computeAll()
    final_closed=interference(case,lid)
    issues=[]
    for index in range(design.timeline.count):
        obj=design.timeline.item(index).entity
        if hasattr(obj,'healthState') and obj.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            issues.append({'name':obj.name,'message':obj.errorOrWarningMessage})
    pin_faces=[]
    for face in case.component.bRepBodies.item(0).faces:
        cylinder=adsk.core.Cylinder.cast(face.geometry)
        if cylinder and abs(cylinder.radius-0.1)<1e-6:
            pin_faces.append({'diameter_mm':cylinder.radius*20,'origin_mm':[v*10 for v in cylinder.origin.asArray()]})
    report={'revision':'V3','pins':pin_faces,'case_solid_count':case.component.bRepBodies.count,'lid_solid_count':lid.component.bRepBodies.count,'case_volume_mm3':case.component.bRepBodies.item(0).volume*1000,'lid_volume_mm3':lid.component.bRepBodies.item(0).volume*1000,'clip_volume_mm3':test.component.bRepBodies.item(0).volume*1000,'closed_overlap_mm3':closed,'support_overlap_mm3':support_overlap,'slide_without_catch':slide,'closed_after_restoring_catch_mm3':final_closed,'issues':issues,'centre_thickness_mm':1.2,'edge_thickness_mm':0.8,'guide_opening_mm':1.2,'tongue_length_mm':8.5,'tongue_width_mm':1.0,'tongue_relief_mm':0.5,'catch_lateral_engagement_mm':0.4,'mechanical_elasticity_tested':False}
    Path(BASE+'\\Verification_Fusion_V3.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
