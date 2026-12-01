import adsk.core
import adsk.fusion
import json

BASE = r'C:\Users\jgrelet\Projects\Github\jgrelet\micropython\Pico2\weather_web_sensors\hardware\Boitier electronique\BME680 clip PETG'

def run(_context: str):
    app = adsk.core.Application.get()
    doc = app.activeDocument
    if doc.name != 'BME680 - clip Stevenson PETG':
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        doc.name = 'BME680 - clip Stevenson PETG'
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.unitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = design.rootComponent
    assert root.occurrences.count == 0, 'Le nouveau document doit etre vide'
    occurrence = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    component = occurrence.component
    component.name = 'Boitier BME680 avec clip'
    base = component.features.baseFeatures.add()
    base.name = 'Maillage original BME680'
    base.startEdit()
    component.meshBodies.add(BASE + r'\corps_source.stl', adsk.fusion.MeshUnits.MillimeterMeshUnit, base)
    base.finishEdit()
    mesh = component.meshBodies.item(0)
    convert_input = component.features.meshConvertFeatures.createInput([mesh])
    convert_input.meshConvertMethodType = adsk.fusion.MeshConvertMethodTypes.FacetedMeshConvertMethodType
    convert = component.features.meshConvertFeatures.add(convert_input)
    convert.name = 'Conversion exacte du corps original'
    body = component.bRepBodies.item(0)
    body.name = 'Corps BME680 original'
    print(json.dumps({'document':doc.name, 'solid':body.isSolid, 'volume_mm3':body.volume*1000, 'faces':body.faces.count, 'xz_normal':component.xZConstructionPlane.geometry.normal.asArray()}))
