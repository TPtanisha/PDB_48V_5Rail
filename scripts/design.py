"""Single source of truth for the 48 V five-rail buck PDB.

Computes component values from datasheet equations and describes every part:
schematic placement (per sheet), PCB placement (block-local), and pin->net map.
"""
import math, json

E96 = [1.00,1.02,1.05,1.07,1.10,1.13,1.15,1.18,1.21,1.24,1.27,1.30,1.33,1.37,1.40,1.43,1.47,1.50,1.54,1.58,1.62,1.65,1.69,1.74,1.78,1.82,1.87,1.91,1.96,2.00,2.05,2.10,2.15,2.21,2.26,2.32,2.37,2.43,2.49,2.55,2.61,2.67,2.74,2.80,2.87,2.94,3.01,3.09,3.16,3.24,3.32,3.40,3.48,3.57,3.65,3.74,3.83,3.92,4.02,4.12,4.22,4.32,4.42,4.53,4.64,4.75,4.87,4.99,5.11,5.23,5.36,5.49,5.62,5.76,5.90,6.04,6.19,6.34,6.49,6.65,6.81,6.98,7.15,7.32,7.50,7.68,7.87,8.06,8.26,8.45,8.66,8.87,9.09,9.31,9.53,9.76]
E12 = [1.0,1.2,1.5,1.8,2.2,2.7,3.3,3.9,4.7,5.6,6.8,8.2]

def nearest(v, series):
    best=None
    for dec in range(-13, 8):
        for m in series:
            c = m*10**dec
            if best is None or abs(math.log(c/v)) < abs(math.log(best/v)):
                best=c
    return best

def fmt_r(v):
    if v>=1e6: s=f"{v/1e6:.3g}M"
    elif v>=1e3: s=f"{v/1e3:.3g}k"
    else: s=f"{v:.3g}"
    return s
def fmt_c(v):
    if v>=1e-6: return f"{v*1e6:.3g}u"
    if v>=1e-9: return f"{v*1e9:.3g}n"
    return f"{v*1e12:.3g}p"

VIN_NOM=48.0; VIN_MAX=60.0; VIN_START=36.0; VIN_STOP=32.0
calc = {}

# ---------------- TPS54560B / TPS54360 (peak current mode, Vref 0.8 V) -------------
def tps_rail(name, ic, vout, iout, fsw, L, cout_n, cout_val, cout_eff, gmps, rls=10e3):
    vref=0.8; gmea=350e-6
    rhs_ideal = rls*(vout-vref)/vref
    rhs = nearest(rhs_ideal, E96)
    vout_act = vref*(1+rhs/rls)
    rt = nearest(101756/((fsw/1e3)**1.008), E96)*1e3/1e3  # kOhm -> handled below
    rt_k = 101756/((fsw/1e3)**1.008)
    rt = nearest(rt_k*1e3, E96)
    fsw_act = 92417*(rt/1e3)**-0.991*1e3
    dil = (VIN_NOM-vout)*vout/(VIN_NOM*L*fsw_act)
    ipk = iout+dil/2
    ton_min_vinmax = vout/(VIN_MAX*fsw_act)
    fp = iout/(2*math.pi*vout*cout_eff)
    fco = math.sqrt(fp*fsw_act/2)
    rc_i = 2*math.pi*fco*cout_eff*vout/(gmps*vref*gmea)
    rc = nearest(rc_i, E96)
    cc_i = 1/(2*math.pi*rc*fp)
    cc = nearest(cc_i, E12)
    cp_i = 1/(math.pi*rc*fsw_act)
    cp = nearest(cp_i, E12)
    ripple = dil/(8*fsw_act*cout_eff)
    # UVLO divider (datasheet eq. 4/5): Ihys 3.4 uA, I1 1.2 uA, Vena 1.2 V
    ruv1 = nearest((VIN_START-VIN_STOP)/3.4e-6, E96)
    ruv2 = nearest(1.2/((VIN_START-1.2)/ruv1+1.2e-6), E96)
    d = dict(ic=ic, vout_target=vout, iout=iout, rhs=rhs, rls=rls, rhs_ideal=rhs_ideal, vout=vout_act,
             rt=rt, rt_ideal=rt_k*1e3, fsw=fsw_act, L=L, dil=dil, ipk=ipk, ton_min=ton_min_vinmax,
             cout_n=cout_n, cout_val=cout_val, cout_eff=cout_eff, fp=fp, fco=fco, rc=rc, rc_ideal=rc_i,
             cc=cc, cc_ideal=cc_i, cp=cp, cp_ideal=cp_i, ripple=ripple, ruv1=ruv1, ruv2=ruv2, gmps=gmps)
    calc[name]=d
    return d

R1 = tps_rail("R1","TPS54560B",28.0,5.0,400e3,22e-6,4,"10u 50V X7R 1210",20e-6,17)
R2 = tps_rail("R2","TPS54560B",12.0,4.0,400e3,22e-6,3,"22u 25V X7R 1210",40e-6,17)
R4 = tps_rail("R4","TPS54360",5.0,1.0,400e3,33e-6,2,"47u 10V X7R 1210",50e-6,12,rls=10.2e3)
R5 = tps_rail("R5","TPS54360",5.0,2.5,400e3,15e-6,3,"47u 10V X7R 1210",75e-6,12,rls=10.2e3)

# ---------------- LM5164 (COT, Vref 1.2 V) ------------------------------------------
def lm_rail():
    vref=1.2; vout=24.0; iout=0.82; fsw=300e3
    rfb1=475e3
    rfb2 = nearest(vref*rfb1/(vout-vref), E96)
    vout_act = vref*(1+rfb1/rfb2)
    ron = nearest(vout_act*2500/(fsw/1e3)*1e3, E96)
    fsw_act = vout_act*2500/(ron/1e3)*1e3
    ton = (ron/1e3)/(VIN_NOM*2.5)*1e-6
    L=100e-6
    dil=(VIN_NOM-vout_act)*vout_act/(VIN_NOM*L*fsw_act)
    rpar = rfb1*rfb2/(rfb1+rfb2)
    ca_min = 10/(fsw_act*rpar)
    ca = 3.3e-9
    ra_max = ton*(VIN_NOM-vout_act)/20e-3/ca
    ra = 499e3
    vripple_fb = ton*(VIN_NOM-vout_act)/(ra*ca)
    cb_i = 75e-6/(3*rfb1)
    cb = nearest(cb_i, E12)
    ruv1 = 1e6
    ruv2 = nearest(ruv1*1.5/(VIN_START-1.5), E96)
    vstart = 1.5*(1+ruv1/ruv2); vstop = 1.4*(1+ruv1/ruv2)
    d=dict(ic="LM5164", vout_target=vout, iout=iout, rfb1=rfb1, rfb2=rfb2, vout=vout_act, ron=ron, fsw=fsw_act,
           ton=ton, L=L, dil=dil, ipk=iout+dil/2, ca=ca, ca_min=ca_min, ra=ra, ra_max=ra_max, vripple_fb=vripple_fb,
           cb=cb, cb_ideal=cb_i, ruv1=ruv1, ruv2=ruv2, vstart=vstart, vstop=vstop, cout_n=2, cout_val="10u 50V X7R 1210")
    calc["R3"]=d
    return d
R3 = lm_rail()

# LED current-limit resistors (~2 mA, red/green LED Vf ~2 V)
def led_r(v): return nearest((v-2.0)/2e-3, E96)

# --------------------------------------------------------------------------------------
# Footprints
FP = dict(
    R="Resistor_SMD:R_0603_1608Metric", C="Capacitor_SMD:C_0603_1608Metric",
    C1210="Capacitor_SMD:C_1210_3225Metric", LED="LED_SMD:LED_0603_1608Metric",
    D="Diode_SMD:D_SMC", CP="Capacitor_SMD:CP_Elec_10x10.5",
    TPS54560B="Package_SO:Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias",
    TPS54360="Package_SO:TI_SO-PowerPAD-8_ThermalVias",
    LM5164="Package_SO:HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm_ThermalVias",
    XAL1510="Inductor_SMD:L_Coilcraft_XAL1510-223", XAL7070="Inductor_SMD:L_Coilcraft_XAL7070-XXX",
    MSS1246="Inductor_SMD:L_Coilcraft_MSS1246T-XXX",
    JIN="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal",
    JOUT="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
    MH="MountingHole:MountingHole_3.2mm_M3",
)
SYM_IC = dict(TPS54560B="Regulator_Switching:TPS54560BDDA", TPS54360="Regulator_Switching:TPS54360DDA",
              LM5164="Regulator_Switching:LM5164DDA")

parts=[]   # dicts
def part(ref, lib, value, fp, sheet, spos, nets, ppos=None, prot=0, block=None, mpn="", desc=""):
    parts.append(dict(ref=ref, lib=lib, value=value, fp=fp, sheet=sheet, spos=spos, nets=nets,
                      ppos=ppos, prot=prot, block=block, mpn=mpn, desc=desc,
                      mirror=("x" if ref.startswith("J") and ref!="J1" else None)))

G=2.54
def S(x,y): return (round(x*G,2), round(y*G,2))   # schematic grid helper (units of 100 mil)

# ---------------- TPS block -----------------------------------------------------------
def tps_block(n, d, vname, Lfp, Lmpn, Lval, Lx, sheet):
    ic=d["ic"]; sw=f"SW{n}"; vo=vname; fb=f"FB{n}"
    U=f"U{n}"
    # PCB local coordinates (block frame: VIN enters from left, power axis y~0)
    part(U, SYM_IC[ic], ic+("DDAR" if ic=="TPS54560B" else "DDAR"), FP[ic], sheet, S(50,32),
         {"1":f"BOOT{n}","2":"+48V","3":f"EN{n}","4":f"RT{n}","5":fb,"6":f"COMP{n}","7":"GND","8":sw,"9":"GND"},
         (14,0),0,n, mpn=ic+"DDAR", desc=f"{'5' if ic=='TPS54560B' else '3.5'} A 60 V buck regulator")
    part(f"C{n}01","Device:C","2.2u 100V",FP["C1210"],sheet,S(12,30),{"1":"+48V","2":"GND"},(5,0.84),270,n,mpn="GRM32ER72A225KA35L",desc="Input cap X7R 1210")
    part(f"C{n}02","Device:C","2.2u 100V",FP["C1210"],sheet,S(18,30),{"1":"+48V","2":"GND"},(8.5,0.84),270,n,mpn="GRM32ER72A225KA35L",desc="Input cap X7R 1210")
    part(f"R{n}01","Device:R",fmt_r(d["ruv1"]),FP["R"],sheet,S(24,30),{"1":"+48V","2":f"EN{n}"},(2.0,6.5),90,n,desc="UVLO top")
    part(f"R{n}02","Device:R",fmt_r(d["ruv2"]),FP["R"],sheet,S(29,30),{"1":f"EN{n}","2":"GND"},(4.4,6.5),90,n,desc="UVLO bottom")
    part(f"R{n}03","Device:R",fmt_r(d["rt"]),FP["R"],sheet,S(34,30),{"1":f"RT{n}","2":"GND"},(8.2,6.5),90,n,desc="RT: fsw set")
    part(f"C{n}03","Device:C","100n 25V",FP["C"],sheet,S(64,21),{"1":f"BOOT{n}","2":sw},(14,-4.2),0,n,desc="Bootstrap cap")
    part(f"D{n}","Device:D_Schottky","SS510",FP["D"],sheet,S(68,34),{"1":sw,"2":"GND"},(19.6,-8.0),90,n,mpn="SS510 (DO-214AB/SMC)",desc="100 V 5 A Schottky catch diode, SMC")
    part(f"L{n}","Device:L",Lval,Lfp,sheet,S(76,30),{"1":sw,"2":vo},(Lx,-4.0),0,n,mpn=Lmpn,desc="Power inductor")
    # compensation & feedback (below the IC)
    part(f"C{n}04","Device:C",fmt_c(d["cp"]),FP["C"],sheet,S(44,46),{"1":f"COMP{n}","2":"GND"},(15.0,6.5),90,n,desc="Comp pole (Cp)")
    part(f"R{n}04","Device:R",fmt_r(d["rc"]),FP["R"],sheet,S(49,46),{"1":f"COMP{n}","2":f"CZ{n}"},(17.2,6.5),90,n,desc="Comp R (Rc)")
    part(f"C{n}05","Device:C",fmt_c(d["cc"]),FP["C"],sheet,S(54,46),{"1":f"CZ{n}","2":"GND"},(17.2,10.0),90,n,desc="Comp zero (Cc)")
    part(f"R{n}05","Device:R",fmt_r(d["rhs"]),FP["R"],sheet,S(60,46),{"1":vo,"2":fb},(21.8,6.5),90,n,desc="FB top (Rhs)")
    part(f"R{n}06","Device:R",fmt_r(d["rls"]),FP["R"],sheet,S(65,46),{"1":fb,"2":"GND"},(19.5,6.5),90,n,desc="FB bottom (Rls)")
    # output caps
    cx0 = Lx+9.7
    for k in range(d["cout_n"]):
        part(f"C{n}{10+k}","Device:C",d["cout_val"].split(" ")[0]+" "+d["cout_val"].split(" ")[1],FP["C1210"],sheet,S(84+6*k,30),
             {"1":vo,"2":"GND"},(cx0+3.3*k,-3.0),270,n,desc="Output cap "+d["cout_val"])
    part(f"R{n}07","Device:R",fmt_r(led_r(d["vout"])),FP["R"],sheet,S(84,46),{"1":vo,"2":f"LED{n}"},(48.5,5.5),0,n,desc="LED resistor")
    part(f"D{n}01","Device:LED","GRN",FP["LED"],sheet,S(92,46),{"1":"GND","2":f"LED{n}"},(52.5,5.5),180,n,desc="Rail-OK LED")
    part(f"J{n+1}","Connector:Screw_Terminal_01x02",vname.replace("VOUT_","")+" OUT",FP["JOUT"],sheet,S(104,46),{"1":"GND","2":vo},(58.5,0.0),90,n,mpn="1729128",desc="Output terminal (pin 1 = GND, pin 2 = +)")

def lm_block(n, d, vname, sheet):
    sw=f"SW{n}"; vo=vname; fb=f"FB{n}"
    part(f"U{n}",SYM_IC["LM5164"],"LM5164DDAR",FP["LM5164"],sheet,S(50,32),
         {"1":"GND","2":"+48V","3":f"EN{n}","4":f"RON{n}","5":fb,"6":None,"7":f"BST{n}","8":sw,"9":"GND"},
         (12,0),0,n,mpn="LM5164DDAR",desc="100 V 1 A synchronous COT buck")
    part(f"C{n}01","Device:C","2.2u 100V",FP["C1210"],sheet,S(12,30),{"1":"+48V","2":"GND"},(3.2,0.84),270,n,mpn="GRM32ER72A225KA35L",desc="Input cap")
    part(f"C{n}02","Device:C","2.2u 100V",FP["C1210"],sheet,S(18,30),{"1":"+48V","2":"GND"},(6.5,0.84),270,n,mpn="GRM32ER72A225KA35L",desc="Input cap")
    part(f"R{n}01","Device:R",fmt_r(d["ruv1"]),FP["R"],sheet,S(24,30),{"1":"+48V","2":f"EN{n}"},(2.0,6.5),90,n,desc="UVLO top")
    part(f"R{n}02","Device:R",fmt_r(d["ruv2"]),FP["R"],sheet,S(29,30),{"1":f"EN{n}","2":"GND"},(4.4,6.5),90,n,desc="UVLO bottom")
    part(f"R{n}03","Device:R",fmt_r(d["ron"]),FP["R"],sheet,S(34,30),{"1":f"RON{n}","2":"GND"},(8.2,6.5),90,n,desc="RON: on-time/fsw")
    part(f"C{n}03","Device:C","2.2n 50V",FP["C"],sheet,S(64,21),{"1":f"BST{n}","2":sw},(17.3,-1.27),90,n,desc="Bootstrap cap (2.2 nF required)")
    part(f"L{n}","Device:L","100u",FP["MSS1246"],sheet,S(76,30),{"1":sw,"2":vo},(26.5,-4.0),0,n,mpn="MSS1246T-104MLB",desc="Power inductor")
    part(f"R{n}05","Device:R",fmt_r(d["rfb1"]),FP["R"],sheet,S(60,46),{"1":vo,"2":fb},(19.5,6.5),90,n,desc="FB top (RFB1)")
    part(f"R{n}06","Device:R",fmt_r(d["rfb2"]),FP["R"],sheet,S(65,46),{"1":fb,"2":"GND"},(17.0,6.5),90,n,desc="FB bottom (RFB2)")
    part(f"R{n}04","Device:R",fmt_r(d["ra"]),FP["R"],sheet,S(44,46),{"1":sw,"2":f"RIP{n}"},(22.0,6.5),90,n,desc="Ripple inj. RA")
    part(f"C{n}04","Device:C",fmt_c(d["ca"]),FP["C"],sheet,S(49,46),{"1":f"RIP{n}","2":vo},(24.5,6.5),90,n,desc="Ripple inj. CA")
    part(f"C{n}05","Device:C",fmt_c(d["cb"]),FP["C"],sheet,S(54,46),{"1":f"RIP{n}","2":fb},(14.5,6.5),90,n,desc="Ripple inj. CB (C0G)")
    for k in range(2):
        part(f"C{n}{10+k}","Device:C","10u 50V",FP["C1210"],sheet,S(84+6*k,30),{"1":vo,"2":"GND"},(36.0+3.3*k,-3.0),270,n,desc="Output cap 10u 50V X7R 1210")
    part(f"R{n}07","Device:R",fmt_r(led_r(d["vout"])),FP["R"],sheet,S(84,46),{"1":vo,"2":f"LED{n}"},(48.5,5.5),0,n,desc="LED resistor")
    part(f"D{n}01","Device:LED","GRN",FP["LED"],sheet,S(92,46),{"1":"GND","2":f"LED{n}"},(52.5,5.5),180,n,desc="Rail-OK LED")
    part(f"J{n+1}","Connector:Screw_Terminal_01x02","24V OUT",FP["JOUT"],sheet,S(104,46),{"1":"GND","2":vo},(58.5,0.0),90,n,mpn="1729128",desc="Output terminal (pin 1 = GND, pin 2 = +)")

RAILS = [
    dict(n=1, sname="Rail1_28V", sheet="rail1_28v", title="Rail 1: 48 V -> 28 V @ 5 A (TPS54560B)", vnet="VOUT_28V"),
    dict(n=2, sname="Rail2_12V", sheet="rail2_12v", title="Rail 2: 48 V -> 12 V @ 4 A (TPS54560B)", vnet="VOUT_12V"),
    dict(n=3, sname="Rail3_24V", sheet="rail3_24v", title="Rail 3: 48 V -> 24 V @ 0.82 A (LM5164)", vnet="VOUT_24V"),
    dict(n=4, sname="Rail4_5V", sheet="rail4_5v",  title="Rail 4: 48 V -> 5 V @ 1 A (TPS54360)", vnet="VOUT_5V_A"),
    dict(n=5, sname="Rail5_5V_IND", sheet="rail5_5v",  title="Rail 5: 48 V -> 5 V @ 2.5 A, independent (TPS54360)", vnet="VOUT_5V_B"),
]
tps_block(1,R1,"VOUT_28V",FP["XAL1510"],"XAL1510-223MEB","22u",31.0,"rail1_28v")
tps_block(2,R2,"VOUT_12V",FP["XAL1510"],"XAL1510-223MEB","22u",31.0,"rail2_12v")
lm_block(3,R3,"VOUT_24V","rail3_24v")
tps_block(4,R4,"VOUT_5V_A",FP["XAL7070"],"XAL7070-333MEB","33u",28.0,"rail4_5v")
tps_block(5,R5,"VOUT_5V_B",FP["XAL7070"],"XAL7070-153MEB","15u",28.0,"rail5_5v")

# ---------------- root sheet: input -------------------------------------------------------
part("J1","Connector:Screw_Terminal_01x02","48V IN",FP["JIN"],"root",S(14,30),{"1":"+48V","2":"GND"},None,0,0,mpn="1714971",desc="Input terminal, 4 mm2")
part("C1","Device:C_Polarized","47u 100V",FP["CP"],"root",S(29,30),{"1":"+48V","2":"GND"},None,0,0,mpn="EEE-FK2A470AP",desc="Bulk input electrolytic")
part("C2","Device:C_Polarized","47u 100V",FP["CP"],"root",S(36,30),{"1":"+48V","2":"GND"},None,0,0,mpn="EEE-FK2A470AP",desc="Bulk input electrolytic")
part("C3","Device:C","2.2u 100V",FP["C1210"],"root",S(42,30),{"1":"+48V","2":"GND"},None,0,0,mpn="GRM32ER72A225KA35L",desc="Input HF cap")
for i in range(4):
    part(f"H{i+1}","Mechanical:MountingHole","M3",FP["MH"],"root",S(14+6*i,52),{},None,0,0,desc="M3 mounting hole")

if __name__=="__main__":
    for k,v in calc.items():
        print(k, {a:(round(b,9) if isinstance(b,float) else b) for a,b in v.items()})
    json.dump(dict(parts=parts, calc=calc, rails=RAILS), open("/home/user/pdb/gen/design.json","w"), indent=1)
    print(len(parts),"parts")
