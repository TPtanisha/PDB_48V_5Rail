"""Build the PCB with KiCad's pcbnew API (run inside the kicad/kicad:9.0 container).

phase A: place footprints, assign nets, hand-route the power stage, bottom GND plane, export DSN
phase B: import Freerouting SES, add copper pours, fill, save
"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbnew import VECTOR2I, FromMM as M, ToMM
import design as D

PRJ = "/w/PDB_48V_5Rail"
BRD = f"{PRJ}/PDB_48V_5Rail.kicad_pcb"
FPROOT = "/usr/share/kicad/footprints"
BW, BH = 91.0, 148.0
BX = 27.0
BY = [18.0 + 27.0 * i for i in range(5)]
SPINE_X = 23.0

def V(x, y): return VECTOR2I(M(x), M(y))

def netname(rail_n, net):
    if net in ("GND", "+48V") or rail_n == 0:
        return net
    return f"/{net}"

def phaseA():
    uu = json.load(open("/w/gen/sheet_uuids.json"))
    board = pcbnew.NewBoard(BRD)
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    nets = {}
    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]
    sheet_of = {r["sheet"]: r for r in D.RAILS}
    # ---------------- outline
    pts = [(0, 0), (BW, 0), (BW, BH), (0, BH)]
    for i in range(4):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*pts[i])); s.SetEnd(V(*pts[(i + 1) % 4])); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(M(0.1))
        board.Add(s)
    # ---------------- footprints
    fps = {}
    root_pos = {"J1": ((6.5, 67.0), 270), "C1": ((13.0, 50.0), 90), "C2": ((13.0, 84.0), 270), "C3": ((17.0, 68.84), 270),
                "H1": ((3.5, 3.5), 0), "H2": ((BW - 3.5, 3.5), 0), "H3": ((3.5, BH - 3.5), 0), "H4": ((BW - 3.5, BH - 3.5), 0)}
    for p in D.parts:
        lib, name = p["fp"].split(":")
        fp = pcbnew.FootprintLoad(f"{FPROOT}/{lib}.pretty", name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(p["ref"]); fp.SetValue(p["value"])
        if p["sheet"] == "root":
            (x, y), rot = root_pos[p["ref"]]
        else:
            i = p["block"] - 1
            x, y = BX + p["ppos"][0], BY[i] + p["ppos"][1]
            rot = p["prot"]
        fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(rot)
        # link to schematic symbol
        symu = uu["refs"][p["ref"]]
        if True:   # flat schematic: every symbol lives on the root sheet
            fp.SetPath(pcbnew.KIID_PATH(f"/{symu}"))
            fp.SetSheetname(""); fp.SetSheetfile("PDB_48V_5Rail.kicad_sch")
        else:
            r = sheet_of[p["sheet"]]
            fp.SetPath(pcbnew.KIID_PATH(f"/{uu['sheets'][p['sheet']]}/{symu}"))
            fp.SetSheetname(r["sname"]); fp.SetSheetfile(p["sheet"] + ".kicad_sch")
        if name in ("Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias", "TI_SO-PowerPAD-8_ThermalVias"):
            for m in fp.Models():   # library points at a model file that does not exist; use the matching HTSOP-8 body
                m.m_Filename = "${KICAD9_3DMODEL_DIR}/Package_SO.3dshapes/HTSOP-8-1EP_3.9x4.9mm_P1.27mm.step"
        small = any(k in name for k in ("0603", "1210"))
        if small:
            fp.Reference().SetVisible(False)
        else:
            fp.Reference().SetTextSize(V(1.0, 1.0)); fp.Reference().SetTextThickness(M(0.15))
        board.Add(fp)
        if p["ref"] in ("U1", "U2", "U4", "U5"):
            fp.Reference().SetPosition(V(x, y + 3.6)); fp.Reference().SetTextAngleDegrees(0)
        if p["ref"].startswith("J") and p["ref"] != "J1":
            fp.Reference().SetPosition(V(x + 3.0, y + 4.6)); fp.Reference().SetTextAngleDegrees(0)
        rn = p["block"] or 0
        for pad in fp.Pads():
            n = p["nets"].get(pad.GetNumber())
            if n:
                pad.SetNet(net(netname(rn, n)))
        fps[p["ref"]] = fp
    # unconnected LM5164 PGOOD: give it the netlist's name so parity is clean
    for pad in fps["U3"].Pads():
        if pad.GetNumber() == "6":
            pad.SetNet(net("unconnected-(U3-PGOOD-Pad6)"))

    def P(ref, num):
        for pad in fps[ref].Pads():
            if pad.GetNumber() == num:
                q = pad.GetPosition(); return (ToMM(q.x), ToMM(q.y))
        raise KeyError(ref + num)

    def track(pts, w, netn, layer=pcbnew.F_Cu):
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(M(w)); t.SetLayer(layer)
            t.SetNet(net(netn)); t.SetLocked(True)
            board.Add(t)

    # ---------------- input section
    track([P("J1", "1"), (SPINE_X, P("J1", "1")[1])], 4.0, "+48V")
    track([P("C1", "1"), (13.0, P("J1", "1")[1])], 2.5, "+48V")
    track([P("C2", "1"), (13.0, P("J1", "1")[1])], 2.5, "+48V")
    track([(SPINE_X, BY[0] - 0.635), (SPINE_X, BY[4] - 0.635)], 4.0, "+48V")

    # ---------------- per-rail power stage
    for r in D.RAILS:
        n = r["n"]; ox, oy = BX, BY[n - 1]
        L = lambda x, y: (ox + x, oy + y)
        sw = netname(n, f"SW{n}"); vo = netname(n, r["vnet"])
        U = f"U{n}"
        if n != 3:
            track([L(-4, -0.635), L(9.1, -0.635)], 2.5, "+48V")
            track([L(9.1, -0.635), P(U, "2")], 1.0, "+48V")
            track([P(U, "7"), L(14.0, -0.635)], 0.6, "GND")                       # GND pin -> exposed pad
            b1 = P(U, "1"); cb = P(f"C{n}03", "1")
            track([b1, (b1[0], cb[1]), cb], 0.5, netname(n, f"BOOT{n}"))          # BOOT pin -> Cboot
            track([P(f"C{n}03", "2"), L(18.9, -4.2)], 0.5, sw)                    # Cboot -> SW
            s8 = P(U, "8")
            track([s8, L(18.2, s8[1] - oy), L(19.6, -3.4)], 1.2, sw)             # SW pin -> diode cathode
            k = P(f"D{n}", "1"); l1 = P(f"L{n}", "1")
            track([k, (l1[0], k[1])], 3.0, sw)                                     # cathode -> inductor
            l2 = P(f"L{n}", "2"); j = P(f"J{n+1}", "2")
            track([l2, (l2[0], j[1]), j], 3.0, vo)                                 # inductor -> Cout -> terminal
        else:
            track([L(-4, -0.635), L(6.9, -0.635)], 2.5, "+48V")
            track([L(6.9, -0.635), P(U, "2")], 1.0, "+48V")
            track([P(U, "1"), L(12.0, -1.905), L(12.0, -0.8)], 0.6, "GND")
            track([P(U, "7"), P("C303", "1")], 0.4, netname(3, "BST3"))
            s8 = P(U, "8"); c2 = P("C303", "2"); l1 = P("L3", "1")
            track([s8, c2], 0.8, sw)
            track([c2, (l1[0], -3.0 + oy)], 1.5, sw)
            l2 = P("L3", "2"); j = P("J4", "2")
            track([l2, (l2[0], j[1]), j], 2.0, vo)

    # ---------------- bottom GND plane (exported to Freerouting as a plane)
    z = pcbnew.ZONE(board); z.SetLayer(pcbnew.B_Cu); z.SetNet(net("GND"))
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in [(0.3, 0.3), (BW - 0.3, 0.3), (BW - 0.3, BH - 0.3), (0.3, BH - 0.3)]:
        ol.Append(M(x), M(y))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetMinThickness(M(0.25)); z.SetLocalClearance(M(0.3)); z.SetAssignedPriority(0)
    z.SetZoneName("GND_BOTTOM")
    board.Add(z)

    # ---------------- silkscreen
    def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS, bold=False, just=None, angle=0):
        t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer)
        t.SetTextAngleDegrees(angle)
        t.SetTextSize(V(size, size)); t.SetTextThickness(M(size * 0.15 if not bold else size * 0.2))
        if just == "left": t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        board.Add(t)
    text("48V 5-RAIL", 10.5, 28.0, 1.5, bold=True)
    text("BUCK PDB", 10.5, 30.6, 1.5, bold=True)
    text("rev 1.0", 10.5, 33.0, 1.0)
    text("48V IN", 3.5, 86.0, 1.2, bold=True, angle=90)
    text("+", 3.0, 62.0, 1.5); text("-", 3.0, 77.0, 1.5)
    labels = {1: "RAIL1 28V 5A", 2: "RAIL2 12V 4A", 3: "RAIL3 24V 0.82A", 4: "RAIL4 5V 1A", 5: "RAIL5 5V 2.5A"}
    for r in D.RAILS:
        n = r["n"]; oy = BY[n - 1]
        text(labels[n], BX + 44.5, oy + 9.3, 1.0, bold=True)
        jx, jy = P(f"J{n+1}", "2"); text("+", jx + 3.5, jy - 3.4, 1.2)
        jx, jy = P(f"J{n+1}", "1"); text("-", jx + 3.5, jy + 3.4, 1.2)

    pcbnew.SaveBoard(BRD, board)
    pcbnew.ExportSpecctraDSN(board, "/w/route/pdb.dsn")
    print("phase A ok", len(fps), "footprints", len(nets), "nets")

def phaseC():
    board = pcbnew.LoadBoard(BRD)
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    tracks = list(board.GetTracks())
    dang = [t for t in tracks if t.GetClass() == "PCB_TRACK" and not t.IsLocked() and conn.TestTrackEndpointDangling(t, False)]
    for t in dang:
        board.Remove(t)
    if dang:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(BRD, board)
    print("dangling removed", len(dang))

def phaseB():
    board = pcbnew.LoadBoard(BRD)
    ok = pcbnew.ImportSpecctraSES(board, "/w/route/pdb.ses")
    print("SES import", ok)

    gnd = board.FindNet("GND")
    def zone(layer, netinfo, pts, prio, name, clearance=0.3):
        z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(netinfo)
        ol = z.Outline(); ol.NewOutline()
        for (x, y) in pts: ol.Append(M(x), M(y))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetMinThickness(M(0.25)); z.SetLocalClearance(M(clearance)); z.SetAssignedPriority(prio)
        z.SetZoneName(name)
        board.Add(z)
    rect = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    zone(pcbnew.F_Cu, gnd, rect(0.3, 0.3, BW - 0.3, BH - 0.3), 0, "GND_TOP")
    for r in D.RAILS:
        n = r["n"]; ox, oy = BX, BY[n - 1]
        sw = board.FindNet(netname(n, f"SW{n}")); vo = board.FindNet(netname(n, r["vnet"]))
        fp = {f.GetReference(): f for f in board.GetFootprints()}
        def P(ref, num):
            for pad in fp[ref].Pads():
                if pad.GetNumber() == num:
                    q = pad.GetPosition(); return (ToMM(q.x), ToMM(q.y))
        l1 = P(f"L{n}", "1"); l2 = P(f"L{n}", "2")
        if n != 3:
            zone(pcbnew.F_Cu, sw, rect(ox + 17.9, oy - 8.6, l1[0] + 1.0, oy - 3.2), 2, f"SW{n}")
            zone(pcbnew.F_Cu, vo, rect(l2[0] - 1.0, oy - 8.0, ox + 60.0, oy - 3.7), 2, f"VOUT{n}")
        else:
            zone(pcbnew.F_Cu, vo, rect(l2[0] - 1.0, oy - 7.5, ox + 60.0, oy - 3.7), 2, f"VOUT{n}")
    tiny = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetLength() < M(0.01)]
    for t in tiny:
        board.Remove(t)
    print("removed tiny tracks", len(tiny))

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    pcbnew.SaveBoard(BRD, board)
    print("phase B ok")

if __name__ == "__main__":
    {"A": phaseA, "B": phaseB, "C": phaseC}[sys.argv[1]]()
