import adsk.core
import adsk.fusion
import json
from pathlib import Path

BASE=r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG\V2'

def run(_context: str):
    app=adsk.core.Application.get()
    assert app.activeDocument.name=='BME680 - clip Stevenson PETG V2'
    design=adsk.fusion.Design.cast(app.activeProduct)
    root=design.rootComponent
    case,test,lid,support=[root.occurrences.item(i) for i in range(4)]
    notch=case.component.sketches.item(2)
    for line in notch.sketchCurves.sketchLines:
        if line.startSketchPoint.isFullyConstrained and line.endSketchPoint.isFullyConstrained: continue
        a=line.startSketchPoint.geometry;b=line.endSketchPoint.geometry
        if abs(a.y-b.y)<1e-7: notch.geometricConstraints.addHorizontal(line)
        elif abs(a.x-b.x)<1e-7: notch.geometricConstraints.addVertical(line)
    design.computeAll()
    pairs=[]
    for first,second in [(case,support),(case,lid)]:
        entities=adsk.core.ObjectCollection.create()
        entities.add(first);entities.add(second)
        analysis=design.createInterferenceInput(entities)
        analysis.areCoincidentFacesIncluded=False
        results=design.analyzeInterference(analysis)
        pairs.append({'a':first.component.name,'b':second.component.name,'overlap_mm3':sum(x.interferenceBody.volume*1000 for x in results)})
    issues=[]
    for i in range(design.timeline.count):
        obj=design.timeline.item(i).entity
        if hasattr(obj,'healthState') and obj.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            issues.append({'name':obj.name,'message':obj.errorOrWarningMessage})
    body=case.component.bRepBodies.item(0)
    test_body=test.component.bRepBodies.item(0)
    pins=case.component.sketches.item(1)
    centres=[circle.centerSketchPoint.geometry.y*10 for circle in pins.sketchCurves.sketchCircles]
    lower=(design.userParameters.itemByName('clip_depart').value-design.userParameters.itemByName('clip_hauteur').value)*10
    upper=design.userParameters.itemByName('clip_depart').value*10
    radius=design.userParameters.itemByName('pion_diametre').value*5
    margins=[min(centres)-radius-lower,upper-max(centres)-radius]
    assert all(abs(margin-1.8)<0.001 for margin in margins)
    assert abs(body.volume*1000-2368.65016304521)<0.02
    assert notch.isFullyConstrained
    assert abs(lid.component.bRepBodies.item(0).volume*1000-267.9280875797)<0.01
    assert all(pair['overlap_mm3']<0.001 for pair in pairs)
    assert not issues
    assert case.component.bRepBodies.count == 1 and body.isSolid
    assert pins.isFullyConstrained and case.component.sketches.item(0).isFullyConstrained
    report={'revision':'V2 - fils soudes','cable_opening_useful_mm':[10,4],'body_notch_open_height_mm':5.8,'lid_window_closed':True,'notch_constrained':notch.isFullyConstrained,'parameters':{p.name:p.expression for p in design.userParameters},'pin_centres_mm':centres,'edge_material_mm':margins,'fit_pairs':pairs,'issues':issues,'clip_volume_mm3':test_body.volume*1000,'case_volume_mm3':body.volume*1000,'case_single_solid':case.component.bRepBodies.count==1 and body.isSolid,'profile_fully_constrained':case.component.sketches.item(0).isFullyConstrained,'pins_fully_constrained':pins.isFullyConstrained}
    Path(BASE+'\\Verification_Fusion_V2.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    design.attributes.add('BME680','revision_V2','Retour impression : jeux -0.2 mm, crochets +1 mm vers interieur, pions +3 mm, hauteur 16 mm et pions centres.')
    case.component.description='V2 PETG blanc - clip 16 mm, logement 14.2 x 5.1 mm, crochets 1.7 mm, pions 3.6 mm centres.'
    test.isLightBulbOn=False
    support.isLightBulbOn=False
    camera=app.activeViewport.camera
    camera.isFitView=True
    app.activeViewport.camera=camera
    export=design.exportManager
    assert export.execute(export.createFusionArchiveExportOptions(BASE+'\\BME680_clip_V2_Fusion.f3d'))
    print(json.dumps(report))
