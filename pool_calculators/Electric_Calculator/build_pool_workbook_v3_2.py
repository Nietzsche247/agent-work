
# build_pool_workbook_v3_2.py
# Upgrades:
#  - Adds --pages argument (e.g., "all" or "1,5-12,200")
#  - Adds pypdfium2 text extractor fallback (more robust than pdfminer on image-heavy PDFs)
#  - Retains pdfplumber + optional tabula-py (Java) for tables
#  - Same workbook schema/tabs as v3_1

import os, re, math, argparse
import pandas as pd
import numpy as np

def have(mod):
    try:
        __import__(mod); return True
    except Exception:
        return False

USE_TABULA   = have("tabula")
USE_PDFPLUMB = have("pdfplumber")
USE_PDFIUM   = have("pypdfium2")  # NEW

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

P_FAMILY_MAP = {
    "INTELLIFLO": "Pump", "SUPERFLO": "Pump", "WHISPERFLO": "Pump", "MAX-E-PRO": "Pump",
    "MASTERTEMP": "Heater", "ETI": "Heater", "ULTRATEMP": "Heat Pump",
    "INTELLICHLOR": "Sanitizer", "ICHLOR": "Sanitizer",
    "CLEANCLEAR": "Filter", "CLEAN & CLEAR": "Filter", "FNS": "Filter", "QUAD D.E.": "Filter", "QUAD DE": "Filter",
    "INTELLICENTER": "Automation", "INTELLICONNECT": "Automation",
    "INTELLIVALVE": "Valve Actuator",
    "BIOSHIELD": "UV", "INTELLICHEM": "Chemical Controller",
    "INTELLIBRITE": "Light", "MICROBRITE": "Light"
}

def norm(s): return re.sub(r"\s+"," ",str(s)).strip()

def guess_family_category(model):
    m = (model or "").upper()
    for key,fam in P_FAMILY_MAP.items():
        if key in m: return fam, fam if fam in ["Pump","Heater","Heat Pump","Filter","Sanitizer"] else fam
    return "Other","Other"

def is_cunickel(text):
    return bool(re.search(r"(cu[\s\-]?ni|cupro[\-\s]?nickel|cupra[\-\s]?nickel)", text or "", re.I))

def extract_voltage(block):
    b = block or ""
    v = ph = None
    if re.search(r"120\s*/\s*240", b): v="120/240"
    elif re.search(r"115\s*/\s*230", b): v="115/230"
    elif re.search(r"208\s*-\s*230|208\s*/\s*230", b): v="208-230"
    elif re.search(r"\b230\b", b): v="230"
    elif re.search(r"\b120\b", b): v="120"
    if re.search(r"\b1[-\s]?phase|\b1\s*ph\b|\bsingle[-\s]?phase", b, re.I): ph="1"
    elif re.search(r"\b3[-\s]?phase|\b3\s*ph\b", b, re.I): ph="3"
    return v, ph

def extract_mca_mocp(block):
    b = block or ""
    mca = mocp = None
    m1 = re.search(r"MCA[:\s]*([0-9]+(?:\.[0-9])?)", b, re.I)
    m2 = re.search(r"(MOCP|MOP|MAX\s*OCP)[:\s]*([0-9]+)", b, re.I)
    if m1: mca = float(m1.group(1))
    if m2: mocp = float(m2.group(2))
    return mca, mocp

def extract_amps(block):
    b = block or ""
    a115 = a230 = None
    m115 = re.search(r"(?i)(?:115V|115 V|120V|120 V).*?(\d{1,2}\.?\d*)\s*A", b)
    m230 = re.search(r"(?i)(?:230V|208-?230V|208/230V).*?(\d{1,2}\.?\d*)\s*A", b)
    if m115: a115 = float(m115.group(1))
    if m230: a230 = float(m230.group(1))
    return a115, a230

def extract_btu(block):
    b = block or ""
    m = re.search(r"\b([1-4]\d{5})\s*BTU", b)  # 100000..499999
    return int(m.group(1)) if m else None

def extract_flow(block):
    b = block or ""
    gmins = re.findall(r"(\d{2,3})\s*GPM", b)
    if not gmins: return None, None
    vals = sorted(set(int(x) for x in gmins))
    return (min(vals), max(vals)) if vals else (None, None)

def rowdict(**kw):
    d = {k:kw.get(k) for k in PRODUCT_MASTER_COLS}
    return d

# ---------- Page parsing helpers -----------
def parse_pages_arg(pages_arg, num_pages=None):
    # "all" -> None ; "1,3-7" -> [1,3,4,5,6,7]
    if not pages_arg or pages_arg.lower()=="all": return None
    out = []
    for chunk in pages_arg.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            a,b = chunk.split("-",1)
            a,b = int(a), int(b)
            out.extend(range(a,b+1))
        else:
            out.append(int(chunk))
    if num_pages:
        out = [p for p in out if 1 <= p <= num_pages]
    return sorted(set(out))

# ---------- Extractors -----------
def parse_with_tabula(pdf_path, pages=None):
    import tabula
    tables = []
    try:
        pg = "all" if pages is None else ",".join(str(p) for p in pages)
        res = tabula.read_pdf(pdf_path, pages=pg, multiple_tables=True, guess=True, lattice=False, stream=True)
        for t in res:
            if isinstance(t, pd.DataFrame) and t.shape[1]>=2:
                tables.append(t)
    except Exception as e:
        print("Tabula parse error:", e)
    return tables

def parse_with_pdfplumber(pdf_path, pages=None):
    import pdfplumber
    pages_txt = []
    with pdfplumber.open(pdf_path) as pdf:
        sel = range(1, len(pdf.pages)+1) if pages is None else pages
        for pno in sel:
            try:
                text = pdf.pages[pno-1].extract_text() or ""
                pages_txt.append((pno, text))
            except Exception:
                pages_txt.append((pno, ""))
    return pages_txt

def parse_with_pdfium(pdf_path, pages=None):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(pdf_path)
    out = []
    sel = range(1, len(pdf)+1) if pages is None else pages
    for pno in sel:
        try:
            page = pdf.get_page(pno-1)
            textpage = page.get_textpage()
            txt = textpage.get_text_range()
            out.append((pno, txt or ""))
        except Exception:
            out.append((pno, ""))
    return out

# ---------- Core build ----------
def build_from_pdf(pdf_path, pages_spec="all"):
    product_rows, part_rows, specs_rows = [], [], []
    seen_skus = set()

    # Page count & selection
    num_pages = None
    if USE_PDFIUM:
        try:
            import pypdfium2 as pdfium
            num_pages = len(pdfium.PdfDocument(pdf_path))
        except Exception:
            num_pages = None
    pages_allow = parse_pages_arg(pages_spec, num_pages)

    # Tables & text
    tables = parse_with_tabula(pdf_path, pages_allow) if USE_TABULA else []
    pages_txt = []
    if USE_PDFPLUMB:
        try:
            pages_txt = parse_with_pdfplumber(pdf_path, pages_allow)
        except Exception:
            pages_txt = []
    if not pages_txt and USE_PDFIUM:
        pages_txt = parse_with_pdfium(pdf_path, pages_allow)

    def commit(brand, family, category, model, sku, block, page):
        nonlocal seen_skus
        if not sku or sku in seen_skus: return
        seen_skus.add(sku)
        fam_guess, cat_guess = guess_family_category(model or sku)
        fam = family or fam_guess
        cat = category or cat_guess

        vol, ph = extract_voltage(block)
        mca, mocp = extract_mca_mocp(block)
        a115, a230 = extract_amps(block)
        btu = extract_btu(block)
        fmin, fmax = extract_flow(block)
        cun = is_cunickel(block)

        pm = rowdict(
            brand="Pentair", family=fam, category=cat, model=model, sku=sku,
            variant=None, fuel=("NG" if " NG" in (block or "").upper() else ("LP" if " LP" in (block or "").upper() else None)),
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
            min_straight_suction_len_in=None, min_flow_gpm=fmin, max_flow_gpm=fmax,
            be_flow_gpm=None, be_efficiency_pct=None, headloss_curve_id=None, pump_curve_id=None,
            btu_output=btu, notes_electrical=None, notes_hydraulic=None,
            source_section_pages=None, source_pdf_page=page
        )
        product_rows.append(pm)
        part_rows.append({"Family": fam, "Model": model, "SKU": sku, "Notes": ""})
        specs_rows.append({
            "Family": fam, "Model": model, "SKU": sku, "Category": cat,
            "Voltage_V": vol, "Phase": ph, "Max_Amps_115": a115, "Max_Amps_230": a230,
            "Breaker_Amps": mocp, "MCA_Amps": mca, "Connection_Unions": "",
            "Min_Flow_GPM": fmin, "Max_Flow_GPM": fmax, "BTU_Output": btu,
            "Electrical_Notes": "", "Hydraulic_Notes": "", "Source_Section_Pages": "", "Source_URL": ""
        })

    # Text scan
    for page, text in pages_txt:
        b = text or ""
        for m in re.finditer(r"(?P<sku>\b[0-9A-Z]{4,}(?:-[0-9A-Z]+)?\b)", b):
            sku = m.group("sku")
            if len(sku) < 5: continue
            if sku.upper() in {"MODEL","PENTAIR","FILTER","VALVE","MASTERTEMP","INTELLIFLO","ULTRATEMP","ICHLOR","INTELLICHLOR"}:
                continue
            # fetch nearby words as a model guess
            line = b[max(0, m.start()-80): m.end()+80]
            model_guess = None
            mg = re.search(r"([A-Z][A-Za-z0-9\-\s]{3,40})\s+" + re.escape(sku), line)
            if mg: model_guess = norm(mg.group(1))
            if not model_guess:
                mg = re.search(re.escape(sku) + r"\s+([A-Z][A-Za-z0-9\-\s]{3,40})", line)
                if mg: model_guess = norm(mg.group(1))
            commit("Pentair", None, None, model_guess or sku, sku, b, page)

    # Table scan
    for t in tables:
        t = t.replace(np.nan, "", regex=False)
        for _, row in t.iterrows():
            rowtxt = " | ".join(str(x) for x in row.values if str(x).strip())
            skus = re.findall(r"\b[0-9A-Z]{4,}(?:-[0-9A-Z]+)?\b", rowtxt)
            if not skus: continue
            model_guess = None
            tokens = [x for x in re.split(r"[|/]", rowtxt) if x.strip()]
            for tok in tokens:
                if re.match(r"^[0-9A-Z\-]{4,}$", tok.strip()):
                    continue
                if re.search(r"[A-Za-z]", tok):
                    model_guess = norm(tok); break
            for sku in skus:
                commit("Pentair", None, None, model_guess or sku, sku, rowtxt, None)

    product = pd.DataFrame(product_rows, columns=PRODUCT_MASTER_COLS).drop_duplicates(subset=["sku"])
    parts   = pd.DataFrame(part_rows, columns=["Family","Model","SKU","Notes"]).drop_duplicates(subset=["SKU"])
    specs   = pd.DataFrame(specs_rows, columns=SPECS_COLS).drop_duplicates(subset=["SKU"])
    return product, parts, specs

# ---------- Seeds (guaranteed coverage) ----------
def seed_specs_parts():
    base = [
        ("Pump","IntelliFlo3 VSF 3 HP","013010","VS Pump","208-230","1",None,12.4,20,None,'2.5\" x 3\"',None,None,None,
         "GFCI per NEC 680.21(C).","VSF maintains set flow.", "Install",""),
        ("Pump","IntelliFlo3 VSF 1.5 HP","011075","VS Pump","115/230","1",12.0,6.4,20,None,'2.5\" x 3\"',None,None,None,
         "Dual voltage; GFCI.","", "Install",""),
        ("Heater","MasterTemp 400","varies","Gas Heater","120/240","1",None,None,15,None,"2.5\" unions",30,None,400000,
         "Fireman’s switch; ~2.5A controls.","Min flow must close PS.","Install",""),
        ("Heater","ETi 400 High Efficiency","461120","Gas Heater (Condensing)","120/240","1",None,None,15,None,'2.5\"/3\"',None,None,399000,
         "Selector plug 120/240.","Condensate handling.","Install",""),
        ("Sanitizer","IntelliChlor IC40","IC40","SCG","PC 120/240","1",None,None,15,None,'2\"',25,105,None,"Requires flow detection.","Bypass >80 gpm.","Install",""),
        ("Filter","Clean & Clear Plus 520","160332","Cartridge Filter",None,None,None,None,None,None,'2\"',None,175,None,"—","Stay under rating.","Specs",""),
    ]
    srows, prows = [], []
    for r in base:
        srows.append(dict(zip(SPECS_COLS, [
            r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8],r[9],r[10],r[11],r[12],r[13],r[14],r[15],r[16],r[17]
        ])))
        prows.append({"Family":r[0],"Model":r[1],"SKU":r[2],"Notes":""})
    return pd.DataFrame(srows, columns=SPECS_COLS), pd.DataFrame(prows, columns=["Family","Model","SKU","Notes"])

# ---------- Workbook writer ----------
def write_workbook(out_path, product, specs, parts):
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

    # Product_Master
    if not product.empty:
        pm_widths = {k:(36 if k in ["notes_electrical","notes_hydraulic"] else 18) for k in product.columns}
        write("Product_Master", product, wrap_cols=["notes_electrical","notes_hydraulic"], widths=pm_widths)
    else:
        write("Product_Master", pd.DataFrame(columns=PRODUCT_MASTER_COLS))

    # Specs & PartNumbers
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

    # Components with formulas
    comp_cols = ["Category","Subcategory","Family","Model","SKU","Includes / Bundle","Short Description",
        "Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps",
        "Min_Flow_GPM","Max_Flow_GPM","BTU_Output","Electrical_Notes","Hydraulic_Notes",
        "Connection_Unions","Source Section / Pages","Source_URL"]
    ws = wb.add_worksheet("Components")
    for c,h in enumerate(comp_cols): ws.write(0,c,h,hdr)
    idx = {h:i for i,h in enumerate(comp_cols)}
    n_rows = 5000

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

    ws.data_validation(1, idx["Category"],    n_rows, idx["Category"],    {"validate":"list","source":"=Lookups!$A$2:$A$1000"})
    ws.data_validation(1, idx["Subcategory"], n_rows, idx["Subcategory"], {"validate":"list","source":"=Lookups!$B$2:$B$1000"})
    ws.data_validation(1, idx["Family"],      n_rows, idx["Family"],      {"validate":"list","source":"=Lookups!$C$2:$C$1000"})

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

    # Helpers
    pipe = pd.DataFrame({"Nominal_Pipe_in":[1.5,2.0,2.5,3.0], "ID_in":[1.61,2.067,2.469,3.068]})
    pipe["Area_ft2"] = np.pi*(pipe["ID_in"]/12/2)**2
    pipe["VelCoeff (ft/s per gpm)"] = 0.321/(pipe["ID_in"]**2)
    write("Hydraulics_Helper", pipe)

    az = pd.DataFrame({
        "Parameter":["Region","Construction Method","Design Turnover (hrs)","Skimmer Flow per Unit (gpm)","Return Line Velocity Max (ft/s)",
                     "Suction Line Velocity Max (ft/s)","Typical Suction Trunk Pipe","Typical Return Manifold Pipe","PVC Hazen-Williams C",
                     "NEC GFCI requirement","Equipotential Bonding Grid","Freeze Protection Setpoint (°F)","Summer Design Air Temp (°F)","UV/Sunlight Consideration"],
        "Value":["Southern Arizona (Phoenix/Tucson)","Shotcrete (Wet-mix)",6,30,8,6,'2.5\" Sch40 PVC','2\" Sch40 PVC',150,
                 "All pump motors on 120–240V ≤60A require GFCI","Bond steel/copper grid; tie at ≥4 points",36,105,"High UV—size SCG generously; maintain CYA 30–50 ppm"],
        "Notes":["Hot/dry climate; high evaporation","Residential inground","Turnover target","25–35 gpm typical","≤8 ft/s to limit head loss/noise",
                 "≤6 ft/s suction to limit entrainment","Trunk from drains/skimmers to pad","Return manifold to inlets","Smooth PVC value",
                 "NEC 680.21(C)","NEC 680.26","AZ rare freeze","Design for extreme highs","High UV increases chlorine demand"]
    })
    write("AZ_Shotcrete_Defaults", az, widths={"Notes":44})

    flow = pd.DataFrame({"Component":["IntelliChlor SCG (all)","Clean & Clear Plus 240","Clean & Clear Plus 320","Clean & Clear Plus 420","Clean & Clear Plus 520","FNS Plus 60 (DE)","Quad DE 100"],
                         "Min_GPM":[25,"","","","","",""], "Max_GPM":[105,100,125,150,175,120,200],
                         "Design_Note":["Bypass >80 gpm; 12–18\" straight before cell","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow","Do not exceed max flow"]})
    write("Flow_Drivers", flow)

    nec = pd.DataFrame({"Topic":["Pump GFCI (NEC 680.21(C))","Equipotential Bonding (NEC 680.26)","MasterTemp wiring note"],
                        "Summary":["All 120–240V ≤60A pump motors require Class A GFCI (receptacle or breaker).",
                                   "Bond metallic parts, rebar/mesh, and perimeter surfaces into equipotential grid.",
                                   "Use Fireman’s switch w/ automation; operating draw ~2.5A @240V; 15A circuit capacity."]})
    write("NEC680_Refs", nec, widths={"Summary":50})

    ws_calc = wb.add_worksheet("Design_Calc")
    ws_calc.write_row(0,0,["Input_Label","Value"], hdr)
    rows = [["Pool Volume (gal)",20000],["Turnover Target (hrs)",6],["Target Flow (GPM)","=ROUND(B1/B2,1)"],
            ["Selected Filter Model","Clean & Clear Plus 420"],["Filter Max Flow (GPM)","=XLOOKUP(B4,Filters!A:A,Filters!D:D)"],
            ["Flow OK?","=IF(B3<=B5,\"YES\",\"NO\")"]]
    r=1
    for k,v in rows: ws_calc.write(r,0,k); ws_calc.write(r,1,v); r+=1

    filt = pd.DataFrame({"Filter_Model":["Clean & Clear Plus 240","Clean & Clear Plus 320","Clean & Clear Plus 420","Clean & Clear Plus 520","FNS Plus 60 (DE)","Quad DE 100"],
                         "Pentair_SKU":["1603xx","1603xx","160301 (EC)","160332 (EC)","varies","varies"],
                         "Area_sqft":[240,320,420,520,120,200],
                         "Max_Flow_GPM":[100,125,150,175,120,200]})
    write("Filters", filt)

    wb.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf_path","-pdf", required=True)
    ap.add_argument("--out_xlsx","-o", required=True)
    ap.add_argument("--pages", default="all", help='Pages to parse, e.g. "all" or "1,4-12,55"')
    args = ap.parse_args()

    product, parts, specs = build_from_pdf(args.pdf_path, args.pages)
    s_seed, p_seed = seed_specs_parts()
    specs = pd.concat([specs, s_seed], ignore_index=True).drop_duplicates(subset=["Family","Model","SKU"])
    parts = pd.concat([parts, p_seed], ignore_index=True).drop_duplicates(subset=["Family","Model","SKU"])

    # Lift from Product_Master into Specs when available
    if not product.empty:
        lift = product.rename(columns={
            "family":"Family","model":"Model","sku":"SKU","category":"Category",
            "voltage_nominal_v":"Voltage_V","phase":"Phase",
            "oem_mocp_a":"Breaker_Amps","oem_mca_a":"MCA_Amps",
            "min_flow_gpm":"Min_Flow_GPM","max_flow_gpm":"Max_Flow_GPM","btu_output":"BTU_Output"
        })
        cols = ["Family","Model","SKU","Category","Voltage_V","Phase","Breaker_Amps","MCA_Amps","Min_Flow_GPM","Max_Flow_GPM","BTU_Output"]
        specs = pd.concat([specs, lift[cols]], ignore_index=True).drop_duplicates(subset=["SKU"])

    write_workbook(args.out_xlsx, product, specs, parts)

if __name__ == "__main__":
    main()
