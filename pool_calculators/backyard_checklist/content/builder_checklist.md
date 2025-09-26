# ActiveCalculator – Builder Checklist (4‑Step Omni Flow)

Pages:
1) Design Type
2) Features & Upgrades
3) Add‑Ons
4) Summary

## Page 1 – Design Type (Single Choice, Image)
Field: "Design Type" – options from data\design_types.csv
- Upload images from \images
- Create 3 Value Lookups (key: OptionId) → BaseLow, BaseMed, BaseHigh

## Page 2 – Features & Upgrades
Three Single Choice (Image) fields:
- "Interior Finish"  → data\interior_finish.csv → FinishLow/Med/High
- "Waterline Tile"   → data\tile.csv            → TileLow/Med/High
- "Coping"           → data\coping.csv          → CopingLow/Med/High

Spa Options (conditional):
- Dropdown "Spa Size": 6,7,8
- Dropdown "Spa Elevation": 0,6,18
- Value Lookup file: data\spa_size_elev_lookup.csv (key: Size_Elevation e.g., 7_6)
- If Pool+Spa base assumes 7' @ +6", set SpaAdj* = Spa*Selected - Spa*Baseline

Visibility: show Spa Size/Elevation if (Design contains "Spa") OR (Amenities includes "Spa Addition").

## Page 3 – Add‑Ons
- "Deck / Hardscape" (Single Choice, Image) → deck_options.csv → DeckLow/Med/High
- "Pool Cover"       (Single Choice, Image) → cover_options.csv → CoverLow/Med/High
- "Amenities"        (Multiple Choice, Image) → amenities.csv   → sum to AmenLow/Med/High
  - Hide "Spa Addition" when a Spa is already included in Design Type.
  - Otherwise show it.

## Page 4 – Summary (Formulas)
EstLow  = BaseLow + FinishLow + TileLow + CopingLow + DeckLow + CoverLow + AmenLow + SpaAdjLow
EstMed  = BaseMed + FinishMed + TileMed + CopingMed + DeckMed + CoverMed + AmenMed + SpaAdjMed
EstHigh = BaseHigh + FinishHigh + TileHigh + CopingHigh + DeckHigh + CoverHigh + AmenHigh + SpaAdjHigh

Display: "**Estimated Cost:** $@EstLow – $@EstMed – $@EstHigh"
List selections and paste copy from content\summary.md.
---
Added: Spa Delta vs 7_6 (baseline)
- Spa field uses Size_Elevation keys like 7_6.
- Lookups: SpaSel* from spa_size_elev_lookup.csv; SpaDelta* from spa_delta_vs_7_6.csv.
- Flags: IsSpaBase, IsPoolOnly (mapped by Design OptionId).
- Formula: SpaAdj* = IF(IsSpaBase, SpaDelta*, IF(IsPoolOnly AND SpaAdditionSelected, SpaSel*, 0)).
- amenities.csv spa_addition is zero cost (toggle only) to avoid double counting.

Added: Dual-Pump Concurrency
- Hidden numbers: JetCount=8, GpmPerJet=10, ConcurrencyLimit=90.
- AmenityGpmSum from data/amenity_gpm.csv.
- SpaActive = (IsSpaBase=1) OR (IsPoolOnly=1 AND SpaAdditionSelected=1).
- ConcurrencyGpm = IF(SpaActive, JetCount*GpmPerJet + AmenityGpmSum, 0).
- NeedsSecondPump = ConcurrencyGpm > ConcurrencyLimit.
- Add SecondPumpLow/Med/High to EstLow/Med/High on Summary page.
