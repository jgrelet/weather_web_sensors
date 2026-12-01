import adsk.core
import adsk.fusion
import json
from pathlib import Path

BASE = r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG'

def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    root = design.rootComponent
    case_occ = root.occurrences.item(0)
    component = case_occ.component
    clip = component.bRepBodies.itemByName('Clip PETG')
    original = component.bRepBodies.itemByName('Corps BME680 original')
    assert clip and original
    baseline = clip.volume*1000
    design.userParameters.itemByName('barre_largeur').expression = '14.2 mm'
    design.userParameters.itemByName('barre_epaisseur').expression = '5.2 mm'
    design.computeAll()
    variant = clip.volume*1000
    assert abs(variant-baseline-6.72)<0.02, 'Variation parametrique inattendue'
    design.userParameters.itemByName('barre_largeur').expression = '14 mm'
    design.userParameters.itemByName('barre_epaisseur').expression = '5 mm'
    design.computeAll()
    assert abs(clip.volume*1000-baseline)<0.001
    test_occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    test_component = test_occ.component
    test_component.name = 'Clip essai seul - PETG blanc'
    test_body = clip.copyToComponent(test_occ)
    assert test_body.parentComponent == test_component
    test_body.name = 'Clip essai 14x5'
    test_occ.isLightBulbOn = False
    tools = adsk.core.ObjectCollection.create()
    tools.add(clip)
    combine_input = component.features.combineFeatures.createInput(original,tools)
    combine_input.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
    combine_input.isKeepToolBodies = False
    combine = component.features.combineFeatures.add(combine_input)
    combine.name = 'Clip integre au corps original'
    case_body = component.bRepBodies.item(0)
    case_body.name = 'Boitier BME680 clip PETG'
    assert component.bRepBodies.count == 1 and case_body.isSolid
    assert abs(case_body.volume*1000-2171.15737)<0.03
    def imported_component(filename,name):
        occurrence = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        comp = occurrence.component
        comp.name = name
        base = comp.features.baseFeatures.add()
        base.name = 'Maillage original'
        base.startEdit()
        comp.meshBodies.add(BASE+'\\'+filename,adsk.fusion.MeshUnits.MillimeterMeshUnit,base)
        base.finishEdit()
        convert_input = comp.features.meshConvertFeatures.createInput([comp.meshBodies.item(0)])
        convert_input.meshConvertMethodType = adsk.fusion.MeshConvertMethodTypes.FacetedMeshConvertMethodType
        converted = comp.features.meshConvertFeatures.add(convert_input)
        converted.name = 'Conversion exacte du maillage original'
        body = comp.bRepBodies.item(0)
        body.name = name
        assert body.isSolid
        return occurrence,body
    lid_occ,lid_body = imported_component('couvercle_source.stl','Couvercle BME680 original')
    matrix = adsk.core.Matrix3D.create()
    matrix.translation = adsk.core.Vector3D.create(0,0,0.21)
    lid_occ.transform2 = matrix
    support_occ,support_body = imported_component('support_reference.stl','Reference support Stevenson - NE PAS IMPRIMER')
    matrix = adsk.core.Matrix3D.create()
    matrix.setWithArray([1,0,0,0, 0,0,1,-0.095, 0,-1,0,-2.004980927, 0,0,0,1])
    support_occ.transform2 = matrix
    entities = adsk.core.ObjectCollection.create()
    entities.add(case_occ)
    entities.add(lid_occ)
    entities.add(support_occ)
    interference_input = design.createInterferenceInput(entities)
    interference_input.areCoincidentFacesIncluded = False
    interferences = design.analyzeInterference(interference_input)
    collisions = []
    for result in interferences:
        collisions.append({'a':result.entityOne.name,'b':result.entityTwo.name,'volume_mm3':result.interferenceBody.volume*1000})
    support_occ.isLightBulbOn = False
    design.attributes.add('BME680','impression','PETG blanc; clip essai avant boitier; barre 14x5; pas gouttes 10 mm')
    component.description = 'Boitier original conserve, clip parametrique pour barre 14 x 5 mm. PETG blanc.'
    for library in app.materialLibraries:
        appearance = next((a for a in library.appearances if 'Plastic' in a.name and 'White' in a.name),None)
        if appearance:
            white = design.appearances.addByCopy(appearance,'PETG blanc - visuel')
            for body in [case_body,lid_body,test_body]:
                body.appearance = white
            break
    design.computeAll()
    health = []
    for index in range(design.timeline.count):
        obj = design.timeline.item(index).entity
        if hasattr(obj,'healthState') and obj.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            health.append({'name':obj.name,'message':obj.errorOrWarningMessage})
    report = {'source_volume_mm3':786.8030324895377,'clip_volume_mm3':baseline,'variant_volume_mm3':variant,'case_volume_mm3':case_body.volume*1000,'interferences':collisions,'feature_issues':health,'profile_constrained':component.sketches.item(0).isFullyConstrained,'pins_constrained':component.sketches.item(1).isFullyConstrained}
    Path(BASE+'\\Fusion_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    export = design.exportManager
    for body,filename in [(case_body,'Fusion_corps_brut.stl'),(test_body,'Fusion_clip_essai_brut.stl'),(lid_body,'Fusion_couvercle_brut.stl')]:
        options = export.createSTLExportOptions(body,BASE+'\\'+filename)
        options.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        options.isBinaryFormat = True
        assert export.execute(options)
    assert export.execute(export.createFusionArchiveExportOptions(BASE+'\\BME680_clip_Fusion.f3d'))
    assert export.execute(export.createFusionArchiveExportOptions(BASE+'\\Clip_essai_Fusion.f3d',test_component))
    camera = app.activeViewport.camera
    camera.eye = adsk.core.Point3D.create(4,5,-6)
    camera.target = adsk.core.Point3D.create(0,0,-0.4)
    camera.upVector = adsk.core.Vector3D.create(0,1,0)
    camera.isFitView = True
    app.activeViewport.camera = camera
    app.activeViewport.refresh()
    assert app.activeViewport.saveAsImageFile(BASE+'\\Fusion_apercu_clip.png',1200,900)
    print(json.dumps(report))
