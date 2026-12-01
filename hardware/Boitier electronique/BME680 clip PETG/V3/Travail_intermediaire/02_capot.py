def run(_context: str):
    app=adsk.core.Application.get()
    assert app.activeDocument.name=='BME680 - fermeture a glissieres V3'
    design=adsk.fusion.Design.cast(app.activeProduct)
    lid_occ=design.rootComponent.occurrences.item(2)
    lid_occ.activate()
    lid=lid_occ.component
    lid.name='Capot V3 renforce avec languette de verrouillage'
    before=lid.bRepBodies.item(0).volume*1000
    assert abs(before-267.9280875797)<0.001
    reinforcement=plane_sketch(lid,lid.xYConstructionPlane,'0.4 mm','Renfort central du capot et de la prise')
    rectangle(reinforcement,-7.65,-5.7,7.65,9.7)
    rectangle(reinforcement,-2.8,-9.8,2.8,-5.5)
    extrude(lid,reinforcement,'capot_epaisseur_centre - 0.8 mm',adsk.fusion.FeatureOperations.JoinFeatureOperation,'Capot central epaisseur 1.2 mm')
    after_reinforcement=lid.bRepBodies.item(0).volume*1000
    slots=plane_sketch(lid,lid.xYConstructionPlane,'-0.5 mm','Fentes de la languette souple laterale')
    rectangle(slots,7.85,-5,8.35,4)
    rectangle(slots,7.85,-5,9.4,-4.5)
    extrude(lid,slots,'1.5 mm',adsk.fusion.FeatureOperations.CutFeatureOperation,'Languette laterale 8.5 x 1 x 0.8 mm')
    catch=plane_sketch(lid,lid.xYConstructionPlane,'-0.4 mm','Cran lateral avec rampe insertion')
    polygon_world(catch,[(9.2,-4.4,-0.4),(9.95,-4.4,-0.4),(9.95,-4.0,-0.4),(9.35,-3.1,-0.4),(9.2,-3.1,-0.4)])
    feature=extrude(lid,catch,'0.8 mm',adsk.fusion.FeatureOperations.JoinFeatureOperation,'Cran de verrouillage lateral - appuyer pour ouvrir')
    design.computeAll()
    body=lid.bRepBodies.item(0)
    body.name='Capot V3 a glissieres et cran lateral'
    assert lid.bRepBodies.count==1 and body.isSolid
    assert abs(body.boundingBox.maxPoint.z-0.08)<1e-6
    print(json.dumps({'reinforcement_added_mm3':after_reinforcement-before,'lid_volume_mm3':body.volume*1000,'lid_solid_count':lid.bRepBodies.count,'centre_thickness_mm':1.2,'edge_and_tongue_thickness_mm':0.8,'latch_feature':feature.name,'sketches_constrained':[s.isFullyConstrained for s in [reinforcement,slots,catch]]}))
