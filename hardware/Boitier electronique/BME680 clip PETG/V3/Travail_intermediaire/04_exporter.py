import adsk.core
import adsk.fusion
import math
import json
from pathlib import Path

BASE=r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG\V3'

def run(_context: str):
    app=adsk.core.Application.get()
    main_doc=app.activeDocument
    assert main_doc.name=='BME680 - fermeture a glissieres V3'
    main=adsk.fusion.Design.cast(app.activeProduct)
    report=json.loads(Path(BASE+'\\Verification_Fusion_V3.json').read_text(encoding='utf-8'))
    assert not report['issues']
    assert report['closed_overlap_mm3']<0.001 and report['closed_after_restoring_catch_mm3']<0.001
    assert report['support_overlap_mm3']<0.001
    assert all(p['overlap_mm3']<0.001 for p in report['slide_without_catch'])
    assert len(report['pins'])==2 and all(abs(p['diameter_mm']-2)<1e-6 for p in report['pins'])
    root=main.rootComponent
    case,test,lid,support=[root.occurrences.item(i) for i in range(4)]
    assert case.component.bRepBodies.count==1 and lid.component.bRepBodies.count==1
    assert abs(case.component.bRepBodies.item(0).volume*1000-report['case_volume_mm3'])<0.001
    assert abs(lid.component.bRepBodies.item(0).volume*1000-report['lid_volume_mm3'])<0.001
    case.component.name='Boitier V3 - glissieres et picots carte 2 mm'
    case.component.bRepBodies.item(0).name='Boitier BME680 V3'
    case.component.description='Glissieres captives avec cran lateral, picots de carte diametre 2 mm. Clip de barre V2 conserve.'
    lid.component.description='Capot plein 1.2 mm au centre, bords et languette 0.8 mm. Appuyer sur le cran lateral pour retirer.'
    test.isLightBulbOn=False;support.isLightBulbOn=False
    main.attributes.add('BME680','revision_V3','Picots carte 2 mm; capot central 1.2 mm; glissieres et cran lateral de deverrouillage.')
    camera=app.activeViewport.camera
    camera.eye=adsk.core.Point3D.create(5,-8,6)
    camera.target=adsk.core.Point3D.create(0,0,-0.4)
    camera.upVector=adsk.core.Vector3D.create(0,1,0)
    camera.isFitView=True
    app.activeViewport.camera=camera
    assert main.exportManager.execute(main.exportManager.createFusionArchiveExportOptions(BASE+'\\BME680_V3_Fusion.f3d'))
    manager=adsk.fusion.TemporaryBRepManager.get()
    case_copy=manager.copy(case.component.bRepBodies.item(0))
    lid_copy=manager.copy(lid.component.bRepBodies.item(0))
    matrix=adsk.core.Matrix3D.create()
    matrix.setToRotation(-math.pi/2,adsk.core.Vector3D.create(1,0,0),adsk.core.Point3D.create(0,0,0))
    matrix.translation=adsk.core.Vector3D.create(0,0,1.13)
    assert manager.transform(case_copy,matrix)
    matrix=adsk.core.Matrix3D.create()
    matrix.translation=adsk.core.Vector3D.create(3.2,0,0.0400000103)
    assert manager.transform(lid_copy,matrix)
    doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.name='BME680 V3 - plateau impression'
    design=adsk.fusion.Design.cast(app.activeProduct)
    design.designType=adsk.fusion.DesignTypes.ParametricDesignType
    design.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    component=design.rootComponent
    def add(temporary,name):
        feature=component.features.baseFeatures.add()
        feature.startEdit()
        component.bRepBodies.add(temporary,feature)
        feature.finishEdit()
        body=component.bRepBodies.item(component.bRepBodies.count-1)
        body.name=name
        return body
    printed_case=add(case_copy,'Boitier V3 - sur chant')
    printed_lid=add(lid_copy,'Capot V3 verrouillable - a plat')
    export=design.exportManager
    results={}
    for body,filename in [(printed_case,'Boitier_BME680_V3.stl'),(printed_lid,'Capot_verrouillable_V3.stl')]:
        options=export.createSTLExportOptions(body,BASE+'\\'+filename)
        options.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        options.isBinaryFormat=True
        results[filename]=export.execute(options)
    for geometry,filename in [(component,'BME680_V3_plateau.3mf'),(printed_lid,'Capot_verrouillable_V3.3mf')]:
        options=export.createC3MFExportOptions(geometry,BASE+'\\'+filename)
        options.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        results[filename]=export.execute(options)
    assert all(results.values())
    main_doc.activate()
    print(json.dumps(results))
