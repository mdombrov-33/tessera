# Analytical visualization vocabulary

> Target specification. This describes intended behavior, not currently shipped functionality.

Signature visualizations and evidence-linked drilldown.

## Signature visual vocabulary with conventional foundations

Combine established charting techniques with purpose-built functional evaluation visualizations: Tessera Matrix (tiles represent individual assessed units or clearly labeled aggregates at scale), execution waterfall (timing, hierarchy and linked span evidence), regression flow (paired verdict transitions), quality envelope (point estimates, uncertainty and acceptance thresholds). Include evidence maps where useful. Every visualization should expose its measurement unit, legend, denominators, missing/unavailable states and a path back to accessible supporting observations. Tiles select evaluation evidence; transitions filter affected cases; spans synchronize inspectors; time windows and chart selections support drill-down and cohort creation. Do not confuse execution status with evaluation verdict, encode unsupported causal links or present decorative graphics as measurements. Use conventional plotting libraries for standard charts and focused custom SVG/canvas implementations where differentiation is useful; choose rendering/virtualization and keyboard/screen-reader alternatives according to actual scale. No bespoke general-purpose charting framework. Signature visuals must remain interpretable in all themes and without color alone.
