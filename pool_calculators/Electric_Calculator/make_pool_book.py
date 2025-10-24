# make_pool_book.py
import pandas as pd, numpy as np, xlsxwriter

# -------- Seed rows (Specs + PartNumbers) --------
spec_rows = [
    ["Pump","IntelliFlo3 VSF 3 HP","013010 / 013028 (verify)","VS Pump","208–230","1","","12.4","20","","2.5\" x 3\" unions","","","","Per install guide: max current ~12.4–11.2A @208–230V; GFCI per NEC 680.21(C).","VSF maintains set flow within limits.","Electrical Specs",""],
    ["Pump","IntelliFlo3 VSF 1.5 HP","011075 / 011076 (verify)","VS Pump","115/208–230","1","12.0","6.4","20","","2.5\" x 3\" unions","","","","115V max ~12A; 208–230V ~6.4–5.9A; GFCI required.","VSF maintains set flow within limits.","Electrical Specs",""],
    ["Pump","SuperFlo VS 1.5 HP (342001)","342001 / EC-342001","VS Pump","115/208–230","1","13.2","12.0","20","","1.5\" int / 2\" ext unions","","","","Auto-senses 115/230V; ~13.2A@115V, ~11.5–12A@230V.","Use for pools up to ~1.5 HP demand.","Specs",""],
    ["Heater","MasterTemp 125","varies","Gas Heater","120/240","1","","","15","","2\" unions","20","","125000","~2.5A operating @240V; Fireman’s switch with automation.","Min flow must close pressure switch.","Electrical Connections (p.30)",""],
    ["Heater","MasterTemp 200","varies","Gas Heater","120/240","1","","","15","","2\" unions","20","","200000","As above.","As above.","Electrical Connections (p.30)",""],
    ["Heater","MasterTemp 250","varies","Gas Heater","120/240","1","","","15","","2\" unions","20","","250000","As above.","As above.","Electrical Connections (p.30)",""],
    ["Heater","MasterTemp 300","varies","Gas Heater","120/240","1","","","15","","2.5\" unions","30","","300000","As above.","As above.","Electrical Connections (p.30)",""],
    ["Heater","MasterTemp 400","varies","Gas Heater","120/240","1","","","15","","2.5\" unions","30","","400000","As above.","As above.","Electrical Connections (p.30)",""],
    ["Heater","ETi 400 High Efficiency","461120","Gas Heater (Condensing)","120/240 (selector plug)","1","","","15","","2.5\"/3\" PVC; Cat IV","","","399000","Selector: BLUE=120V, RED=240V; bonding required.","Condensate drain/neutralizer; Cat IV venting.","Electrical Connections",""],
    ["Heat Pump","UltraTemp (generic models)","varies","Heat Pump","208–230","1","","","","","2\" quick-connect","30","60","","See nameplate for MCA/MOP; RS-485 capable.","Parallel piping for multiple units.","Electrical Connections",""],
    ["Sanitizer","IntelliChlor IC20","IC20","SCG","Power Center 120/240 input","1","","","15","","2\" unions","25","105","","Flow switch required to produce chlorine.","Bypass >80 gpm; 12–18\" straight pipe before cell.","Installation",""],
    ["Sanitizer","IntelliChlor IC40","IC40","SCG","Power Center 120/240 input","1","","","15","","2\" unions","25","105","","As above.","As above.","Installation",""],
    ["Sanitizer","IntelliChlor IC60","IC60","SCG","Power Center 120/240 input","1","","","15","","2\" unions","25","105","","As above.","As above.","Installation",""],
    ["Valve Actuator","IntelliValve 24V","521485","Actuator","24 VAC","—","","","","","Fits 1.5–3\" diverter valves","","","","Typical draw ≤0.75A; 13-LED indicator.","3.75° increment stops.","Installation Guide",""],
    ["Filter","Clean & Clear Plus 420","160301 (EC)","Cartridge Filter","","","","","","","2\" unions","","150","","—","Stay under rating for pressure/cleanliness.","Specs",""],
    ["Filter","Clean & Clear Plus 520","160332 (EC)","Cartridge Filter","","","","","","","2\" unions","","175","","—","Stay under rating for pressure/cleanliness.","Owner’s Manual",""],
]
spec_cols = ["Family","Model","SKU","Category","Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps",
             "Connection_Unions","Min_Flow_GPM","Max_Flow_GPM","BTU_Output","Electrical_Notes","Hydraulic_Notes",
             "Source_Section_Pages","Source_URL"]
specs_df = pd.DataFrame(spec_rows, columns=spec_cols)

part_df = specs_df[["Family","Model","SKU"]].copy()
part_df["Notes"] = ""
part_df = part_df.drop_duplicates(subset=["Family","Model"])

lookup_families = sorted(specs_df["Family"].dropna().unique().tolist())
lookup_categories = sorted(specs_df["Category"].dropna().unique().tolist())
lookup_subcats = ["Pumps","Heaters/Heat Pumps","Salt Chlorine Generators","Filters","Automation","Valves/Actuators","UV Systems","Electrical"]
max_len = max(len(lookup_families), len(lookup_categories), len(lookup_subcats))
pad = lambda lst, n: lst + [""]*(n-len(lst))
lookups_df = pd.DataFrame({
    "Category": pad(lookup_categories, max_len),
    "Subcategory": pad(lookup_subcats, max_len),
    "Product Family": pad(lookup_families, max_len)
})

flow_df = pd.DataFrame({
    "Component":["IntelliChlor SCG (all)","Clean & Clear Plus 420","Clean & Clear Plus 520"],
    "Min_GPM":[25,"",""],
    "Max_GPM":[105,150,175],
    "Design_Note":[
        "Bypass if system >80 gpm; 12–18\" straight before cell",
        "Do not exceed max flow",
        "Do not exceed max flow"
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
        "All pump motors on 120–240V ≤60A require GFCI",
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
    "Filter_Model":["Clean & Clear Plus 420","Clean & Clear Plus 520"],
    "Pentair_SKU":["160301 (EC)","160332 (EC)"],
    "Area_sqft":[420,520],
    "Max_Flow_GPM":[150,175]
})

nec_df = pd.DataFrame({
    "Topic":["Pump GFCI (NEC 680.21(C))","Equipotential Bonding (NEC 680.26)","MasterTemp wiring note"],
    "Summary":[
        "All pool pump motors on 120–240 V, ≤60A must be Class A GFCI protected (receptacle or breaker).",
        "Equipotential bonding grid ties metallic parts, steel, and decking.",
        "Fireman’s switch with automation; operating draw ~2.5A @240 V; 15A circuit capacity."
    ]
})

# -------- Build Excel with formulas --------
out_path = "Omni_Pentair_AZ_Shotcrete_Master.xlsx"
wb = xlsxwriter.Workbook(out_path, {'nan_inf_to_errors': True})
fmt_header = wb.add_format({"bold": True, "bg_color": "#F2F2F2", "border":1})
fmt_wrap = wb.add_format({"text_wrap": True})

# PartNumbers
ws_pn = wb.add_worksheet("PartNumbers")
for c,h in enumerate(part_df.columns): ws_pn.write(0,c,h,fmt_header)
for r,row in enumerate(part_df.itertuples(index=False), start=1):
    for c,val in enumerate(row): ws_pn.write(r,c,"" if pd.isna(val) else val)
pn_last = len(part_df)+1
wb.define_name("PN_Family", f"=PartNumbers!$A$2:$A${pn_last}")
wb.define_name("PN_Model",  f"=PartNumbers!$B$2:$B${pn_last}")
wb.define_name("PN_SKU",    f"=PartNumbers!$C$2:$C${pn_last}")

# Specs
ws_sp = wb.add_worksheet("Specs")
for c,h in enumerate(specs_df.columns): ws_sp.write(0,c,h,fmt_header)
for r,row in enumerate(specs_df.itertuples(index=False), start=1):
    for c,val in enumerate(row): ws_sp.write(r,c,"" if pd.isna(val) else val)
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
    for c,val in enumerate(row): ws_lu.write(r,c,"" if pd.isna(val) else val)
lu_last = len(lookups_df)+1
wb.define_name("LU_Category", f"=Lookups!$A$2:$A${lu_last}")
wb.define_name("LU_Subcategory", f"=Lookups!$B$2:$B${lu_last}")
wb.define_name("LU_ProductFamily", f"=Lookups!$C$2:$C${lu_last}")

# Components (with XLOOKUP formulas)
components_cols = ["Category","Subcategory","Family","Model","SKU","Includes / Bundle","Short Description",
    "Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps",
    "Min_Flow_GPM","Max_Flow_GPM","BTU_Output","Electrical_Notes","Hydraulic_Notes",
    "Connection_Unions","Source Section / Pages","Source_URL"]
ws = wb.add_worksheet("Components")
for c,h in enumerate(components_cols): ws.write(0,c,h,fmt_header)
idx = {h:i for i,h in enumerate(components_cols)}
n_rows = 1500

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
widths = {"Category":16,"Subcategory":20,"Family":20,"Model":28,"SKU":16,"Includes / Bundle":28,"Short Description":32,
          "Voltage_V":12,"Phase":8,"Max_Amps_115":12,"Max_Amps_230":12,"Breaker_Amps":12,"MCA_Amps":12,
          "Min_Flow_GPM":12,"Max_Flow_GPM":12,"BTU_Output":12,"Electrical_Notes":40,"Hydraulic_Notes":36,
          "Connection_Unions":22,"Source Section / Pages":18,"Source_URL":36}
for name, i in idx.items():
    ws.set_column(i, i, widths.get(name, 16), None if name not in wrap_cols else wb.add_format({"text_wrap": True}))
ws.freeze_panes(1,0)

# Helper/refs sheets
def simple(wsname, df):
    ws_ = wb.add_worksheet(wsname[:31])
    for c,h in enumerate(df.columns): ws_.write(0,c,h,fmt_header)
    for r,row in enumerate(df.itertuples(index=False), start=1):
        for c,val in enumerate(row): ws_.write(r,c,"" if pd.isna(val) else val)
    ws_.autofilter(0,0,len(df),len(df.columns)-1)

for name, df in [("Flow_Drivers", flow_df), ("AZ_Shotcrete_Defaults", az_df),
                 ("Hydraulics_Helper", pipe_table), ("Filters", filters_df), ("NEC680_Refs", nec_df)]:
    simple(name, df)

elec_cols = ["Family","Category","Model","Voltage_V","Phase","Max_Amps_115","Max_Amps_230","Breaker_Amps","MCA_Amps","Electrical_Notes"]
simple("Electrical_Reqs", specs_df[elec_cols].copy())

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
