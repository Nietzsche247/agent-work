# build_pool_workbook_v3.py
import os, sys, re, json, math, subprocess, shutil
import pandas as pd
import numpy as np

# Optional imports guarded at runtime
def have(mod):
    try:
        __import__(mod); return True
    except Exception:
        return False

USE_TABULA   = have("tabula")
USE_PDFPLUMB = have("pdfplumber")

# --------- Column Definitions (wide + calculator-friendly) ----------
PRODUCT_MASTER_COLS = [
    "brand","family","category","model","sku","variant","fuel","material_variant","cupro_nickel",
    "voltage_nominal_v","phase","frequency_hz","hp_thp","nameplate_fla_a","lra_inrush_a","service_factor",
    "power_factor","motor_type","speed_control","rpm_min","rpm_max","drive_present","oem_mca_a","oem_mocp_a",
    "breaker_poles","breaker_rating_a","gfci_required","afci_required","dedicated_circuit_required",
    "control_voltage_v","control_current_ma",
    "suction_size_in","suction_type","discharge_size_in","discharge_type","connection_unions",
    "recommended_pipe_dia_in","max_working_pressure_psi","max_water_temp_f","min_straight_suction_len_in",
    "min_flow_gpm","max_flow_gpm","be_flow_gpm","be_efficiency_pct","headloss_curve_id","pump_curve_id",
    "btu_output","notes_electrical","notes_hydraulic","source_section_pages","source_pdf_page"
]

SPECS_COLS = [
    "Family","Model","SKU","Category","Voltage_V","Phase","Max_Amps_115","Max_Amps_230",
    "Breaker_Amps","MCA_Amps","Connection_Unions","Min_Flow_GPM","Max_Flow_GPM","BTU_Output",
    "Electrical_Notes","Hydraulic_Notes","Source_Section_Pages","Source_URL"
]

# --------- Heuristics / patterns ----------
P_FAMILY_MAP = {
    "INTELLIFLO": "Pump", "SUPERFLO": "Pump", "WHISPERFLO": "Pump", "MAX-E-PRO": "Pump",
    "MASTERTEMP": "Heater", "ETI": "Heater", "ULTRATEMP": "Heat Pump",
    "INTELLICHLOR": "Sanitizer", "ICHLOR": "Sanitizer",
    "CLEANCLEAR": "Filter", "CLEAN & CLEAR": "Filter", "FNS": "Filter", "QUAD D.E.": "Filter", "QUAD DE": "Filter",
    "INTELLICENTER": "Automation", "INTELLICONNECT": "Automation",
    "INTELLIVALVE": "Valve Actuator", "VALVE": "Valve",
    "BIOSHIELD": "UV", "INTELLICHEM": "Chemical Controller",
    "INTELLIBRITE": "Light", "MICROBRITE": "Light"
}
FUEL_MAP = {"NG":"NG","LP":"LP","NAT":"NG","PROP":"LP"}

def norm(s):
    return re.sub(r"\s+"," ",str(s)).strip()

def guess_family_category(model):
    m = model.upper()
    for key,fam in P_FAMILY_MAP.items():
        if key in m:
            return fam, fam if fam in ["Pump","Heater","Heat Pump","Filter","Sanitizer"] else (
                   "Automation" if fam=="Automation" else fam)
    return "Other","Other"

def is_cunickel(text):
    return bool(re.search(r"(cu[\s\-]?ni|cupro[\-\s]?nickel|cupra[\-\s]?nickel)", text, re.I))

def extract_voltage(block):
    # returns nominal voltage string and phase if can be inferred
    v = None; ph = None
    if re.search(r"120\s*/\s*240", block): v="120/240"
    elif re.search(r"115\s*/\s*230", block): v="115/230"
    elif re.search(r"208\s*-\s*230|208\s*/\s*230", block): v="208-230"
    elif re.search(r"\b230\b", block): v="230"
    elif re.search(r"\b120\b", block): v="120"
    if re.search(r"\b1[-\s]?phase|\b1\s*ph\b|\bsingle[-\s]?phase", block, re.I): ph="1"
    elif re.search(r"\b3[-\s]?phase|\b3\s*ph\b", block, re.I): ph="3"
    return v, ph

def extract_mca_mocp(block):
    mca = None; mocp = None
    m1 = re.search(r"MCA[:\s]*([0-9]+(?:\.[0-9])?)", block, re.I)
    m2 = re.search(r"(MOCP|MOP|MAX\s*OCP)[:\s]*([0-9]+)", block, re.I)
    if m1: mca = float(m1.group(1))
    if m2: mocp = float(m2.group(2))
    return mca, mocp

def extract_amps(block):
    a115 = None; a230 = None
    m115 = re.search(r"(?i)(?:115V|115 V|120V).*?(\d{1,2}\.?\d*)\s*A", block)
    m230 = re.search(r"(?i)(?:230V|208-?230V|208/230V).*?(\d{1,2}\.?\d*)\s*A", block)
    if m115: a115 = float(m115.group(1))
    if m230: a230 = float(m230.group(1))
    return a115, a230

def extract_btu(block):
    m = re.search(r"\b([1-4]\d{5})\s*BTU", block)  # 100000..499999
    return int(m.group(1)) if m else None

def extract_flow(block):
    gmins = re.findall(r"(\d{2,3})\s*GPM", block)
    if not gmins: return None, None
    vals = sorted(set(int(x) for x in gmins))
    return (min(vals), max(vals)) if vals else (None, None)

def rowdict(**kw): return {k:kw.get(k) for k in PRODUCT_MASTER_COLS}

# --------- PDF readers ----------
def parse_with_tabula(pdf_path):
    import tabula
    dfs = []
    try:
        pages = "all"
        tables = tabula.read_pdf(pdf_path, pages=pages, multiple_tables=True, guess=True, lattice=False, stream=True)
        for t in tables:
            if isinstance(t, pd.DataFrame) and t.shape[1]>=2:
                dfs.append(t)
    except Exception as e:
        print("Tabula parse error:", e)
    return dfs

def parse_with_pdfplumber(pdf_path):
    import pdfplumber
    pages_txt = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, p in enumerate(pdf.pages, start=1):
            try:
                pages_txt.append((i, p.extract_text() or ""))
            except Exception:
                pages_txt.append((i, ""))
    return pages_txt

# --------- Main parse logic ----------
def build_from_pdf(pdf_path):
    product_rows = []
    part_rows = []
    specs_rows = []
    parse_log = []

    # 1) Try Tabula/Tabular parse first
    if USE_TABULA:
        tables = parse_with_tabula(pdf_path)
    else:
        tables = []

    # 2) pdfplumber text fallback
    pages_txt = parse_with_pdfplumber(pdf_path) if USE_PDFPLUMB else []

    # ---- Heuristic: search text for SKU blocks & attributes ----
    seen_skus = set()

    def commit_row(brand, family, category, model, sku, block, page):
        nonlocal seen_skus
        if not sku or sku in seen_skus: return
        seen_skus.add(sku)

        brand = "Pentair"
        fam, cat_guess = guess_family_category(model or "")
        fam = family or fam
        category = category or cat_guess

        vol, ph = extract_voltage(block)
        mca, mocp = extract_mca_mocp(block)
        a115, a230 = extract_amps(block)
        btu = extract_btu(block)
        fmin, fmax = extract_flow(block)
        cun = is_cunickel(block)

        # Product_Master row
        pm = rowdict(
            brand=brand, family=fam, category=category, model=model, sku=sku,
            variant=None, fuel=("NG" if " NG" in block.upper() else ("LP" if " LP" in block.upper() else None)),
            material_variant="CuNi" if cun else None, cupro_nickel=bool(cun),
            voltage_nominal_v=vol, phase=ph, frequency_hz=60,
            nameplate_fla_a=None, lra_inrush_a=None, service_factor=None, power_factor=None,
            motor_type=None, speed_control=None, rpm_min=None, rpm_max=None, drive_present=None,
            oem_mca_a=mca, oem_mocp_a=mocp, breaker_poles=None, breaker_rating_a=mocp,
            gfci_required="Yes" if fam in ["Pump","Light"] or (vol and any(x in vol for x in ["120","230","208"])) else None,
            afci_required=None, dedicated_circuit_required="Yes" if fam in ["Heater","Heat Pump"] else None,
            control_voltage_v=None, control_current_ma=None,
            suction_size_in=None, suction_type=None, discharge_size_in=None, discharge_type=None,
            connection_unions=None, recommended_pipe_dia_in=None, max_working_pressure_psi=None, max_water_temp_f=None,
            min_straight_suction_len_in=None,
            min_flow_gpm=fmin, max_flow_gpm=fmax, be_flow_gpm=None, be_efficiency_pct=None,
            headloss_curve_id=None, pump_curve_id=None, btu_output=btu,
            notes_electrical=None, notes_hydraulic=None,
            source_section_pages=None, source_pdf_page=page
        )
        product_rows.append(pm)

        # PartNumbers row
        part_rows.append({"Family": fam, "Model": model, "SKU": sku, "Notes": ""})

        # Specs row (downstream XLOOKUP)
        specs_rows.append({
            "Family": fam, "Model": model, "SKU": sku, "Category": category,
            "Voltage_V": vol, "Phase": ph, "Max_Amps_115": a115, "Max_Amps_230": a230,
            "Breaker_Amps": mocp, "MCA_Amps": mca, "Connection_Unions": "",
            "Min_Flow_GPM": fmin, "Max_Flow_GPM": fmax, "BTU_Output": btu,
            "Electrical_Notes": "", "Hydraulic_Notes": "", "Source_Section_Pages": "", "Source_URL": ""
        })

    # ---- From pdfplumber text ----
    for page, text in pages_txt:
        block = text or ""
        # Find lines that look like "MODEL ... SKU ..." or "PART NO ..." etc.
        # capture SKUs: alnum or digits with hyphens/letters typical of Pentair
        for m in re.finditer(r"(?P<sku>\b[0-9A-Z]{4,}[-]?[0-9A-Z]*\b)", block):
            sku = m.group("sku")
            # rough filters to avoid English words
            if len(sku) < 5: continue
            if sku.upper() in ["MODEL","MASTERTEMP","INTELLIFLO","PENTAIR","ULTRATEMP","ICHLOR","INTELLICHLOR","VALVE","FILTER"]:
                continue
            # model guess: take nearby words on the line
            line = block[max(0, m.start()-80): m.end()+80]
            model_guess = None
            # Pull tokens before/after SKU that look like model names
            mg = re.search(r"([A-Z][A-Za-z0-9\-\s]{3,40})\s+" + re.escape(sku), line)
            if mg: model_guess = norm(mg.group(1))
            if not model_guess:
                mg = re.search(re.escape(sku) + r"\s+([A-Z][A-Za-z0-9\-\s]{3,40})", line)
                if mg: model_guess = norm(mg.group(1))
            fam, cat = guess_family_category(model_guess or sku)
            commit_row("Pentair", fam, cat, model_guess or sku, sku, block, page)

    # ---- From Tabula tables (if any) ----
    for t in tables:
        # unify columns to single string per row and regex out fields
        t = t.replace(np.nan, "", regex=False)
        for _, row in t.iterrows():
            rowtxt = " | ".join(str(x) for x in row.values if str(x).strip())
            skus = re.findall(r"\b[0-9A-Z]{4,}(?:-[0-9A-Z]+)?\b", rowtxt)
            if not skus:
                continue
            model_guess = None
            # take first non-sku strong token as model guess
            tokens = [x for x in re.split(r"[|/]", rowtxt) if x.strip()]
            for tok in tokens:
                if re.match(r"^[0-9A-Z\-]{4,}$", tok.strip()):
                    continue
                if re.search(r"[A-Za-z]", tok):
                    model_guess = norm(tok); break
            for sku in skus:
                fam, cat = guess_family_category(model_guess or sku)
                commit_row("Pentair", fam, cat, model_guess or sku, sku, rowtxt, None)

    # --- Deduplicate and frame ---
    product = pd.DataFrame(product_rows, columns=PRODUCT_MASTER_COLS).drop_duplicates(subset=["sku"])
    parts   = pd.DataFrame(part_rows, columns=["Family","Model","SKU","Notes"]).drop_duplicates(subset=["SKU"])
    specs   = pd.DataFrame(specs_rows, columns=SPECS_COLS).drop_duplicates(subset=["SKU"])

    # Keep a parse log
    parse_log = []
    if USE_TABULA: parse_log.append({"engine":"tabula","note":"used"})
    if USE_PDFPLUMB: parse_log.append({"engine":"pdfplumber","note":"used"})
    if not USE_TABULA and not USE_PDFPLUMB:
        parse_log.append({"engine":"none","note":"no PDF engines available; only seed rows will appear"})

    return product, parts, specs, pd.DataFrame(parse_log)

# --------- Seed rows (guaranteed coverage even if parser misses pieces) ----------
def seed_specs_parts():
    base = [
        # Family, Model, SKU, Category, Voltage, Phase, A115, A230, Breaker, MCA, Unions, MinGPM, MaxGPM, BTU
        ("Pump","IntelliFlo3 VSF 3 HP","013010","VS Pump","208-230","1",None,12.4,20,None,'2.5" x 3"',None,None,None,
         "GFCI per NEC 680.21(C).","VSF maintains set flow.", "Install",""),
        ("Pump","IntelliFlo3 VSF 1.5 HP","011075","VS Pump","115/230","1",12.0,6.4,20,None,'2.5" x 3"',None,None,None,
         "Dual voltage; GFCI.","", "Install",""),
        ("Heater","MasterTemp 400","varies","Gas Heater","120/240","1",None,None,15,None,'2.5" unions",30,None,400000,
         "Fireman’s switch; ~2.5A controls.","Min flow must close PS.","Install",""),
        ("Heater","ETi 400 High Efficiency","461120","Gas Heater (Condensing)","120/240","1",None,None,15,None,'2.5\"/3\"',None,None,399000,
         "Selector plug 120/240.","Condensate handling.","Install",""),
        ("Sanitizer","IntelliChlor IC40","IC40","SCG","PC 120/240","1",None,None,15,None,'2\"',25,105,None,"Requires flow detection.","Bypass >80 gpm.","Install",""),
        ("Filter","Clean & Clear Plus 520","160332","Cartridge Filter",None,None,None,None,None,None,'2\"',None,175,None,"—","Stay under rating.","Specs",""),
    ]
    srows = []
    prows = []
    for r in base:
        s = dict(zip(SPECS_COLS, [
            r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8],r[9],r[10],r[11],r[12],r[13],r[14],r[15],r[16],r[17]
        ]))
        srows.append(s)
        prows.append({"Family":r[0],"Model":r[1],"SKU":r[2],"Notes":""})
    return pd.DataFrame(srows, columns=SPECS_COLS), pd.DataFrame(prows, columns=["Family","Model","SKU","Notes"])

# --------- Workbook writer ----------
def write_workbook(out_path, product_master, specs, parts, parse_log):
    import xlsxwriter
    wb = xlsxwriter.Workbook(out_path, {'nan_inf_to_errors': True})
    hdr = wb.add_format({"bold":True,"bg_color":"#F2F2F2","border":1})
    wrap = wb.add_format({"text_wrap":True})

    def write(wsname, df, wrap_cols=None, widths=None):
        ws = wb.add_worksheet(wsname[:31])
        for c,h in enumerate(df.columns): ws.write(0,c,h, hdr)
        for r,row in enumerate(df.itertuples(index=False), start=1):
            for c,val in enumerate(row):
                ws.write(r,c,"" if (pd.isna(val) or val is None) else val)
        ws.autofilter(0,0,len(df),len(df.columns)-1)
        if widths:
            for name,w in widths.items():
                if name in df.columns:
                    i = list(df.columns).index(name)
                    ws.set_column(i,i,w, wrap if (wrap_cols and name in wrap_cols) else None)
        return ws

    # Product_Master (rich fields)
    pm_widths = {k:(36 if k in ["notes_electrical","notes_hydraulic"] else 18) for k in product_master.columns}
    write("Product_Master", product_master, wrap_cols=["notes_electrical","notes_hydraulic"], widths=pm_widths)

    # Specs & PartNumbers (for Components XLOOKUP)
    write("Specs", specs, wrap_cols=["Electrical_Notes","Hydraulic_Notes"], widths={"Electrical_Notes":44,"Hydraulic_Notes":40})
    write("PartNumbers", parts, widths={"Family":18,"Model":28,"SKU":20,"Notes":36})

    # Lookups
    families = sorted(specs["Family"].dropna().unique().tolist())
    cats     = sorted(specs["Category"].dropna().unique().tolist())
    subcats  = ["Pumps","Heaters/Heat Pumps","Salt Chlorine Generators","Filters","Automation","Valves/Actuators","UV Systems","Electrical","Lights","Chemical Control"]
    max_len  = max(len(families),len(cats),len(subcats))
    def pad(lst,n): return lst+[""]*(n-len(lst))
    lookups = pd.DataFrame({"Category":pad(cats,max_len),"Subcategory":pad(subcats,max_len),"Product Family":pad(families,max_len)})
    write("Lookups", lookups)

    # Components master (blank body, formulas down)
    comp_cols = ["Category","Subcategory","Family","Model","SKU","Includes / Bundle","Short Description",
        "Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps",
        "Min_Flow_GPM","Max_Flow_GPM","BTU_Output","Electrical_Notes","Hydraulic_Notes",
        "Connection_Unions","Source Section / Pages","Source_URL"]
    ws = wb.add_worksheet("Components")
    for c,h in enumerate(comp_cols): ws.write(0,c,h,hdr)
    idx = {h:i for i,h in enumerate(comp_cols)}
    n_rows = 5000

    # Names for XLOOKUP
    sp_last = len(specs)+1
    wb.define_name("SP_Family", f"=Specs!$A$2:$A${sp_last}")
    wb.define_name("SP_Model",  f"=Specs!$B$2:$B${sp_last}")
    names = {
        "SP_SKU":"C","SP_Category":"D","SP_Voltage":"E","SP_Phase":"F","SP_A115":"G","SP_A230":"H","SP_Breaker":"I","SP_MCA":"J",
        "SP_Unions":"K","SP_MinGPM":"L","SP_MaxGPM":"M","SP_BTU":"N","SP_ElNotes":"O","SP_HyNotes":"P","SP_Source":"Q","SP_URL":"R"
    }
    for nm, col in names.items():
        wb.define_name(nm, f"=Specs!${col}$2:${col}${sp_last}")

    pn_last = len(parts)+1
    wb.define_name("PN_Family", f"=PartNumbers!$A$2:$A${pn_last}")
    wb.define_name("PN_Model",  f"=PartNumbers!$B$2:$B${pn_last}")
    wb.define_name("PN_SKU",    f"=PartNumbers!$C$2:$C${pn_last}")

    # Data validation
    ws.data_validation(1, idx["Category"],    n_rows, idx["Category"],    {"validate":"list","source":"=Lookups!$A$2:$A$1000"})
    ws.data_validation(1, idx["Subcategory"], n_rows, idx["Subcategory"], {"validate":"list","source":"=Lookups!$B$2:$B$1000"})
    ws.data_validation(1, idx["Family"],      n_rows, idx["Family"],      {"validate":"list","source":"=Lookups!$C$2:$C$1000"})

    # Hidden key & formulas
    key_col = len(comp_cols)
    ws.write(0, key_col, "Lookup Key (hidden)", hdr)
    for r in range(1, n_rows+1):
        rw = r+1
        ws.write_formula(r, key_col, f"=TRIM($C{rw}&\"|\"&$D{rw})")
        ws.write_formula(r, idx["SKU"], f"=IFERROR(XLOOKUP(1,(PartNumbers!$A:$A=$C{rw})*(PartNumbers!$B:$B=$D{rw}),PartNumbers!$C:$C,\"\",0),\"\")")
        ws.write_formula(r, idx["Category"], f"=IFERROR(XLOOKUP(1,(SP_Family=$C{rw})*(SP_Model=$D{rw}),SP_Category,\"\",0),\"\")")
        for colname, nm in [("Voltage_V","SP_Voltage"),("Phase","SP_Phase"),("Max_Amps_115","SP_A115"),("Max_Amps_230","SP_A230"),
                            ("Breaker_Amps","SP_Breaker"),("MCA_Amps","SP_MCA"),("Min_Flow_GPM","SP_MinGPM"),("Max_Flow_GPM","SP_MaxGPM"),
                            ("BTU_Output","SP_BTU"),("Electrical_Notes","SP_ElNotes"),("Hydraulic_Notes","SP_HyNotes"),
                            ("Connection_Unions","SP_Unions"),("Source Section / Pages","SP_Source"),("Source_URL","SP_URL")]:
            ws.write_formula(r, idx[colname], f"=IFERROR(XLOOKUP(1,(SP_Family=$C{rw})*(SP_Model=$D{rw}),{nm},\"\",0),\"\")")
    ws.freeze_panes(1,0)

    # Helpers (AZ defaults, hydraulics, etc.)
    def w(name, arr, widths=None):
        df = pd.DataFrame(arr)
        write(name, df, widths=widths)

    # Hydraulics helper
    pipe = pd.DataFrame({
        "Nominal_Pipe_in":[1.5,2.0,2.5,3.0],
        "ID_in":[1.61,2.067,2.469,3.068]
    })
    pipe["Area_ft2"] = np.pi*(pipe["ID_in"]/12/2)**2
    pipe["VelCoeff (ft/s per gpm)"] = 0.321/(pipe["ID_in"]**2)
    write("Hydraulics_Helper", pipe)

    az = pd.DataFrame({
        "Parameter":["Region","Construction Method","Design Turnover (hrs)","Skimmer Flow per Unit (gpm)",
                     "Return Line Velocity Max (ft/s)","Suction Line Velocity Max (ft/s)",
                     "Typical Suction Trunk Pipe","Typical Return Manifold Pipe","PVC Hazen-Williams C",
                     "NEC GFCI requirement","Equipotential Bonding Grid","Freeze Protection Setpoint (°F)",
                     "Summer Design Air Temp (°F)","UV/Sunlight Consideration"],
        "Value":["Southern Arizona (Phoenix/Tucson)","Shotcrete (Wet-mix)",6,30,8,6,'2.5" Sch40 PVC','2" Sch40 PVC',150,
                 "All pump motors on 120–240V ≤60A require GFCI","Bond steel/copper grid; tie at ≥4 points",36,105,
                 "High UV—size SCG generously; maintain CYA 30–50 ppm"],
        "Notes":["Hot/dry climate; high evaporation","Residential inground","Turnover target",
                 "25–35 gpm typical by manufacturer","≤8 ft/s to limit head loss/noise","≤6 ft/s suction to limit entrainment",
                 "Trunk from drains/skimmers to pad","Return manifold to inlets","Smooth PVC value",
                 "NEC 680.21(C)","NEC 680.26","AZ rare freeze","Design for extreme highs","High UV increases chlorine demand"]
    })
    write("AZ_Shotcrete_Defaults", az, widths={"Notes":44})

    # Flow drivers (filters & SCG)
    flow = pd.DataFrame({
        "Component":["IntelliChlor SCG (all)","Clean & Clear Plus 240","Clean & Clear Plus 320","Clean & Clear Plus 420","Clean & Clear Plus 520","FNS Plus 60 (DE)","Quad DE 100"],
        "Min_GPM":[25,"","","","","",""], "Max_GPM":[105,100,125,150,175,120,200],
        "Design_Note":["Bypass >80 gpm; 12–18\" straight before cell","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow"]
    })
    write("Flow_Drivers", flow)

    # NEC refs
    nec = pd.DataFrame({
        "Topic":["Pump GFCI (NEC 680.21(C))","Equipotential Bonding (NEC 680.26)","MasterTemp wiring note"],
        "Summary":["All 120–240V ≤60A pump motors require Class A GFCI (receptacle or breaker).",
                   "Bond metallic parts, rebar/mesh, and perimeter surfaces into equipotential grid.",
                   "Use Fireman’s switch w/ automation; operating draw ~2.5A @240V; 15A circuit capacity."]
    })
    write("NEC680_Refs", nec, widths={"Summary":50})

    # Design_Calc (simple)
    ws_calc = wb.add_worksheet("Design_Calc")
    ws_calc.write_row(0,0,["Input_Label","Value"], hdr)
    rows = [
        ["Pool Volume (gal)", 20000],
        ["Turnover Target (hrs)", 6],
        ["Target Flow (GPM)","=ROUND(B1/B2,1)"],
        ["Selected Filter Model","Clean & Clear Plus 420"],
        ["Filter Max Flow (GPM)","=XLOOKUP(B4,Filters!A:A,Filters!D:D)"],
        ["Flow OK?","=IF(B3<=B5,\"YES\",\"NO\")"]
    ]
    r=1
    for k,v in rows:
        ws_calc.write(r,0,k); ws_calc.write(r,1,v); r+=1

    # Filters tab (for the calc above)
    filt = pd.DataFrame({
        "Filter_Model":["Clean & Clear Plus 240","Clean & Clear Plus 320","Clean & Clear Plus 420","Clean & Clear Plus 520","FNS Plus 60 (DE)","Quad DE 100"],
        "Pentair_SKU":["1603xx","1603xx","160301 (EC)","160332 (EC)","varies","varies"],
        "Area_sqft":[240,320,420,520,120,200],
        "Max_Flow_GPM":[100,125,150,175,120,200]
    })
    write("Filters", filt)

    # Parse log
    write("Parse_Log", parse_log)

    wb.close()

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("-pdf","--pdf_path", required=True, help="Path to Pentair 2024-2025 Complete Workbook.pdf")
    ap.add_argument("-o","--out_xlsx",  required=True, help="Destination XLSX")
    args = ap.parse_args()

    # Build from pdf
    product, parts, specs, parse_log = build_from_pdf(args.pdf_path)

    # Seed in case parser is partial
    s_seed, p_seed = seed_specs_parts()
    specs = pd.concat([specs, s_seed], ignore_index=True).drop_duplicates(subset=["Family","Model","SKU"])
    parts = pd.concat([parts, p_seed], ignore_index=True).drop_duplicates(subset=["Family","Model","SKU"])

    # Upgrade Specs from Product_Master where possible
    if not product.empty:
        # Map fields onto Specs
        lift = product.rename(columns={
            "family":"Family","model":"Model","sku":"SKU","category":"Category","voltage_nominal_v":"Voltage_V","phase":"Phase",
            "oem_mocp_a":"Breaker_Amps","oem_mca_a":"MCA_Amps","min_flow_gpm":"Min_Flow_GPM","max_flow_gpm":"Max_Flow_GPM","btu_output":"BTU_Output"
        })
        cols = ["Family","Model","SKU","Category","Voltage_V","Phase","Breaker_Amps","MCA_Amps","Min_Flow_GPM","Max_Flow_GPM","BTU_Output"]
        specs = specs.merge(lift[cols].drop_duplicates(subset=["SKU"]), how="outer", on=["SKU","Family","Model","Category","Voltage_V","Phase","Breaker_Amps","MCA_Amps","Min_Flow_GPM","Max_Flow_GPM","BTU_Output"])

    # Write workbook
    write_workbook(args.out_xlsx, product, specs, parts, parse_log=pd.DataFrame([{"ok":True}]))

if __name__ == "__main__":
    main()
