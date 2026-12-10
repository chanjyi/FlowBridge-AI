# Demo video and narration script

`demo/flowbridge_demo.mp4` — 2:59, 1440×900, H.264, burned-in captions. It is a real screen recording of the running app
(recording provenance reported by the existing scripts). ffprobe independently confirms duration 178.867 seconds, 1440×900 H.264 and **no audio track**. This is a pre-audit recording; it does not show the final build (next-best route comparison, worst-case cascade, held-route toggle, bundled font). The 16-slide deck was reviewed and updated on 10 Dec. Record a fresh demo with narration before submission. To regenerate after changes:

```bash
python -m streamlit run app.py                 # terminal 1
python demo/record_demo.py demo/build          # terminal 2 (needs: pip install playwright && playwright install chromium)
python demo/build_video.py demo/build demo/flowbridge_demo.mp4   # needs ffmpeg with libass
```

## Timeline and suggested voice-over (~150 words per minute)
| Time | Screen | Narration |
|---|---|---|
| 0:00 | Title card | "FlowBridge AI is an explainable cross-border payment intelligence prototype. Everything you'll see runs on synthetic data and a fictional network." |
| 0:05 | Overview live map | "Each moving dot is a simulated payment across twelve markets and four correspondent hubs." |
| 0:18 | KPIs, Sankey, explorer | "We can see volume, delay rates and which hubs carry each corridor." |
| 0:22 | Executive summary | "The executive view keeps published benchmark context separate from our synthetic results. The one-hour measures have different denominators and do not establish target attainment." |
| 0:41 | Route optimizer | "For Malaysia to Germany, FlowBridge ranks every eligible path by speed, fee and calibrated delay risk, with 80% prediction intervals — and compares the pick with the next-best route, not the worst." |
| 0:59 | Animated route | "The recommended route animates on the map." |
| 1:04 | Uncertainty / alternatives | "Overlapping intervals show where the ranking is uncertain, and each alternative gets a plain-language reason — plus a backup route sharing no intermediary." |
| 1:16 | Resilience lab | "A Monte Carlo simulator adds operating windows and queues: a Friday afternoon payment waits all weekend." |
| 1:33 | Cascade | "The most damaging single failure is Hong Kong: Singapore and London overload, and about half of all demand has no route." |
| 1:41 | Message intelligence | "Messages are checked against a pinned copy of the pacs.008 version 8 schema and business rules. A missing reference is blocked, classified, and its predicted delay shown." |
| 1:58 | Anomaly monitor | "We test extreme, contextual and temporal injected anomalies. Strong results on extremes do not generalise: the contextual tests are near chance." |
| 2:10 | Research | "Real World Bank corridor costs sit next to the simulation — never mixed into training." |
| 2:24 | Nexus what-if | "A conceptual Project Nexus link shows how 24/7 instant-payment interlinking could change speed — with assumptions in plain view." |
| 2:35 | Model evaluation | "Finally, the models are evaluated on a strictly later holdout, calibrated, and compared with XGBoost and LightGBM." |
| 2:50 | End card | "FlowBridge AI: explainable, transparent, and honest about what is simulated." |
