# Sources of egypt_debt_npl.csv

Replaces the column-mean fill of Egypt's public debt (46.61, all years) and NPL ratio
(8.24, all years) in Donnees_completes1.xlsx (BoA/Regression_Deprecated, copy in data/). Values copied by hand on 1 Nov 2026.

Public debt, % of GDP: IMF World Economic Outlook, GGXWDG_NGDP, DataMapper API
https://www.imf.org/external/datamapper/api/v2/GGXWDG_NGDP (country EGY).
Same source as the rest of the debt column (South Africa 2010: 31.19 in the file, 31.2 at the IMF).
For Egypt the IMF reports fiscal years (July-June): "2024" = FY2023/24.

NPL ratio, % of gross loans (loans overdue 90 days or more):
- 2010: Oxford Business Group, "Egypt 2012", banking chapter (13.6% at end-2010, 10.9% at end-2011).
- 2011-2015: World Bank Global Financial Development, GFDD.SI.02, via FRED series DDSI02EGA156NWDB
  https://fred.stlouisfed.org/series/DDSI02EGA156NWDB
- 2016-2025: Central Bank of Egypt quarterly financial soundness indicators, end-December value,
  as reported by Daily News Egypt (dailynewsegypt.com) for each year.
  2019: 4.2% in the CBE FSI report published April 2020; a later CBE release quotes 4.1%.
