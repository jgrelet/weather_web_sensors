import adsk.core,adsk.fusion,json
def run(_context: str):
 app=adsk.core.Application.get();d=adsk.fusion.Design.cast(app.activeProduct)
 assert app.activeDocument.name=='BME680 - clip Stevenson PETG V2'
 c=d.rootComponent.occurrences.item(0).component
 for name,value,comment in [('sortie_fils_largeur','10 mm','Largeur utile du passage de fils'),('sortie_fils_hauteur','4 mm','Hauteur utile sous la face inferieure du capot ferme')]:
  d.userParameters.add(name,adsk.core.ValueInput.createByString(value),'mm',comment)
 inp=c.constructionPlanes.createInput();inp.setByOffset(c.xZConstructionPlane,adsk.core.ValueInput.createByString('11.5 mm'))
 plane=c.constructionPlanes.add(inp);plane.name='Plan sortie fils opposee au capteur'
 sketch=c.sketches.add(plane);sketch.name='Encoche fils 10 x 4 utiles sous capot'
 # Le capot ferme presente sa face inferieure a Z=1.7 mm.
 # La decoupe remonte jusqu'au bord superieur du boitier pour charger les fils.
 low=1.7-4.0; high=3.6
 p0=sketch.modelToSketchSpace(adsk.core.Point3D.create(-0.5,1.15,low/10))
 p1=sketch.modelToSketchSpace(adsk.core.Point3D.create(0.5,1.15,high/10))
 lines=sketch.sketchCurves.sketchLines.addTwoPointRectangle(p0,p1)
 # Rectangle contraint par sa largeur, sa hauteur et la position du premier coin.
 first=lines.item(0).startSketchPoint
 corner=lines.item(0).endSketchPoint
 end=lines.item(1).endSketchPoint
 dim=sketch.sketchDimensions.addDistanceDimension(first,corner,adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation,adsk.core.Point3D.create(0,0.5,0))
 dim.parameter.expression='sortie_fils_largeur'
 dim=sketch.sketchDimensions.addDistanceDimension(corner,end,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,adsk.core.Point3D.create(0.8,0,0))
 dim.parameter.expression='sortie_fils_hauteur + 1.9 mm'
 dim=sketch.sketchDimensions.addDistanceDimension(sketch.originPoint,first,adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation,adsk.core.Point3D.create(-0.3,0.6,0))
 dim.parameter.expression='sortie_fils_largeur/2'
 dim=sketch.sketchDimensions.addDistanceDimension(sketch.originPoint,first,adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,adsk.core.Point3D.create(-0.8,0.1,0))
 dim.parameter.expression='sortie_fils_hauteur - 1.7 mm'
 before=c.bRepBodies.item(0).volume*1000
 cut=c.features.extrudeFeatures.addSimple(sketch.profiles.item(0),adsk.core.ValueInput.createByString('-1.2 mm'),adsk.fusion.FeatureOperations.CutFeatureOperation)
 cut.name='Encoche laterale ouverte pour fils soudes'
 sketch.isVisible=False;plane.isLightBulbOn=False
 d.computeAll()
 print(json.dumps({'removed_mm3':before-c.bRepBodies.item(0).volume*1000,'opening_useful_mm':[10,4],'body_notch_height_mm':5.8,'solid':c.bRepBodies.item(0).isSolid,'sketch_constrained':sketch.isFullyConstrained}))
