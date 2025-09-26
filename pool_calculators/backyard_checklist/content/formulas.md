# ActiveCalculator Formulas

Maintain three running totals: EstLow, EstMed, EstHigh.

EstLow  = BaseLow + FinishLow + TileLow + CopingLow + DeckLow + CoverLow + AmenLow + SpaAdjLow
EstMed  = BaseMed + FinishMed + TileMed + CopingMed + DeckMed + CoverMed + AmenMed + SpaAdjMed
EstHigh = BaseHigh + FinishHigh + TileHigh + CopingHigh + DeckHigh + CoverHigh + AmenHigh + SpaAdjHigh

Notes:
- Ensure all lookup outputs default to 0 when not selected.
- If your Pool+Spa base assumes a specific spa (e.g., 7' @ +6"), compute SpaAdj* as delta vs that baseline.
