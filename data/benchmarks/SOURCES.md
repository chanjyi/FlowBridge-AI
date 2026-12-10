# Phase 5 benchmark data — provenance and licences

These files hold **real, aggregate, publicly published** figures. They are kept separate from FlowBridge's
synthetic data and are never used to train the models. They are shown side by side with simulated values, labelled.

## rpw_corridors_2025q3.csv
- **Source:** The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org (attribution wording required by the data terms).
- **Licence:** Creative Commons Attribution 4.0 (World Bank Data Catalog entry "Remittance Prices Worldwide"). The World Bank does not endorse this project.
- **What it is:** corridor-level *simple average total cost* (fee + exchange-rate margin) across the remittance service providers surveyed, for sending the local-currency equivalent of USD 200 and USD 500, Q3 2025 collection round (data collected Jul–Sep 2025).
- **How it was collected:** read from the public corridor pages on 9 Dec 2026 (one page per corridor; URL in each row). Only corridors where both countries are among FlowBridge's 12 markets are included (29 of the site's corridors). India and Hong Kong do not appear as sending countries for these pairs.
- **Caveats:** remittances (person-to-person, often small value) are not the same as bank-to-bank correspondent payments; averages are unweighted across providers; costs are sender-side only (receivers may pay more).

## g20_targets.csv
- **Targets:** FSB (2021) G20 targets for enhancing cross-border payments, as tabulated in BIS Bulletin No. 119 (https://www.bis.org/publ/bisbull119.pdf). Most targets are due end-2027; remittance cost targets end-2030.
- **Latest KPIs:** FSB 2026 KPI figures (report of Nov 2026) as summarised by FXC Intelligence, which provides data to the FSB (https://www.fxcintel.com/research/reports/ct-retail-payments-g20-cross-border-roadmap-2026); RPW global average from the RPW home page (last updated 18 Aug 2025).

## payment_infrastructure.csv
- Domestic fast payment systems and Project Nexus status, compiled from the cited public sources (central bank releases, BIS, IMF, industry reports) as of Dec 2026. Rows marked "verify" rely on a secondary source for the launch year.
- Nexus status: Nexus Global Payments (NGP) was incorporated in Singapore in 2025 by the central banks of India, Malaysia, the Philippines, Singapore and Thailand; Bank Indonesia joined as a full member in Feb 2026; a PayNet–NETS joint venture was appointed technical operator in Feb 2026 with go-live targeted for 2027. The primary announcement gives a 2027 target; live operation was not independently verified in this audit.

## Independent verification scope (9 December 2026)
The original collection statement above is historical provenance. This audit rechecked two corridor source pages, not all 29: [Singapore → Malaysia](https://remittanceprices.worldbank.org/corridor/Singapore/Malaysia) Q3 2025 USD 200 = 4.59%, USD 500 = 3.17%; [Japan → Philippines](https://remittanceprices.worldbank.org/corridor/Japan/Philippines) = 12.88%, 6.53%. CSV integrity and aggregate calculations were tested. Do not describe every row as independently reverified.

Primary corroboration: [FSB 2021 targets](https://www.fsb.org/2021/10/targets-for-addressing-the-four-challenges-of-cross-border-payments-final-report/), [FSB 2026 consolidated progress](https://www.fsb.org/2026/11/g20-roadmap-for-enhancing-cross-border-payments-consolidated-progress-report-for-2026/), [NGP technical operator announcement](https://nexusglobalpayments.org/nexus-global-payments-appoints-technical-operator/), [NGP Indonesia membership](https://nexusglobalpayments.org/nexus-global-payments-appoints-first-board-chair-and-expands-network-with-the-addition-of-indonesia/), [Bank Indonesia](https://www.bi.go.id/en/publikasi/ruang-media/news-release/Pages/sp_282426.aspx).

The NGP announcement states a 2027 go-live target; this is a plan, not verified live operation or guaranteed delivery. Retail one-hour service KPIs and synthetic transaction shares have different denominators. Remittance costs include FX margin; simulated fee does not. Twenty-four elapsed hours is not one business day, and displaying predictions does not establish transparency-target attainment.

## Final QA verification (10 December 2026)

* **All 29 corridors** were re-read from their World Bank corridor pages: average total cost for USD 200 and USD 500 and the data-collection dates match the CSV for 29/29 rows (evidence: `docs/final_qa_evidence.json`, `rpw_live_check`). Mean 5.55%, 89.7% above 3%, 41.4% above 5%.
* RPW home page: global average 6.36%, last updated 18 Aug 2025.
* FSB 2026 KPIs (report published 16 Nov 2026, via FXC Intelligence): within one hour 32.9%, within one business day 59.8%, P2P / P2B / B2B cost 2.7% / 1.9% / 1.5%, services disclosing cost and speed 67.5%. FSB 2021 targets confirmed (FSB targets page, BIS Bulletin 119).
* Nexus: NGP established 2025 by the central banks of IN, MY, PH, SG, TH; Bank Indonesia full member 2 Feb 2026; PayNet–NETS joint venture appointed technical operator 9 Feb 2026 with go-live targeted for 2027.
* Fast-payment launch years marked "verify" still rely on secondary sources.
* Bundled UI font: Inter variable (latin), `@fontsource-variable/inter` 5.3.1, SIL Open Font Licence 1.1 (`static/fonts/Inter-OFL-1.1.txt`).
