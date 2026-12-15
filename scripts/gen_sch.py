"""Generate the hierarchical KiCad 9 schematic from design.py."""
import uuid, re, os, sys, math
sys.path.insert(0, os.path.dirname(__file__))
import design as D

OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/user/pdb/PDB_48V_5Rail"
PROJ = "PDB_48V_5Rail"
LIB = "/home/user/pdb/kilib"
U = lambda: str(uuid.uuid4())
REFUUID = {}

# ---------------- minimal s-expression parsing for lib symbols -----------------------
def tokenize(s):
    return re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', s)

def parse(tokens, i=0):
    out = []
    while i < len(tokens):
        t = tokens[i]
        if t == '(':
            sub, i = parse(tokens, i + 1)
            out.append(sub)
        elif t == ')':
            return out, i + 1
        else:
            out.append(t)
            i += 1
    return out, i

_libcache = {}
def lib_symbol_text(libid):
    lib, name = libid.split(":")
    if lib not in _libcache:
        _libcache[lib] = open(f"{LIB}/{lib}.kicad_sym").read()
    txt = _libcache[lib]
    i = txt.find(f'\n\t(symbol "{name}"')
    assert i >= 0, libid
    # find matching paren
    j = txt.index("(", i); depth = 0; k = j
    while True:
        c = txt[k]
        if c == '"':
            k += 1
            while txt[k] != '"':
                if txt[k] == '\\': k += 1
                k += 1
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0: break
        k += 1
    block = txt[j:k + 1]
    block = block.replace(f'(symbol "{name}"', f'(symbol "{libid}"', 1)
    return block

def pins_of(libid):
    blk = lib_symbol_text(libid)
    tree, _ = parse(tokenize(blk))
    pins = {}
    def walk(node):
        if isinstance(node, list) and node:
            if node[0] == 'pin':
                at = [x for x in node if isinstance(x, list) and x and x[0] == 'at'][0]
                num = [x for x in node if isinstance(x, list) and x and x[0] == 'number'][0][1].strip('"')
                name = [x for x in node if isinstance(x, list) and x and x[0] == 'name'][0][1].strip('"')
                pins[num] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0, name, node[1])
            for c in node: walk(c)
    walk(tree)
    return pins

def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'

# ---------------- schematic writer -----------------------------------------------------
class Sheet:
    def __init__(self, name, title, page, paper="A4"):
        self.name, self.title, self.page, self.paper = name, title, page, paper
        self.uuid = U()
        self.items = []
        self.libs = set()
        self.pwr_count = 0

    def symbol(self, libid, ref, value, fp, pos, path, props=None, rot=0, hide_ref=False, in_bom=True, on_board=True, ds="", desc="", mirror=None):
        self.libs.add(libid)
        x, y = pos
        su = U(); REFUUID[ref] = su
        pins = pins_of(libid)
        s = f'\t(symbol\n\t\t(lib_id {q(libid)})\n\t\t(at {x} {y} {rot})\n{(chr(9)*2+'(mirror '+mirror+')'+chr(10)) if mirror else ''}\t\t(unit 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom {"yes" if in_bom else "no"})\n\t\t(on_board {"yes" if on_board else "no"})\n\t\t(dnp no)\n\t\t(uuid {q(su)})\n'
        is_pwr = ref.startswith("#")
        rx, ry = (x + 2.54, y - 1.27) if not is_pwr else (x, y + 5.08)
        big = libid.startswith("Regulator_Switching")
        horiz = libid in ("Device:D_Schottky", "Device:LED")
        if big: rx, ry = x - 10.16, y - 10.16
        if horiz: rx, ry = x - 2.54, y - 3.81
        s += f'\t\t(property "Reference" {q(ref)}\n\t\t\t(at {rx} {ry} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (justify left){" (hide yes)" if hide_ref else ""})\n\t\t)\n'
        vy = y + 1.27 if not is_pwr else (y - 3.81 if libid != "power:GND" else y + 3.81)
        vx = x + 2.54 if not is_pwr else x
        if big: vx, vy = x + 2.54, y + 13.97
        if horiz: vx, vy = x - 2.54, y + 5.08
        just = "(justify left)" if not is_pwr else ""
        s += f'\t\t(property "Value" {q(value)}\n\t\t\t(at {vx} {vy} 0)\n\t\t\t(effects (font (size 1.27 1.27)) {just})\n\t\t)\n'
        s += f'\t\t(property "Footprint" {q(fp)}\n\t\t\t(at {x} {y} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (hide yes))\n\t\t)\n'
        s += f'\t\t(property "Datasheet" {q(ds)}\n\t\t\t(at {x} {y} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (hide yes))\n\t\t)\n'
        s += f'\t\t(property "Description" {q(desc)}\n\t\t\t(at {x} {y} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (hide yes))\n\t\t)\n'
        for k, v in (props or {}).items():
            s += f'\t\t(property {q(k)} {q(v)}\n\t\t\t(at {x} {y} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (hide yes))\n\t\t)\n'
        for num in pins:
            s += f'\t\t(pin {q(num)}\n\t\t\t(uuid {q(U())})\n\t\t)\n'
        s += f'\t\t(instances\n\t\t\t(project {q(PROJ)}\n\t\t\t\t(path {q(path)}\n\t\t\t\t\t(reference {q(ref)})\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n'
        self.items.append(s)
        return pins

    def wire(self, a, b):
        self.items.append(f'\t(wire\n\t\t(pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f}))\n\t\t(stroke (width 0) (type default))\n\t\t(uuid {q(U())})\n\t)\n')

    def label(self, name, p, ang):
        just = {0: "left bottom", 90: "left bottom", 180: "right bottom", 270: "right bottom"}[ang]
        self.items.append(f'\t(label {q(name)}\n\t\t(at {p[0]:.2f} {p[1]:.2f} {ang})\n\t\t(effects (font (size 1.27 1.27)) (justify {just}))\n\t\t(uuid {q(U())})\n\t)\n')

    def noconn(self, p):
        self.items.append(f'\t(no_connect\n\t\t(at {p[0]:.2f} {p[1]:.2f})\n\t\t(uuid {q(U())})\n\t)\n')

    def text(self, t, p, size=1.27, bold=False):
        b = " (bold yes)" if bold else ""
        self.items.append(f'\t(text {q(t)}\n\t\t(exclude_from_sim no)\n\t\t(at {p[0]} {p[1]} 0)\n\t\t(effects (font (size {size} {size}){b}) (justify left top))\n\t\t(uuid {q(U())})\n\t)\n')

    def rect(self, a, b):
        self.items.append(f'\t(rectangle\n\t\t(start {a[0]} {a[1]})\n\t\t(end {b[0]} {b[1]})\n\t\t(stroke (width 0.254) (type dash))\n\t\t(fill (type none))\n\t\t(uuid {q(U())})\n\t)\n')

    def power(self, net, p, outward, path):
        """place a power symbol whose pin sits at p, graphic pointing in 'outward' dir."""
        self.pwr_count += 1
        if net == "GND":
            rot = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[outward]
            libid = "power:GND"
        elif net == "+48V":
            rot = {(0, -1): 0, (0, 1): 180, (1, 0): 270, (-1, 0): 90}[outward]
            libid = "power:+48V"
        else:
            raise ValueError(net)
        ref = f"#PWR{self.pwr_count:03d}"
        self.symbol(libid, ref, net, "", p, path, rot=rot, hide_ref=True, in_bom=False, on_board=False)

    def write(self, fn, extra=""):
        libs = "".join("\t\t" + lib_symbol_text(l).replace("\n", "\n\t") + "\n" for l in sorted(self.libs))
        s = f'(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "9.0")\n\t(uuid {q(self.uuid)})\n\t(paper {('"User" ' + self.paper[5:]) if self.paper.startswith('User') else q(self.paper)})\n'
        s += f'\t(title_block\n\t\t(title {q(self.title)})\n\t\t(date "2026-12-14")\n\t\t(rev "1.0")\n\t\t(company "48V 5-Rail Buck PDB")\n\t)\n'
        s += f'\t(lib_symbols\n{libs}\t)\n'
        s += "".join(self.items) + extra
        s += '\t(embedded_fonts no)\n)\n'
        open(fn, "w").write(s)

def place_part(sh, p, path):
    pins = pins_of(p["lib"])
    x, y = p["spos"]
    props = {}
    if p.get("mpn"): props["MPN"] = p["mpn"]
    mir = p.get("mirror")
    sh.symbol(p["lib"], p["ref"], p["value"], p["fp"], (x, y), path, props=props, desc=p.get("desc", ""), mirror=mir,
              in_bom=not p["ref"].startswith("H"),
              ds={"Regulator_Switching:TPS54560BDDA": "https://www.ti.com/lit/ds/symlink/tps54560b.pdf",
                  "Regulator_Switching:TPS54360DDA": "https://www.ti.com/lit/ds/symlink/tps54360.pdf",
                  "Regulator_Switching:LM5164DDA": "https://www.ti.com/lit/ds/symlink/lm5164.pdf"}.get(p["lib"], "~"))
    for num, (px, py, ang, name, etype) in pins.items():
        if mir == "x":
            py = -py; ang = {90: 270, 270: 90}.get(int(ang), ang)
        ex, ey = round(x + px, 2), round(y - py, 2)   # lib y-up -> sch y-down
        out = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[int(ang)]
        net = p["nets"].get(num, "__NC__")
        if net is None or net == "__NC__":
            if p["nets"]:
                sh.noconn((ex, ey))
            continue
        sx, sy = round(ex + out[0] * 2.54, 2), round(ey + out[1] * 2.54, 2)
        sh.wire((ex, ey), (sx, sy))
        if net in ("GND", "+48V"):
            if out[1] == 0:   # horizontal pin: jog vertically so the symbol stands upright
                dy = 2.54 if net == "GND" else -2.54
                sh.wire((sx, sy), (sx, round(sy + dy, 2)))
                sh.power(net, (sx, round(sy + dy, 2)), (0, 1 if net == "GND" else -1), path)
            else:
                sh.power(net, (sx, sy), out, path)
        else:
            ang_l = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[out]
            sh.label(net, (sx, sy), ang_l)

def eng(v, unit):
    for f, pfx in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if abs(v) >= f: return f"{v/f:.3g} {pfx}{unit}"
    return f"{v:.3g} {unit}"

def notes_tps(n, d):
    c = d
    return (f"Design notes ({c['ic']}, peak-current-mode, Vref = 0.8 V)\n"
            f"Vout = 0.8 V x (1 + R{n}05/R{n}06) = 0.8 x (1 + {eng(c['rhs'],'')}/{eng(c['rls'],'')}) = {c['vout']:.3f} V\n"
            f"fsw: R{n}03 = 101756 / fsw(kHz)^1.008 = {c['rt_ideal']/1e3:.1f}k -> {eng(c['rt'],'Ohm')} => fsw = {c['fsw']/1e3:.0f} kHz\n"
            f"L{n} = {eng(c['L'],'H')}: dIL = (Vin-Vout)Vout/(Vin L fsw) = {c['dil']:.2f} A p-p, Ipk = {c['ipk']:.2f} A\n"
            f"Cout = {c['cout_n']} x {c['cout_val']} (approx. {eng(c['cout_eff'],'F')} effective after DC bias), ripple approx. {c['ripple']*1e3:.1f} mV\n"
            f"Comp: fp = Iout/(2pi Vout Cout) = {c['fp']:.0f} Hz, fco = sqrt(fp fsw/2) = {c['fco']/1e3:.1f} kHz\n"
            f"Rc = 2pi fco Cout Vout/(gmps Vref gmea) = {eng(c['rc_ideal'],'Ohm')} -> {eng(c['rc'],'Ohm')},  Cc = 1/(2pi Rc fp) -> {eng(c['cc'],'F')},  Cp -> {eng(c['cp'],'F')}\n"
            f"UVLO: R{n}01 = {eng(c['ruv1'],'Ohm')}, R{n}02 = {eng(c['ruv2'],'Ohm')} -> start approx. {D.VIN_START:.0f} V, stop approx. {D.VIN_STOP:.0f} V")

def notes_lm(n, c):
    return (f"Design notes (LM5164, constant on-time, Vref = 1.2 V)\n"
            f"Vout = 1.2 V x (1 + RFB1/RFB2) = 1.2 x (1 + {eng(c['rfb1'],'')}/{eng(c['rfb2'],'')}) = {c['vout']:.2f} V\n"
            f"  (for 22.2 V instead: change R{n}06 to 27.4k -> 22.0 V)\n"
            f"fsw = Vout x 2500 / RON(k) -> RON = {eng(c['ron'],'Ohm')} => {c['fsw']/1e3:.0f} kHz, ton @48 V = {c['ton']*1e6:.2f} us\n"
            f"L{n} = 100 uH: dIL = {c['dil']:.2f} A p-p, Ipk = {c['ipk']:.2f} A (< 1.5 A peak limit)\n"
            f"Type-3 ripple injection: CA >= 10/(fsw RFB1||RFB2) = {eng(c['ca_min'],'F')} -> 3.3 nF,\n"
            f"  RA <= ton(Vin-Vout)/(20 mV CA) = {eng(c['ra_max'],'Ohm')} -> 499k (approx. {c['vripple_fb']*1e3:.0f} mV at FB),  CB = 75us/(3 RFB1) -> {eng(c['cb'],'F')}\n"
            f"UVLO: 1M / {eng(c['ruv2'],'Ohm')} -> start {c['vstart']:.1f} V, stop {c['vstop']:.1f} V;  PGOOD unused")

class Shift:
    """Proxy that draws onto a sheet with every coordinate shifted by (dx, dy)."""
    def __init__(self, sh, dx, dy): self.sh, self.dx, self.dy = sh, dx, dy
    def _p(self, p): return (round(p[0] + self.dx, 2), round(p[1] + self.dy, 2))
    def symbol(self, libid, ref, value, fp, pos, path, **kw): return self.sh.symbol(libid, ref, value, fp, self._p(pos), path, **kw)
    def wire(self, a, b): self.sh.wire(self._p(a), self._p(b))
    def label(self, name, p, ang): self.sh.label(name, self._p(p), ang)
    def noconn(self, p): self.sh.noconn(self._p(p))
    def text(self, t, p, size=1.27, bold=False): self.sh.text(t, self._p(p), size, bold)
    def rect(self, a, b): self.sh.rect(self._p(a), self._p(b))
    def power(self, net, p, outward, path): self.sh.power(net, self._p(p), outward, path)

def main_flat():
    """Single flat A1 sheet: input section + all five rails in a 2 x 3 grid."""
    os.makedirs(OUT, exist_ok=True)
    sh = Sheet("root", "48 V -> 5-rail Buck PDB (all rails, single sheet)", 1, paper="User 850 370")
    path = "/" + sh.uuid
    CW, CH = 108 * 2.54, 62 * 2.54          # cell size (mm)
    X0, Y0 = 10.16, 10.16
    cells = {0: (0, 0), 1: (1, 0), 2: (2, 0), 3: (0, 1), 4: (1, 1), 5: (2, 1)}
    def cell(k):
        c, r = cells[k]
        return Shift(sh, X0 + c * CW - 6 * 2.54, Y0 + r * CH - 6 * 2.54)
    for k in range(6):
        c, r = cells[k]
        sh.rect((X0 + c * CW, Y0 + r * CH), (round(X0 + (c + 1) * CW - 2.54, 2), round(Y0 + (r + 1) * CH - 2.54, 2)))
    # input section
    v = cell(0)
    for p in D.parts:
        if p["sheet"] == "root":
            place_part(v, p, path)
    v.symbol("power:PWR_FLAG", "#FLG01", "PWR_FLAG", "", D.S(24, 22), path, hide_ref=True, in_bom=False, on_board=False)
    v.wire(D.S(24, 22), D.S(24, 25)); v.power("+48V", D.S(24, 25), (0, 1), path)
    v.symbol("power:PWR_FLAG", "#FLG02", "PWR_FLAG", "", D.S(24, 40), path, rot=180, hide_ref=True, in_bom=False, on_board=False)
    v.wire(D.S(24, 40), D.S(24, 37)); v.power("GND", D.S(24, 37), (0, -1), path)
    v.text("INPUT: 48 V nominal (36-60 V), up to approx. 5.5 A at full load", D.S(8, 10), 2.5, True)
    v.text("Mounting holes", D.S(12, 48), 1.5, True)
    tot = sum(c['vout'] * c['iout'] for c in D.calc.values())
    v.text(f"Total output power approx. {tot:.0f} W. Every rail is an independent regulator fed from the shared\n"
           f"+48V bus. Rail 5 has its own regulator, output terminal and indicator; it shares nothing with Rail 4.\n\n"
           + "\n".join(r["title"] for r in D.RAILS), D.S(8, 56), 1.5)
    for k, r in enumerate(D.RAILS, start=1):
        v = cell(k)
        for p in D.parts:
            if p["sheet"] == r["sheet"]:
                place_part(v, p, path)
        v.text(r["title"], D.S(8, 10), 2.5, True)
        c = D.calc[f"R{r['n']}"]
        v.text(notes_lm(r['n'], c) if r['n'] == 3 else notes_tps(r['n'], c), D.S(8, 56), 1.5)
        v.text("Input / UVLO / timing", D.S(14, 22), 1.27, True)
        v.text("Compensation / feedback ->", D.S(26, 40), 1.27, True)
        v.text("Output filter & connector", D.S(86, 22), 1.27, True)
    sh.write(f"{OUT}/{PROJ}.kicad_sch", '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n')
    import json
    json.dump(dict(root=sh.uuid, refs=REFUUID, sheets={}), open(f"{OUT}/../gen/sheet_uuids.json", "w"))

def main():
    os.makedirs(OUT, exist_ok=True)
    root = Sheet("root", "48 V -> 5-rail Buck Power Distribution Board", 1)
    rootpath = "/" + root.uuid
    # child sheets
    sheets = []
    for i, r in enumerate(D.RAILS):
        sh = Sheet(r["sheet"], r["title"], i + 2)
        sh.sym_uuid = U()
        sheets.append((r, sh))
    # root content
    for p in D.parts:
        if p["sheet"] == "root":
            place_part(root, p, rootpath)
    # PWR flags on root
    root.symbol("power:PWR_FLAG", "#FLG01", "PWR_FLAG", "", (D.S(24, 22)), rootpath, hide_ref=True, in_bom=False, on_board=False)
    root.wire(D.S(24, 22), D.S(24, 25)); root.power("+48V", D.S(24, 25), (0, 1), rootpath)
    root.symbol("power:PWR_FLAG", "#FLG02", "PWR_FLAG", "", (D.S(24, 40)), rootpath, rot=180, hide_ref=True, in_bom=False, on_board=False)
    root.wire(D.S(24, 40), D.S(24, 37)); root.power("GND", D.S(24, 37), (0, -1), rootpath)
    root.text("INPUT: 48 V nominal (36-60 V), up to approx. 5.5 A at full load", D.S(8, 14), 2.0, True)
    root.text("Mounting holes", D.S(12, 48), 1.5, True)
    tot = sum(c['vout'] * c['iout'] for c in D.calc.values())
    root.text(f"Total output power approx. {tot:.0f} W. Each rail is a fully independent regulator\n"
              f"fed from the shared +48V bus (see sub-sheets). Rail 5 has its own regulator,\n"
              f"output terminal and indicator - it does not share anything with Rail 4.",
              D.S(8, 60), 1.5)
    # sheet symbols on root
    sheet_items = ""
    for k, (r, sh) in enumerate(sheets):
        x, y = D.S(60, 10 + k * 10)
        w, h = 60.96, 15.24
        sheet_items += (f'\t(sheet\n\t\t(at {x} {y})\n\t\t(size {w} {h})\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n'
                        f'\t\t(fields_autoplaced yes)\n\t\t(stroke (width 0.1524) (type solid))\n\t\t(fill (color 0 0 0 0.0000))\n\t\t(uuid {q(sh.sym_uuid)})\n'
                        f'\t\t(property "Sheetname" {q(r["sname"])}\n\t\t\t(at {x} {round(y-0.71,2)} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (justify left bottom))\n\t\t)\n'
                        f'\t\t(property "Sheetfile" {q(r["sheet"] + ".kicad_sch")}\n\t\t\t(at {x} {round(y+h+0.59,2)} 0)\n\t\t\t(effects (font (size 1.27 1.27)) (justify left top))\n\t\t)\n'
                        f'\t\t(instances\n\t\t\t(project {q(PROJ)}\n\t\t\t\t(path {q(rootpath)}\n\t\t\t\t\t(page {q(str(sh.page))})\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n')
        root.text(r["title"], (x + 2.54, y + 7.62), 1.5)
    root.write(f"{OUT}/{PROJ}.kicad_sch", sheet_items + '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n')
    # child sheets
    for r, sh in sheets:
        path = rootpath + "/" + sh.sym_uuid
        for p in D.parts:
            if p["sheet"] == r["sheet"]:
                place_part(sh, p, path)
        sh.text(r["title"], D.S(8, 8), 2.5, True)
        c = D.calc[f"R{r['n']}"]
        sh.text(notes_lm(r['n'], c) if r['n'] == 3 else notes_tps(r['n'], c), D.S(8, 58), 1.5)
        sh.text("Input / UVLO / timing", D.S(14, 22), 1.27, True)
        sh.text("Compensation / feedback ->", D.S(26, 40), 1.27, True)
        sh.text("Output filter & connector", D.S(86, 22), 1.27, True)
        sh.write(f"{OUT}/{r['sheet']}.kicad_sch")
    # remember uuids for PCB path generation
    import json
    paths = {}
    for p in D.parts:
        if p["sheet"] == "root":
            paths[p["ref"]] = None
    json.dump(dict(root=root.uuid, refs=REFUUID, sheets={r["sheet"]: sh.sym_uuid for r, sh in sheets}), open(f"{OUT}/../gen/sheet_uuids.json", "w"))

if __name__ == "__main__":
    main_flat()
