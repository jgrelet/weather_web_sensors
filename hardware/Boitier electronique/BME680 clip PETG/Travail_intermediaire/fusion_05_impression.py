import adsk.core
import adsk.fusion
import json
import math

BASE = r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG'

def run(_context: str):
    app = adsk.core.Application.get()
    main_doc = app.activeDocument
    main_design = adsk.fusion.Design.cast(app.activeProduct)
    root = main_design.rootComponent
    manager = adsk.fusion.TemporaryBRepManager.get()
    case = manager.copy(root.occurrences.item(0).component.bRepBodies.item(0))
    test = manager.copy(root.occurrences.item(1).component.bRepBodies.item(0))
    lid = manager.copy(root.occurrences.item(2).component.bRepBodies.item(0))
    matrix = adsk.core.Matrix3D.create()
    matrix.setToRotation(-math.pi/2,adsk.core.Vector3D.create(1,0,0),adsk.core.Point3D.create(0,0,0))
    matrix.translation = adsk.core.Vector3D.create(0,0,1.13)
    assert manager.transform(case,matrix)
    assert manager.transform(test,matrix)
    matrix = adsk.core.Matrix3D.create()
    matrix.translation = adsk.core.Vector3D.create(3.2,0,0.0400000095)
    assert manager.transform(lid,matrix)
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.name = 'BME680 - plateau impression PETG'
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.unitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    plate_occ = design.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    plate = plate_occ.component
    plate.name = 'Plateau boitier et couvercle'
    def add_body(component,temporary,name):
        feature = component.features.baseFeatures.add()
        feature.startEdit()
        component.bRepBodies.add(temporary,feature)
        feature.finishEdit()
        body = component.bRepBodies.item(component.bRepBodies.count-1)
        body.name = name
        return body
    case_body = add_body(plate,case,'Boitier BME680 clip PETG - sur chant')
    lid_body = add_body(plate,lid,'Couvercle original - a plat')
    test_occ = design.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    test_component = test_occ.component
    test_component.name = 'Clip essai seul'
    test_body = add_body(test_component,test,'Clip essai 14x5 - sur chant')
    export = design.exportManager
    results = {}
    for body,filename in [(case_body,'Boitier_BME680_clip_PETG.stl'),(test_body,'Clip_essai_14x5_PETG.stl'),(lid_body,'Couvercle_BME680_original.stl')]:
        options = export.createSTLExportOptions(body,BASE+'\\'+filename)
        options.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        options.isBinaryFormat=True
        results[filename]=export.execute(options)
    for geometry,filename in [(plate,'BME680_clip_plateau_Fusion.3mf'),(test_body,'Clip_essai_14x5_Fusion.3mf')]:
        options=export.createC3MFExportOptions(geometry,BASE+'\\'+filename)
        options.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        results[filename]=export.execute(options)
    test_occ.isLightBulbOn=False
    main_doc.activate()
    print(json.dumps(results))
