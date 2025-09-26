ActiveCalculator Wiring – Spa Delta vs 7_6 and Dual-Pump Concurrency

A) SPA – Baseline Delta (key = 7_6)

Files:
- data/spa_size_elev_lookup.csv (absolute Low/Medium/High by Size_Elevation, e.g., 7_6)
- data/spa_delta_vs_7_6.csv (delta vs baseline 7_6)

UI:
- Field: Spa Size & Elevation (Single Choice). Options show "7 ft / +6 in" etc.; value = key like 7_6.
- Visibility: show if (IsSpaBase = 1) OR (IsPoolOnly = 1 AND SpaAdditionSelected = 1).

Hidden lookups:
- SpaSelLow/Med/High -> from spa_size_elev_lookup.csv by Size_Elevation
- SpaDeltaLow/Med/High -> from spa_delta_vs_7_6.csv by Size_Elevation

Flags (Value Lookup by Design OptionId):
- IsSpaBase = 1 for pool+spa and spa-only designs; else 0
- IsPoolOnly = 1 for pool-only designs; else 0

Formulas:
- SpaAdjLow  = IF(IsSpaBase=1, SpaDeltaLow,  IF(IsPoolOnly=1 AND SpaAdditionSelected=1, SpaSelLow,  0))
- SpaAdjMed  = IF(IsSpaBase=1, SpaDeltaMed,  IF(IsPoolOnly=1 AND SpaAdditionSelected=1, SpaSelMed,  0))
- SpaAdjHigh = IF(IsSpaBase=1, SpaDeltaHigh, IF(IsPoolOnly=1 AND SpaAdditionSelected=1, SpaSelHigh, 0))

Note: amenities.csv spa_addition is zero cost (toggle only) to avoid double counting.

B) Dual-Pump Concurrency (jets + feature GPM)

Assumptions (edit as needed):
- JetCount default = 8
- GpmPerJet = 10
- ConcurrencyLimit = 90 GPM
- Amenity GPMs from data/amenity_gpm.csv

Hidden vars:
- JetCount (Number)
- GpmPerJet (Number or constant)
- ConcurrencyLimit (Number or constant)
- AmenityGpmSum (Hidden sum across selected amenities)
- SpaActive = (IsSpaBase=1) OR (IsPoolOnly=1 AND SpaAdditionSelected=1)

Formulas:
- ConcurrencyGpm = IF(SpaActive, JetCount*GpmPerJet + AmenityGpmSum, 0)
- NeedsSecondPump = ConcurrencyGpm > ConcurrencyLimit

Costs to add (edit to match your costs):
- SecondPumpLow  = IF(NeedsSecondPump, 2500, 0)
- SecondPumpMed  = IF(NeedsSecondPump, 3000, 0)
- SecondPumpHigh = IF(NeedsSecondPump, 3500, 0)

Add these to the grand totals:
EstLow  = BaseLow + FinishLow + TileLow + CopingLow + DeckLow + CoverLow + AmenLow + SpaAdjLow  + SecondPumpLow
EstMed  = BaseMed + FinishMed + TileMed + CopingMed + DeckMed + CoverMed + AmenMed + SpaAdjMed  + SecondPumpMed
EstHigh = BaseHigh + FinishHigh + TileHigh + CopingHigh + DeckHigh + CoverHigh + AmenHigh + SpaAdjHigh + SecondPumpHigh

Sanity tests:
- Pool+spa with no high-flow features: 8*10 = 80 GPM -> no second pump.
- Add deck jets (4): +24 GPM -> 80+24=104 > 90 -> second pump triggers.
- Add water bowls (pair): +30 GPM -> 80+30=110 -> second pump triggers.
