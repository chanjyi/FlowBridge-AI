# Research notes — the problem FlowBridge AI models, and the evidence behind it

*Compiled 9 Dec 2026. Paraphrased summaries with links; read the originals before quoting. Figures labelled "real" are published
aggregates; everything produced by FlowBridge itself is synthetic.*

## 1. Why cross-border payments are slow, costly and opaque
- The G20 Roadmap for Enhancing Cross-border Payments (coordinated by the FSB since 2020) targets four frictions: **cost, speed,
  transparency and access**. In 2021 the G20 endorsed quantitative targets, mostly due **end-2027** (remittance costs by end-2030):
  retail payments averaging no more than 1% with no corridor above 3%; remittances averaging no more than 3% with no corridor above 5%;
  75% of payments credited within one hour and the rest within one business day; full cost/speed disclosure.
  Sources: [BIS Bulletin 119](https://www.bis.org/publ/bisbull119.pdf) (target table), [FSB roadmap page](https://www.fsb.org/work-of-the-fsb/financial-innovation-and-structural-change/cross-border-payments/).
- **Progress is slow.** The FSB's October 2025 report judged that satisfactory global improvement by 2027 is unlikely, with gains mainly
  in wholesale speed ([FSB, Oct 2025](https://www.fsb.org/2025/10/fsb-calls-for-enhanced-policy-implementation-to-achieve-tangible-improvements-in-cross-border-payments/)).
  Its November 2026 update again described progress as gradual and uneven ([FSB, Nov 2026](https://www.fsb.org/2026/11/further-work-by-jurisdictional-authorities-and-private-sector-necessary-to-enhance-cross-border-payments/)).
- **2026 KPIs (real)**, as summarised by FXC Intelligence, which supplies data to the FSB: average retail cost 2.7% (P2P), 1.9% (P2B), 1.5% (B2B);
  32.9% reported within one hour (service-based KPI, not a transaction-weighted share) and 59.8% within one business day; 67.5% of services disclose cost and speed
  ([FXC Intelligence, 2026](https://www.fxcintel.com/research/reports/ct-retail-payments-g20-cross-border-roadmap-2026)).

## 2. Remittance costs in FlowBridge's corridors (real data, Phase 5)
- **World Bank Remittance Prices Worldwide (RPW)** tracks the total cost (fee + exchange-rate margin) of sending USD 200 and USD 500
  across 367 corridors; licensed CC BY 4.0. Attribution: *The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org*.
- FlowBridge stores the Q3 2025 averages for the **29 corridors** whose two countries are both among its 12 markets
  (`data/benchmarks/rpw_corridors_2025q3.csv`). Mean 5.55%, median 4.59%, range 1.91% (UK → India) to 12.88% (Japan → Philippines);
  90% of these corridors exceed 3% and 41% exceed 5%. The RPW global average shown on the site (last updated Aug 2025) is 6.36%.
- **Interpretation limits:** remittances are small person-to-person transfers through money-transfer operators and banks; FlowBridge
  simulates bank correspondent chains without FX. The app therefore shows the two side by side without interpreting the fee difference as measured savings.

## 3. Instant-payment interlinking in ASEAN and Project Nexus
- Domestic fast payment systems now exist in all FlowBridge markets (e.g. UPI, PayNow/FAST, DuitNow, PromptPay, BI-FAST, InstaPay,
  FPS, Faster Payments, SEPA Instant/TIPS, FedNow/RTP, NPP, Zengin) — table with sources in `data/benchmarks/payment_infrastructure.csv`.
- **ASEAN Regional Payment Connectivity:** five central banks (Indonesia, Malaysia, Philippines, Singapore, Thailand) signed an MoU in
  November 2022 ([BNM release](https://www.bnm.gov.my/en/-/nxs-pr)). By December 2025 ASEAN had 29 QR and person-to-person instant-payment
  linkages ([Fintech News SG](https://fintechnews.sg/129690/payments/asean-qr-payments/)); cross-border QR payments reached 36.2 million
  transactions worth US$716.4 million in 2025 ([IBS Intelligence](https://ibsintelligence.com/ibsi-news/cross-border-qr-payments-hit-716-4m-in-asean/)).
  Singapore–Thailand (PayNow–PromptPay, April 2021) was the region's first cross-border fund-transfer link (IMF Selected Issues Paper 2026/013).
- **Project Nexus** (BIS Innovation Hub) standardises how domestic instant payment systems connect, so each country builds one link to a
  shared network instead of many bilateral links; the BIS describes end-to-end payments in about 60 seconds in most cases
  ([BIS project page](https://www.bis.org/project/nexus)). Timeline:
  prototype linking Eurosystem TIPS, Malaysia and Singapore ([MAS 2023](https://www.mas.gov.sg/news/media-releases/2023/project-nexus-prototype-links-payment-systems));
  blueprint completed and India joins the live-implementation phase (July 2024, [BIS](https://www.bis.org/press/p240701.htm));
  Nexus Global Payments incorporated in Singapore by the central banks of India, Malaysia, the Philippines, Singapore and Thailand
  ([Bank of Thailand, Apr 2025](https://www.bot.or.th/en/news-and-media/news/news-20250403.html));
  Bank Indonesia joins as full member ([BI, Feb 2026](https://www.bi.go.id/en/publikasi/ruang-media/news-release/Pages/sp_282426.aspx));
  PayNet–NETS joint venture appointed technical operator with go-live targeted for 2027 ([Nexus Global Payments, Feb 2026](https://nexusglobalpayments.org/nexus-global-payments-appoints-technical-operator/)).
  The primary announcement gives a 2027 go-live target. This audit did not verify any live operation; the app uses only a conceptual overlay.

## 4. How FlowBridge uses this research
| Research finding | FlowBridge feature | Real or simulated |
|---|---|---|
| G20 targets & 2026 KPIs | Research → G20 targets; Executive summary KPI cards | Targets/KPIs real; simulated analogues labelled |
| Corridor costs (RPW) | Research → Corridor costs dumbbell chart vs simulated fee | Real aggregates (CC BY 4.0) |
| Operating hours and cut-offs cause delay | Settlement windows in Monte Carlo and Route optimizer | Simulated, fictional windows |
| Correspondent concentration and fragility | Route-aware centrality, cascade model | Simulated |
| ISO 20022 data quality | pacs.008.001.08 schema + business rules, delay impact | Real schema, fictional messages |
| IPS interlinking (Nexus) | Nexus what-if (24/7 IPS hops via a symbolic gateway) | Conceptual, illustrative assumptions |

## 5. What this research does *not* support
- No claim that FlowBridge's predicted durations or fees match any real corridor or institution.
- No claim about Nexus's actual fees, limits, FX arrangements or performance; the what-if only shows the mechanical effect of 24/7 instant hops.
- No calibration of the simulator to the real benchmarks (that would need licensed transaction-level data).

## Audit scope
See the independent-verification section in `data/benchmarks/SOURCES.md`: two of 29 corridor pages were spot-checked; the whole dataset was not independently re-collected. G20 chart markers with mismatched definitions are omitted. Historical secondary-source ASEAN statistics remain background context, not independently verified primary evidence in this audit.
