# build_pool_workbook.py
import pandas as pd, numpy as np, xlsxwriter, os, sys

# -----------------------------
# Helper
# -----------------------------
def wrap(val):
    return "" if (pd.isna(val) or val is None) else val

def add_table(ws, df, fmt_header, text_wrap_cols=None):
    for c, h in enumerate(df.columns):
        ws.write(0, c, h, fmt_header)
    for r, row in enumerate(df.itertuples(index=False), start=1):
        for c, val in enumerate(row):
            ws.write(r, c, "" if pd.isna(val) else val)
    ws.autofilter(0,0,len(df),len(df.columns)-1)
    if text_wrap_cols:
        for col in text_wrap_cols:
            if col in df.columns:
                idx = list(df.columns).index(col)
                ws.set_column(idx, idx, 28, wb.add_format({"text_wrap": True}))

# -----------------------------
# Specs (canonical electrical + hydraulic) — expanded Pentair set
# Notes:
#  - SKUs in Specs can be "varies" when the family/model maps to many order codes.
#  - The separate PartNumbers sheet handles Family+Model → exact SKU.
# -----------------------------
spec_rows = [
    # -------- PUMPS (VS/VSF) --------
    ["Pump","IntelliFlo3 VSF 3 HP","013010 / 013028 (verify)","VS Pump","208–230","1","","12.4","20","","2.5\" x 3\" unions","","","","GFCI per NEC 680.21(C). Nameplate ~12.4–11.2A @208–230V.","VSF maintains set flow within limits.","Install Guide",""],
    ["Pump","IntelliFlo3 VSF 1.5 HP","011075 / 011076 (verify)","VS Pump","115/208–230","1","12.0","6.4","20","","2.5\" x 3\" unions","","","","115V max ~12A; 208–230V ~6.4–5.9A; GFCI required.","VSF maintains set flow within limits.","Install Guide",""],
    ["Pump","SuperFlo VS 1.5 HP (342001)","342001 / EC-342001","VS Pump","115/208–230","1","13.2","12.0","20","","1.5\" int / 2\" ext unions","","","","Auto-senses 115/230V; ~13.2A@115V, ~11.5–12A@230V; GFCI.","Pools up to ~1.5 HP demand.","Specs",""],
    ["Pump","WhisperFlo XF VS","varies","VS Pump","208–230","1","","","30","","2.5\" x 3\" unions","","","","High-flow variable speed; GFCI.","High head / large bodies.","Catalog",""],
    ["Pump","IntelliFlo XF VSF","varies","VS Pump","208–230","1","","","30","","2.5\" x 3\" unions","","","","VSF control; GFCI.","High-flow commercial-lite.","Catalog",""],
    ["Pump","Max-E-Pro XF VS","varies","VS Pump","208–230","1","","","30","","2.5\" x 3\" unions","","","","High-flow variable speed; GFCI.","High head.","Catalog",""],

    # -------- GAS HEATERS --------
    ["Heater","MasterTemp 125","varies","Gas Heater","120/240","1","","","15","","2\" unions","20","","125000","Operating draw ~2.5A@240V; Fireman’s switch w/ automation.","Min flow must close pressure switch.","Installation (p.30)",""],
    ["Heater","MasterTemp 200","varies","Gas Heater","120/240","1","","","15","","2\" unions","20","","200000","As above.","As above.","Installation",""],
    ["Heater","MasterTemp 250","varies","Gas Heater","120/240","1","","","15","","2\" unions","20","","250000","As above.","As above.","Installation",""],
    ["Heater","MasterTemp 300","varies","Gas Heater","120/240","1","","","15","","2.5\" unions","30","","300000","As above.","As above.","Installation",""],
    ["Heater","MasterTemp 400","varies","Gas Heater","120/240","1","","","15","","2.5\" unions","30","","400000","As above.","As above.","Installation",""],
    ["Heater","ETi 400 High Efficiency","461120 (family)","Gas Heater (Condensing)","120/240 (selector plug)","1","","","15","","2.5\"/3\" PVC; Cat IV","","","399000","Selector: BLUE=120V, RED=240V; bonding required.","Condensate drain/neutralizer; Cat IV venting.","Electrical Connections",""],

    # -------- HEAT PUMPS --------
    ["Heat Pump","UltraTemp 70","varies","Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","See nameplate for MCA/MOP; RS-485 capable.","Parallel piping for multiple units.","Install",""],
    ["Heat Pump","UltraTemp 90","varies","Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","As above.","As above.","Install",""],
    ["Heat Pump","UltraTemp 110","varies","Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","As above.","As above.","Install",""],
    ["Heat Pump","UltraTemp 120","varies","Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","As above.","As above.","Install",""],
    ["Heat Pump","UltraTemp 140","varies","Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","As above.","As above.","Install",""],
    ["Heat Pump","UltraTemp ETi Hybrid","varies","Hybrid Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","Hybrid w/ gas; see MCA/MOCP.","Parallel/Bypass as needed.","Install",""],

    # -------- SWG / CHLORINATORS --------
    ["Sanitizer","IntelliChlor IC15","IC15","SCG","Power Center 120/240 input","1","","","15","","2\" unions","20","60","","For smaller pools; PC100/PP40 power centers.","Flow switch interlock.","Installation",""],
    ["Sanitizer","IntelliChlor IC20","IC20","SCG","Power Center 120/240 input","1","","","15","","2\" unions","25","105","","As above.","Bypass >80 gpm; 12–18\" straight before cell.","Installation",""],
    ["Sanitizer","IntelliChlor IC40","IC40","SCG","Power Center 120/240 input","1","","","15","","2\" unions","25","105","","As above.","As above.","Installation",""],
    ["Sanitizer","IntelliChlor IC60","IC60","SCG","Power Center 120/240 input","1","","","15","","2\" unions","25","105","","As above.","As above.","Installation",""],
    ["Sanitizer","iChlor 15","iChlor 15","SCG","PC100 power center","1","","","15","","2\" unions","20","65","","PC100 power center.","Flow switch interlock.","Installation",""],
    ["Sanitizer","iChlor 30","iChlor 30","SCG","PC100 power center","1","","","15","","2\" unions","20","70","","As above.","As above.","Installation",""],

    # -------- VALVES / ACTUATORS --------
    ["Valve Actuator","IntelliValve 24V","521485","Actuator","24 VAC","—","","","","","Fits 1.5–3\" diverter valves","","","","Typical draw ≤0.75A; 13-LED indicator.","3.75° increment stops.","Installation Guide",""],

    # -------- FILTERS --------
    ["Filter","Clean & Clear Plus 240","160301-family","Cartridge Filter","","","","","","","2\" unions","","100","","—","Stay under rating for pressure/cleanliness.","Specs",""],
    ["Filter","Clean & Clear Plus 320","160322-family","Cartridge Filter","","","","","","","2\" unions","","125","","—","Stay under rating for pressure/cleanliness.","Owner’s Manual",""],
    ["Filter","Clean & Clear Plus 420","160301 (EC)","Cartridge Filter","","","","","","","2\" unions","","150","","—","Stay under rating for pressure/cleanliness.","Specs",""],
    ["Filter","Clean & Clear Plus 520","160332 (EC)","Cartridge Filter","","","","","","","2\" unions","","175","","—","Stay under rating for pressure/cleanliness.","Owner’s Manual",""],
    ["Filter","FNS Plus 36 (DE)","varies","DE Filter","","","","","","","2\" unions","","72","","—","Clean pressure window.","Specs",""],
    ["Filter","FNS Plus 48 (DE)","varies","DE Filter","","","","","","","2\" unions","","96","","—","Clean pressure window.","Specs",""],
    ["Filter","FNS Plus 60 (DE)","varies","DE Filter","","","","","","","2\" unions","","120","","—","Clean pressure window.","Specs",""],
    ["Filter","Quad DE 60","varies","DE Filter","","","","","","","2\" unions","","120","","—","Clean pressure window.","Specs",""],
    ["Filter","Quad DE 80","varies","DE Filter","","","","","","","2\" unions","","160","","—","Clean pressure window.","Specs",""],
    ["Filter","Quad DE 100","varies","DE Filter","","","","","","","2\" unions","","200","","—","Clean pressure window.","Specs",""],

    # -------- UV / CHEMICAL / LIGHTS / AUTOMATION (electrical refs mostly) --------
    ["UV","BioShield UV (Residential)","varies","UV","120/240","1","","","","","","","","","GFCI/AFCI per AHJ; mount per manufacturer.","Hydraulic head-loss per model.","Install",""],
    ["Chemical Controller","IntelliChem Controller","varies","Chemical Controller","120/240","1","","","","","","","","","Per manual.","Flow cell/orp-ph plumbing.","Install",""],
    ["Automation","IntelliCenter i5P","varies","Automation Panel","120/240","1","","","","","24 VAC aux outputs","","","","Panel provides low-voltage loads.","RS-485 bus for devices.","Install",""],
    ["Automation","IntelliConnect (2-relay)","varies","Automation Panel","120","1","","","","","Two relays; Wi-Fi","","","","Check load sizing.","Use GFCI per device.","Install",""],
    ["Light","IntelliBrite 5G (pool)","varies","Pool Light","12 VAC","—","","","","","Niche-specific","","","","Transformer required.","Follow pool light bonding/boxes.","Install",""],
    ["Light","MicroBrite LED (1.5\")","varies","Nicheless Light","12 VAC","—","","","","","1.5\" wall fitting","","","","Transformer required.","Shallow nicheless rules.","Install",""],
]
spec_cols = ["Family","Model","SKU","Category","Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps",
             "Connection_Unions","Min_Flow_GPM","Max_Flow_GPM","BTU_Output","Electrical_Notes","Hydraulic_Notes",
             "Source_Section_Pages","Source_URL"]
specs_df = pd.DataFrame(spec_rows, columns=spec_cols)

# -----------------------------
# PartNumbers — Family+Model -> SKU (add more freely later)
# -----------------------------
part_df = pd.DataFrame([
    ["Pump","IntelliFlo3 VSF 3 HP","013010"],
    ["Pump","IntelliFlo3 VSF 1.5 HP","011075"],
    ["Pump","SuperFlo VS 1.5 HP (342001)","342001"],
    ["Heater","MasterTemp 400","(NG/LP varies)"],
    ["Heater","ETi 400 High Efficiency","461120-family"],
    ["Sanitizer","IntelliChlor IC40","IC40"],
    ["Sanitizer","IntelliChlor IC60","IC60"],
    ["Sanitizer","iChlor 30","iChlor30"],
    ["Valve Actuator","IntelliValve 24V","521485"],
    ["Filter","Clean & Clear Plus 420","160301 (EC)"],
    ["Filter","Clean & Clear Plus 520","160332 (EC)"],
], columns=["Family","Model","SKU"]).drop_duplicates(subset=["Family","Model"])
part_df["Notes"] = ""

# -----------------------------
# Lookups for validation
# -----------------------------
lookup_families   = sorted(specs_df["Family"].dropna().unique().tolist())
lookup_categories = sorted(specs_df["Category"].dropna().unique().tolist())
lookup_subcats    = ["Pumps","Heaters/Heat Pumps","Salt Chlorine Generators","Filters","Automation","Valves/Actuators","UV Systems","Electrical","Lights","Chemical Control"]
max_len = max(len(lookup_families), len(lookup_categories), len(lookup_subcats))
def pad(lst, n): return lst + [""]*(n-len(lst))
lookups_df = pd.DataFrame({
    "Category": pad(lookup_categories, max_len),
    "Subcategory": pad(lookup_subcats, max_len),
    "Product Family": pad(lookup_families, max_len)
})

# -----------------------------
# Flow + AZ defaults + helpers
# -----------------------------
flow_df = pd.DataFrame({
    "Component":["IntelliChlor SCG (all)","Clean & Clear Plus 240","Clean & Clear Plus 320","Clean & Clear Plus 420","Clean & Clear Plus 520","FNS Plus 60 (DE)","Quad DE 100"],
    "Min_GPM":[25,"","", "", "", "", ""],
    "Max_GPM":[105,100,125,150,175,120,200],
    "Design_Note":[
        "Bypass if system >80 gpm; 12–18\" straight before cell",
        "Do not exceed max flow",
        "Do not exceed max flow",
        "Do not exceed max flow",
        "Do not exceed max flow",
        "Do not exceed max flow",
        "Do not exceed max flow",
    ]
})

az_df = pd.DataFrame({
    "Parameter":[
        "Region","Construction Method","Design Turnover (hrs)",
        "Skimmer Flow per Unit (gpm)","Return Line Velocity Max (ft/s)","Suction Line Velocity Max (ft/s)",
        "Typical Suction Trunk Pipe","Typical Return Manifold Pipe","PVC Hazen-Williams C",
        "NEC GFCI requirement","Equipotential Bonding Grid","Freeze Protection Setpoint (°F)",
        "Summer Design Air Temp (°F)","UV/Sunlight Consideration"
    ],
    "Value":[
        "Southern Arizona (Phoenix/Tucson)","Shotcrete (Wet-mix)",
        6,30,8,6,'2.5" Sch40 PVC','2" Sch40 PVC',150,
        "All pool pump motors on 120–240V ≤60A require GFCI",
        "Bond steel rebar/copper grid; tie at ≥4 points",
        36,105,"High UV—size SCG generously; maintain CYA 30–50 ppm"
    ],
    "Notes":[
        "Hot/dry climate; high evaporation","Common for residential inground pools",
        "Turnover target to support clarity/chemistry control",
        "25–35 gpm typical by manufacturer",
        "≤8 ft/s to limit head loss/noise",
        "≤6 ft/s to limit suction head & entrainment risk",
        "Trunk from drains/skimmers to pad",
        "Return manifold and branches to inlets",
        "Smooth PVC typical value for Hazen-Williams",
        "NEC 680.21(C)",
        "NEC 680.26; local AHJ specifics",
        "AZ rarely freezes",
        "Design for extreme highs",
        "High UV increases chlorine demand"
    ]
})

pipe_table = pd.DataFrame({
    "Nominal_Pipe_in":[1.5,2.0,2.5,3.0],
    "ID_in":[1.61,2.067,2.469,3.068],
})
pipe_table["Area_ft2"] = np.pi*(pipe_table["ID_in"]/12/2)**2
pipe_table["VelCoeff (ft/s per gpm)"] = 0.321/(pipe_table["ID_in"]**2)
pipe_table["Note"] = "Velocity(ft/s) ≈ VelCoeff × GPM"

filters_df = pd.DataFrame({
    "Filter_Model":["Clean & Clear Plus 240","Clean & Clear Plus 320","Clean & Clear Plus 420","Clean & Clear Plus 520","FNS Plus 60 (DE)","Quad DE 100"],
    "Pentair_SKU":["1603xx","1603xx","160301 (EC)","160332 (EC)","varies","varies"],
    "Area_sqft":[240,320,420,520,60*2,100*2],  # DE grids: nominal plate conversion
    "Max_Flow_GPM":[100,125,150,175,120,200]
})

nec_df = pd.DataFrame({
    "Topic":["Pump GFCI (NEC 680.21(C))","Equipotential Bonding (NEC 680.26)","MasterTemp wiring note"],
    "Summary":[
        "All pool pump motors on 120–240 V, ≤60A must be Class A GFCI protected (receptacle or breaker).",
        "Equipotential bonding grid ties metallic parts, steel, and decking.",
        "Fireman’s switch with automation; operating draw ~2.5A @240 V; 15A circuit capacity."
    ]
})

# -----------------------------
# OUTPUT
# -----------------------------
out_path = "Omni_Pentair_AZ_Shotcrete_Master.xlsx"
wb = xlsxwriter.Workbook(out_path, {'nan_inf_to_errors': True})
fmt_header = wb.add_format({"bold": True, "bg_color": "#F2F2F2", "border":1})

# PartNumbers
ws_pn = wb.add_worksheet("PartNumbers")
for c,h in enumerate(part_df.columns): ws_pn.write(0,c,h,fmt_header)
for r,row in enumerate(part_df.itertuples(index=False), start=1):
    for c,val in enumerate(row): ws_pn.write(r,c,wrap(val))
pn_last = len(part_df)+1
wb.define_name("PN_Family", f"=PartNumbers!$A$2:$A${pn_last}")
wb.define_name("PN_Model",  f"=PartNumbers!$B$2:$B${pn_last}")
wb.define_name("PN_SKU",    f"=PartNumbers!$C$2:$C${pn_last}")

# Specs
ws_sp = wb.add_worksheet("Specs")
for c,h in enumerate(specs_df.columns): ws_sp.write(0,c,h,fmt_header)
for r,row in enumerate(specs_df.itertuples(index=False), start=1):
    for c,val in enumerate(row): ws_sp.write(r,c,wrap(val))
sp_last = len(specs_df)+1
for name, rng in {
    "SP_Family":"A","SP_Model":"B","SP_SKU":"C","SP_Category":"D","SP_Voltage":"E","SP_Phase":"F",
    "SP_A115":"G","SP_A230":"H","SP_Breaker":"I","SP_MCA":"J","SP_Unions":"K",
    "SP_MinGPM":"L","SP_MaxGPM":"M","SP_BTU":"N","SP_ElNotes":"O","SP_HyNotes":"P","SP_Source":"Q","SP_URL":"R"
}.items():
    wb.define_name(name, f"=Specs!${rng}$2:${rng}${sp_last}")

# Lookups
ws_lu = wb.add_worksheet("Lookups")
for c,h in enumerate(lookups_df.columns): ws_lu.write(0,c,h,fmt_header)
for r,row in enumerate(lookups_df.itertuples(index=False), start=1):
    for c,val in enumerate(row): ws_lu.write(r,c,wrap(val))
lu_last = len(lookups_df)+1
wb.define_name("LU_Category", f"=Lookups!$A$2:$A${lu_last}")
wb.define_name("LU_Subcategory", f"=Lookups!$B$2:$B${lu_last}")
wb.define_name("LU_ProductFamily", f"=Lookups!$C$2:$C${lu_last}")

# Components
components_cols = ["Category","Subcategory","Family","Model","SKU","Includes / Bundle","Short Description",
    "Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps",
    "Min_Flow_GPM","Max_Flow_GPM","BTU_Output","Electrical_Notes","Hydraulic_Notes",
    "Connection_Unions","Source Section / Pages","Source_URL"]
ws = wb.add_worksheet("Components")
for c,h in enumerate(components_cols): ws.write(0,c,h,fmt_header)
idx = {h:i for i,h in enumerate(components_cols)}
n_rows = 3000  # plenty of space

# Validations
ws.data_validation(1, idx["Category"],    n_rows, idx["Category"],    {"validate":"list","source":"=LU_Category"})
ws.data_validation(1, idx["Subcategory"], n_rows, idx["Subcategory"], {"validate":"list","source":"=LU_Subcategory"})
ws.data_validation(1, idx["Family"],      n_rows, idx["Family"],      {"validate":"list","source":"=LU_ProductFamily"})

# Hidden key col
key_col = len(components_cols)
ws.write(0, key_col, "Lookup Key (hidden)", fmt_header)
def col_letter(i): return chr(ord('A')+i)
key_letter = col_letter(key_col)

for r in range(1, n_rows+1):
    rw = r+1
    ws.write_formula(r, key_col, f"=TRIM($C{rw}&\"|\"&$D{rw})")
    ws.write_formula(r, idx["SKU"], f"=IFERROR(XLOOKUP(1,(PartNumbers!$A:$A=$C{rw})*(PartNumbers!$B:$B=$D{rw}),PartNumbers!$C:$C,\"\",0),\"\")")
    ws.write_formula(r, idx["Category"], f"=IFERROR(XLOOKUP(1,(SP_Family=$C{rw})*(SP_Model=$D{rw}),SP_Category,\"\",0),\"\")")
    for colname, name in [("Voltage_V","SP_Voltage"),("Phase","SP_Phase"),("Max_Amps_115","SP_A115"),
                          ("Max_Amps_230","SP_A230"),("Breaker_Amps","SP_Breaker"),("MCA_Amps","SP_MCA"),
                          ("Min_Flow_GPM","SP_MinGPM"),("Max_Flow_GPM","SP_MaxGPM"),("BTU_Output","SP_BTU"),
                          ("Electrical_Notes","SP_ElNotes"),("Hydraulic_Notes","SP_HyNotes"),
                          ("Connection_Unions","SP_Unions"),("Source Section / Pages","SP_Source"),
                          ("Source_URL","SP_URL")]:
        ws.write_formula(r, idx[colname], f"=IFERROR(XLOOKUP(1,(SP_Family=$C{rw})*(SP_Model=$D{rw}),{name},\"\",0),\"\")")

wrap_cols = ["Includes / Bundle","Short Description","Electrical_Notes","Hydraulic_Notes","Connection_Unions","Source Section / Pages","Source_URL"]
widths = {"Category":16,"Subcategory":20,"Family":24,"Model":32,"SKU":18,"Includes / Bundle":28,"Short Description":36,
          "Voltage_V":12,"Phase":8,"Max_Amps_115":12,"Max_Amps_230":12,"Breaker_Amps":12,"MCA_Amps":12,
          "Min_Flow_GPM":12,"Max_Flow_GPM":12,"BTU_Output":12,"Electrical_Notes":44,"Hydraulic_Notes":40,
          "Connection_Unions":22,"Source Section / Pages":20,"Source_URL":36}
for name, i in idx.items():
    ws.set_column(i, i, widths.get(name, 16), None if name not in wrap_cols else wb.add_format({"text_wrap": True}))
ws.freeze_panes(1,0)

# Simple helper/refs sheets
def simple(wsname, df, wraps=None):
    ws_ = wb.add_worksheet(wsname[:31])
    for c,h in enumerate(df.columns): ws_.write(0,c,h,fmt_header)
    for r,row in enumerate(df.itertuples(index=False), start=1):
        for c,val in enumerate(row): ws_.write(r,c,wrap(val))
    ws_.autofilter(0,0,len(df),len(df.columns)-1)
    if wraps:
        for col in wraps:
            if col in df.columns:
                i = list(df.columns).index(col)
                ws_.set_column(i,i,28, wb.add_format({"text_wrap": True}))

for name, df in [("Flow_Drivers", flow_df), ("AZ_Shotcrete_Defaults", az_df),
                 ("Hydraulics_Helper", pipe_table), ("Filters", filters_df), ("NEC680_Refs", nec_df)]:
    simple(name, df, wraps=["Design_Note","Notes","Summary"])

# Electrical_Reqs (subset of Specs)
elec_cols = ["Family","Category","Model","Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps","Electrical_Notes"]
simple("Electrical_Reqs", specs_df[elec_cols].copy(), wraps=["Electrical_Notes"])

# Design_Calc (kept from your original)
ws_calc = wb.add_worksheet("Design_Calc")
for c,h in enumerate(["Input_Label","Value"]): ws_calc.write(0,c,h,fmt_header)
calc = [
    ["Pool Volume (gal)", 20000],
    ["Turnover Target (hrs)", 6],
    ["Target Flow (GPM)","=ROUND(B1/B2,1)"],
    ["Selected Filter Model","Clean & Clear Plus 420"],
    ["Filter Max Flow (GPM)","=XLOOKUP(B4,Filters!A:A,Filters!D:D)"],
    ["Flow OK?","=IF(B3<=B5,\"YES\",\"NO\")"]
]
for r,(k,v) in enumerate(calc, start=1):
    ws_calc.write(r,0,k); ws_calc.write(r,1,v)

wb.close()
print(f"Created: {out_path}")
