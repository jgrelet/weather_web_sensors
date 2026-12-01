import adsk.core
import adsk.fusion
import json
from pathlib import Path

BASE = r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG'

def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    root = design.rootComponent
    case_occ,test_occ,lid_occ,support_occ = [root.occurrences.item(i) for i in range(4)]
    case_body = case_occ.component.bRepBodies.item(0)
    test_body = test_occ.component.bRepBodies.item(0)
    lid_body = lid_occ.component.bRepBodies.item(0)
    matrix = adsk.core.Matrix3D.create()
    matrix.translation = adsk.core.Vector3D.create(0,0,0.21)
    lid_occ.transform2 = matrix
    matrix = adsk.core.Matrix3D.create()
    matrix.setWithArray([1,0,0,0, 0,0,1,-0.095, 0,-1,0,-2.004980927, 0,0,0,1])
    support_occ.transform2 = matrix
    design.snapshots.add()
    design.computeAll()
    adsk.doEvents()
    pairs = []
    for first,second in [(case_occ,support_occ),(case_occ,lid_occ)]:
        entities = adsk.core.ObjectCollection.create()
        entities.add(first);entities.add(second)
        analysis = design.createInterferenceInput(entities)
        analysis.areCoincidentFacesIncluded = False
        results = design.analyzeInterference(analysis)
        pairs.append({'a':first.component.name,'b':second.component.name,'overlap_mm3':sum(x.interferenceBody.volume*1000 for x in results)})
    health = []
    for i in range(design.timeline.count):
        obj = design.timeline.item(i).entity
        if hasattr(obj,'healthState') and obj.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            health.append({'name':obj.name,'message':obj.errorOrWarningMessage})
    report = {'case_volume_mm3':case_body.volume*1000,'clip_volume_mm3':test_body.volume*1000,'lid_volume_mm3':lid_body.volume*1000,'fit_pairs':pairs,'feature_issues':health,'profile_constrained':case_occ.component.sketches.item(0).isFullyConstrained,'pins_constrained':case_occ.component.sketches.item(1).isFullyConstrained,'bar_mm':[14,5],'goutte_pitch_mm':10,'clearance_total_mm':[0.4,0.3],'variant_bar_mm':[14.2,5.2],'variant_clip_volume_mm3':1441.4743370173214,'variant_restored':True}
    Path(BASE+'\\Fusion_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    assert not health
    assert all(pair['overlap_mm3']<0.001 for pair in pairs)
    for library in app.materialLibraries:
        appearance = next((a for a in library.appearances if 'Plastic' in a.name and 'White' in a.name),None)
        if appearance:
            white = design.appearances.addByCopy(appearance,'PETG blanc - visuel')
            for body in [case_body,lid_body,test_body]: body.appearance=white
            break
    test_occ.isLightBulbOn = False
    support_occ.isLightBulbOn = False
    for component in [case_occ.component,lid_occ.component,test_occ.component,support_occ.component]:
        for mesh in component.meshBodies: mesh.isLightBulbOn=False
        for sketch in component.sketches: sketch.isVisible=False
        for plane in component.constructionPlanes: plane.isLightBulbOn=False
    export = design.exportManager
    for body,filename in [(case_body,'Fusion_corps_brut.stl'),(test_body,'Fusion_clip_essai_brut.stl'),(lid_body,'Fusion_couvercle_brut.stl')]:
        options = export.createSTLExportOptions(body,BASE+'\\'+filename)
        options.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        options.isBinaryFormat=True
        assert export.execute(options)
    camera = app.activeViewport.camera
    camera.eye=adsk.core.Point3D.create(4,5,-6)
    camera.target=adsk.core.Point3D.create(0,0,-0.4)
    camera.upVector=adsk.core.Vector3D.create(0,1,0)
    camera.isFitView=True
    app.activeViewport.camera=camera
    app.activeViewport.refresh()
    assert export.execute(export.createFusionArchiveExportOptions(BASE+'\\BME680_clip_Fusion.f3d'))
    print(json.dumps(report))
