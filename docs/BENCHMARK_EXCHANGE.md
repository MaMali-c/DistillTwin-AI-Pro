# Traceable benchmark exchange — CSV and Excel

Download `/api/validation/benchmarks/template.csv`. It contains explicit design
assumptions but BLANK scientific outputs. A blank template intentionally fails import.
No HYSYS dataset or licensed access is shipped. HYSYS comparison remains:
**NOT PERFORMED — REFERENCE DATA UNAVAILABLE**.

One file represents one case. Use the exact11headers and20stage rows:
source_json, configuration_json, results_json, units_json, stage, temperature,
pressure, x_benzene, y_benzene, liquid_flow, vapor_flow.
First row must contain four JSON metadata objects; later rows leave them blank or
repeat identical objects. A different case in later rows is rejected. Excel uses the
first worksheet (`xl/worksheets/sheet1.xml`), with the same headers/cells.

`source_json`: case_id, simulator, version, provenance (traceable export/document),
property_method, converged boolean; defaults explicitly declare benzene,toluene,
tray1top–20bottom, total saturated condenser, equilibrium kettle. Supply
caloric_model and enthalpy_reference. Configuration must exactly match the current
SolveRequest and is ALWAYS SI, independent of output units. For identical model
comparison the source must explicitly attest property_method=ideal-raoult-column-v2,
caloric_model=pressure-independent-cp-latent-v1,
enthalpy_reference="hL_i(298.15 K)=0 kJ/kmol". Do not falsely label an ordinary HYSYS
Peng–Robinson/NRTL/property package as this model: mismatches are INCONCLUSIVE and
comparison is refused. Stage pressures must match the prescribed profile within
1e-6kPa. Stage numbering/configuration are strict, not silently remapped.

`results_json`: distillate_benzene, bottoms_benzene, distillate_kmol_h,
bottoms_kmol_h, reboiler_kW (>0), condenser_kW (<0). Despite canonical field names,
output numerical values are interpreted using `units_json`; normalization occurs
before comparison. Fractions are mol/mol. `units_json` has temperature, pressure,
flow,duty: K or C; kPa/bar/Pa; kmol/h or mol/s; kW/MW/W.
Do NOT independently fix duty alongside R,D in configuration.

Experimental import uses kind=experimental, measurement_method,
uncertainty_description and optional calibration_notes. Unknown uncertainty must
be identified explicitly. This release supports a steady20stage case, not arbitrary
pilot-plant time-series ingestion. Error statistics are available, but no statistical
interval or VALIDATED status is assigned automatically. Simulator comparison is
never described as experimental validation.

Maximum upload2MB, expanded workbook10MB,100ZIPentries. No workbook extraction,
macros, scripts or formula evaluation. Formula cells, XML DTD/entity declarations,
nonfinite numbers, malformed row counts, duplicate stages and unknown units are
rejected. Uploads use JSON `{format,content_base64}`. Data remain in bounded in-memory
study results; no submitted filename becomes a filesystem path.

Error metrics: MAE,RMSE,max absolute error, and mean absolute relative error only
where |reference|>1e-8 in the corresponding canonical unit; excluded count reported.
These are agreement statistics, not acceptance thresholds. BENCHMARKED indicates
comparison of a user-declared independent simulator; provenance authenticity is not
automatically verified. Synthetic/self-generated fixtures are test data only and
remain INCONCLUSIVE. The project provides no synthetic HYSYS-like outputs.
