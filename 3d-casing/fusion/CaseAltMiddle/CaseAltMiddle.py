# Fusion script: MIDDLE EXTENSION for the alternative case (see 3d-casing/decisions_alt.md, A5)
#
# A 20 mm tall ring that goes between the bottom and the top half of CaseAlt (fusion/CaseAlt/CaseAlt.py)
# and makes the case 20 mm taller (50 -> 70 mm). Same footprint, corners and coupling as CaseAlt.
#
# Conventions: U=+Z, D=-Z, N=+Y, S=-Y, E=+X, W=-X. Z = 0 is the extension's own bottom face.
#
# - bottom: behaves like the top half's mating face -> recess for the bottom half's lip
#   (wall 2 mm there, then a 45° step out to 3.4 mm so it prints without supports, bottom face on the bed)
# - top:    behaves like the bottom half's mating face -> 3.4 mm walls + the same lip, cut around the bosses
# - 4 corner bosses (Ø11) with a Ø3.4 through hole: one long M3 from the bottom half's counterbore
#   through the extension into the captive nut in the top half
# - hex nut pockets open at the bottom face, same as the top half's (5.7 AF x 2.5 mm)
#
# Run in Fusion: Utilities > Add-Ins > Scripts and Add-Ins > "+" > Script from my computer
#                > pick this folder > Run.
import math, os
import adsk.core, adsk.fusion, traceback

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- Case (mm) — must match CaseAlt.py ----
LENGTH = 170.0      # X  (W -> E)
WIDTH = 140.0       # Y  (S -> N)   (base design fusion/Case: 120)
RADIUS = 5.0        # vertical edge rounding (outer)
WALL = 2.0

# ---- Extension ----
EXT_H = 20.0        # height of the extension (mating face to mating face)

# ---- Coupling (D2) — must match CaseAlt.py ----
BOSS_D = 11.0
BOSS_INSET = 6.5
HOLE_D = 3.4
NUT_AF = 5.7
NUT_POCKET = 2.5

# ---- Lip (D2) — must match CaseAlt.py ----
LIP_H = 2.5
LIP_T = 1.2
LIP_CLR = 0.2
LIP_BOSS_CLR = 0.3
BOTTOM_WALL = WALL + LIP_CLR + LIP_T   # 3.4
LIP_RECESS_CLR = 0.5                   # recess for the lower lip is this much deeper than the lip

# ---- Export ----
EXPORT_PRINT = True
PRINT_DIR = os.path.normpath(os.path.join(HERE, '..', '..', 'print', 'alt'))


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface

        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        root = design.rootComponent
        feats = root.features
        NEW = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
        CUT = adsk.fusion.FeatureOperations.CutFeatureOperation
        JOIN = adsk.fusion.FeatureOperations.JoinFeatureOperation

        # ---------- helpers (inputs in mm, API works in cm) ----------
        def P(x, y, z=0.0):
            return adsk.core.Point3D.create(x / 10.0, y / 10.0, z / 10.0)

        def VI(mm):
            return adsk.core.ValueInput.createByReal(mm / 10.0)

        def sketch_at(z, name):
            if abs(z) < 1e-9:
                plane = root.xYConstructionPlane
            else:
                pin = root.constructionPlanes.createInput()
                pin.setByOffset(root.xYConstructionPlane, VI(z))
                plane = root.constructionPlanes.add(pin)
                plane.isLightBulbOn = False
            sk = root.sketches.add(plane)
            sk.name = name
            return sk

        def rounded_rect(sk, L, W, r):
            hx, hy = L / 2.0, W / 2.0
            arcs = sk.sketchCurves.sketchArcs
            corners = [(hx - r, hy - r, 0), (-hx + r, hy - r, 90),
                       (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)]
            made = []
            for x, y, a in corners:
                sx = x + r * math.cos(math.radians(a))
                sy = y + r * math.sin(math.radians(a))
                made.append(arcs.addByCenterStartSweep(P(x, y), P(sx, sy), math.pi / 2))
            lines = sk.sketchCurves.sketchLines
            for i in range(4):
                lines.addByTwoPoints(made[i].endSketchPoint, made[(i + 1) % 4].startSketchPoint)

        def inset_rect(d):
            """Rounded rectangle `d` mm inside the outer outline."""
            return (LENGTH - 2 * d, WIDTH - 2 * d, max(RADIUS - d, 0.1))

        def hexagon(sk, cx, cy, af):
            R = af / math.sqrt(3.0)
            pts = [P(cx + R * math.cos(math.radians(60 * k)), cy + R * math.sin(math.radians(60 * k)))
                   for k in range(6)]
            lines = sk.sketchCurves.sketchLines
            first = prev = lines.addByTwoPoints(pts[0], pts[1])
            for k in range(2, 6):
                prev = lines.addByTwoPoints(prev.endSketchPoint, pts[k])
            lines.addByTwoPoints(prev.endSketchPoint, first.startSketchPoint)

        def circles(sk, centres, d):
            for x, y in centres:
                sk.sketchCurves.sketchCircles.addByCenterRadius(P(x, y), d / 20.0)

        def all_profiles(sk):
            coll = adsk.core.ObjectCollection.create()
            for p in sk.profiles:
                coll.add(p)
            return coll

        def profiles_by_area(sk, keep):
            coll = adsk.core.ObjectCollection.create()
            for p in sk.profiles:
                if keep(p.areaProperties().area * 100.0):
                    coll.add(p)
            return coll

        def extrude(profiles, h, op, targets=None):
            inp = feats.extrudeFeatures.createInput(profiles, op)
            inp.setDistanceExtent(False, VI(h))
            if targets:
                inp.participantBodies = targets
            return feats.extrudeFeatures.add(inp)

        def combine(target, tools, op):
            coll = adsk.core.ObjectCollection.create()
            for t in tools:
                coll.add(t)
            inp = feats.combineFeatures.createInput(target, coll)
            inp.operation = op
            inp.isKeepToolBodies = False
            return feats.combineFeatures.add(inp)

        def bodies_of(feature):
            return [feature.bodies.item(i) for i in range(feature.bodies.count)]

        def prism(z, rect, h, name):
            sk = sketch_at(z, name)
            rounded_rect(sk, *rect)
            return extrude(sk.profiles.item(0), h, NEW).bodies.item(0)

        bx, by = LENGTH / 2.0 - BOSS_INSET, WIDTH / 2.0 - BOSS_INSET
        bosses = [(bx, by), (-bx, by), (-bx, -by), (bx, -by)]
        recess_h = LIP_H + LIP_RECESS_CLR           # 3.0: 2 mm wall up to here
        step = BOTTOM_WALL - WALL                   # 1.4: 45° step from 2 mm to 3.4 mm wall
        if recess_h + step >= EXT_H:
            ui.messageBox('EXT_H too small for the lip recess.')
            return

        # ================= RING =================
        ring = prism(0, inset_rect(0), EXT_H, 'Outer')
        ring.name = 'Middle'

        # interior: 3.4 mm walls full height ...
        cavity = prism(0, inset_rect(BOTTOM_WALL), EXT_H, 'Cavity')
        # ... widened to a 2 mm wall at the bottom: recess for the bottom half's lip
        recess = prism(0, inset_rect(WALL), recess_h, 'Lip recess')
        # 45° transition 2 mm -> 3.4 mm wall above the recess (prints without supports, bottom on the bed)
        sk1 = sketch_at(recess_h, 'Lip recess chamfer low')
        rounded_rect(sk1, *inset_rect(WALL))
        sk2 = sketch_at(recess_h + step, 'Lip recess chamfer high')
        rounded_rect(sk2, *inset_rect(BOTTOM_WALL))
        li = feats.loftFeatures.createInput(NEW)
        li.loftSections.add(sk1.profiles.item(0))
        li.loftSections.add(sk2.profiles.item(0))
        li.isSolid = True
        chamfer = feats.loftFeatures.add(li).bodies.item(0)
        combine(cavity, [recess, chamfer], JOIN)

        # keep the full-height corner bosses (as in CaseAlt; the lips are cut around them)
        sk = sketch_at(0, 'Bosses')
        circles(sk, bosses, BOSS_D)
        combine(cavity, bodies_of(extrude(all_profiles(sk), EXT_H, NEW)), CUT)
        combine(ring, [cavity], CUT)

        # ================= LIP ON TOP (same as the bottom half) =================
        sk = sketch_at(EXT_H, 'Lip')
        rounded_rect(sk, *inset_rect(WALL + LIP_CLR))
        rounded_rect(sk, *inset_rect(BOTTOM_WALL))
        areas = [p.areaProperties().area * 100.0 for p in sk.profiles]
        lip = extrude(profiles_by_area(sk, lambda a: a <= min(areas) + 1e-6), LIP_H, NEW).bodies.item(0)
        sk = sketch_at(EXT_H, 'Lip boss clearance')
        circles(sk, bosses, BOSS_D + 2 * LIP_BOSS_CLR)
        combine(lip, bodies_of(extrude(all_profiles(sk), LIP_H, NEW)), CUT)
        # the boss cut splits the lip into 4 pieces: join them all (D14-C2)
        lip_pieces = [b for b in root.bRepBodies
                      if b.name != 'Middle' and abs(b.boundingBox.minPoint.z - EXT_H / 10.0) < 1e-4]
        if len(lip_pieces) != 4:
            ui.messageBox(f'Lip: expected 4 pieces, got {len(lip_pieces)}.')
        combine(ring, lip_pieces, JOIN)

        # ================= COUPLING: through holes + nut pockets at the bottom =================
        sk = sketch_at(0, 'Coupling nut pockets')
        for x, y in bosses:
            hexagon(sk, x, y, NUT_AF)
        extrude(all_profiles(sk), NUT_POCKET, CUT, [ring])
        sk = sketch_at(0, 'Coupling holes')
        circles(sk, bosses, HOLE_D)
        extrude(all_profiles(sk), EXT_H, CUT, [ring])

        for s in root.sketches:
            s.isVisible = False
        app.activeViewport.fit()

        # ================= EXPORT =================
        if EXPORT_PRINT:
            os.makedirs(PRINT_DIR, exist_ok=True)
            path = os.path.join(PRINT_DIR, 'case_middle.stl')
            em = design.exportManager
            opt = em.createSTLExportOptions(ring, path)
            opt.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
            opt.isBinaryFormat = True
            em.execute(opt)
            ui.messageBox('Exported for printing:\n' + path +
                          '\n\nIn the slicer: print with the nut-pocket face on the bed (lips up), no supports.')

    except:
        if ui:
            ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))
