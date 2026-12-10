"""Template-based investigation briefs (no external AI API). Facts and generated wording are kept separate.

Every value in 'Computed facts' comes from FlowBridge calculations on synthetic data. The 'Generated narrative'
is assembled by deterministic templates from those facts and has not been reviewed by a person.
"""
from datetime import datetime, timezone

DISCLAIMER = ('Simulated data only. This brief is produced by deterministic templates from computed values. '
              'It is not a fraud, AML, sanctions or compliance determination and must not be used about real people or payments.')


def md_cell(value):
    """Make text safe inside a Markdown table cell: one line, and no live links, HTML or table breaks.

    Needed because some values (message identifiers, currency attributes, parser messages) come from
    user-supplied XML.
    """
    s = ' '.join(str(value).split())
    for ch in '\\`*_[]<>|!':
        s = s.replace(ch, '\\' + ch)
    return s


def _table(rows):
    lines = ['| Item | Value |', '|---|---|']
    lines += [f'| {md_cell(k)} | {md_cell(v)} |' for k, v in rows]
    return '\n'.join(lines)


def _header(title):
    return (f'# FlowBridge AI — {title} (SIMULATED)\n\n'
            f'Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · data origin: synthetic · generator: FlowBridge templates v1\n\n'
            f'> {DISCLAIMER}\n')


def transaction_brief(tx, score, drivers, expected, method):
    """tx: transaction row (dict-like); score: dict(anomaly_score, train_percentile, flagged);
    drivers: [(text, robust z)]; expected: dict(predicted_minutes, predicted_fee_myr, delay_probability)."""
    dur_gap = tx['duration_minutes'] - expected['predicted_minutes']
    fee_gap = tx['fee_myr'] - expected['predicted_fee_myr']
    facts = [('Transaction', tx['transaction_id']), ('Corridor', f"{tx['source']} → {tx['destination']}"),
             ('Fictional route', tx['route'].replace(' > ', ' → ')), ('Initiated (UTC)', str(tx['timestamp_utc'])[:16]),
             ('Amount', f"RM {tx['amount_myr']:,.2f} (MYR equivalent)"), ('Message condition', tx['message_issue']),
             ('Observed duration / model expectation', f"{tx['duration_minutes']:.0f} min / {expected['predicted_minutes']:.0f} min ({dur_gap:+.0f})"),
             ('Observed fee / model expectation', f"RM {tx['fee_myr']:.2f} / RM {expected['predicted_fee_myr']:.2f} ({fee_gap:+.2f})"),
             ('Model delay probability (pre-initiation)', f"{expected['delay_probability']:.0%}"),
             ('Anomaly method', method), ('Anomaly score percentile vs training', f"{score['train_percentile']:.1%}"),
             ('Flagged at configured rate', 'Yes' if score['flagged'] else 'No')]
    if tx.get('injected'): facts.append(('Ground truth (injected test anomaly)', tx['injected']))
    narrative = []
    top = drivers[0] if drivers else None
    if score['flagged']:
        narrative.append(f"This simulated transfer is more unusual than {score['train_percentile']:.1%} of training-window transfers.")
    else:
        narrative.append('This simulated transfer is within the configured flagging rate and is not prioritised for review.')
    if top: narrative.append(f"The strongest signal is **{top[0]}** ({top[1]:.1f} IQRs from the training median).")
    if dur_gap > 120: narrative.append(f'It took {dur_gap:.0f} minutes longer than the model expected, consistent with a stalled or exception-handled payment.')
    if fee_gap > 10: narrative.append(f'The fee exceeds the model expectation by RM {fee_gap:.2f}, which could indicate an unexpected deduction along the chain.')
    if tx['amount_myr'] > 250_000: narrative.append('The amount is above every amount seen by the generator, so model expectations are extrapolations.')
    checks = ['Compare the fee breakdown per hop with the fictional tariff for each link.',
              'Check whether the route had an outage or high-load period at the initiation time (Scenario / Resilience lab).',
              'Review the message for repair history (Message intelligence).',
              'Confirm whether similar transfers on this corridor were also flagged (cluster vs. one-off).']
    return '\n'.join([_header('Transaction investigation brief'), '## 1. Computed facts', _table(facts),
                      '\n## 2. Generated narrative (template-based, not verified)', ' '.join(narrative),
                      '\n## 3. Suggested next checks', *[f'- {c}' for c in checks],
                      '\n## 4. Limitations', '- Synthetic data; anomaly thresholds are illustrative.',
                      '- Robust z-scores describe distance from typical values, not intent or wrongdoing.', ''])


def message_brief(analysis, impact=None):
    """analysis: output of messages.analyse_message; impact: optional dict(source, destination, base_minutes, issue_minutes, issue)."""
    f = analysis['findings']
    facts = [('Message version checked', analysis['schema_version']), ('Schema layer', analysis['schema_status']),
             ('Schema valid', {True: 'Yes', False: 'No', None: 'Not run'}[analysis['schema_valid']]),
             ('Overall status', analysis['status']), ('Findings', len(f)),
             ('Blocking findings', int((f.severity == 'Blocking').sum()) if len(f) else 0)]
    for k, v in analysis['facts'].items(): facts.append((f'Extracted {k}', v))
    if impact:
        if 'illustrative_amount_myr' in impact:
            facts.append(('Separate delay illustration amount',f"RM {impact['illustrative_amount_myr']:,.2f}; no XML currency conversion"))
        facts.append(('Predicted duration, clean message', f"{impact['base_minutes']:.0f} min ({impact['source']} → {impact['destination']})"))
        facts.append((f"Predicted duration, as '{impact['issue']}'", f"{impact['issue_minutes']:.0f} min ({impact['issue_minutes'] - impact['base_minutes']:+.0f})"))
    rows = ['| Layer | Category | Severity | Indicative code | Finding |', '|---|---|---|---|---|']
    rows += [f"| {r.layer} | {r.category} | {r.severity} | {r.indicative_reason_code or '—'} | {md_cell(r.message)} |" for r in f.itertuples()]
    narrative = {'Pass': 'No issue was found by the schema layer or the FlowBridge business rules.',
                 'Review': 'Validation is incomplete or warnings require review; this is not confirmation of structural validity.',
                 'Blocked': 'The message has at least one blocking issue and would need repair before onward processing in this simulation.'}[analysis['status']]
    if analysis['schema_valid'] is None: narrative += ' Schema validation was not completed.'
    cats = sorted(set(f.category)) if len(f) else []
    if cats: narrative += f" Issue categories: {', '.join(cats)}."
    if impact and impact['issue'] != 'none':
        narrative += (f" The synthetic delay model associates this kind of defect with about {impact['issue_minutes'] - impact['base_minutes']:+.0f} minutes on the "
                      f"{impact['source']} → {impact['destination']} corridor (association in generated data, not a causal estimate).")
    return '\n'.join([_header('Message investigation brief'), '## 1. Computed facts', _table(facts), '\n### Findings', *rows,
                      '\n## 2. Generated narrative (template-based, not verified)', narrative,
                      '\n## 3. Suggested next checks', '- Repair blocking findings and re-run validation.',
                      '- Confirm identifiers are fictional/test-style before sharing any example.',
                      '\n## 4. Limitations', '- Schema validation uses one pinned XSD version; usage guidelines (e.g. market practice rules) are not applied.',
                      '- Indicative reason codes are a teaching mapping; verify against the current ISO external code sets.', ''])


def executive_brief(f, insights, risks):
    """Markdown executive brief from computed facts (f), template insights and the risk register."""
    rows = [('Synthetic transfers analysed', f"{f['rows']:,}"),
            ('Synthetic transaction share delivered ≤ 1 hour (not a G20 attainment measure)', f"{f['sim']['within_1h']:.1%}"),
            ('Real corridor cost, 29 FlowBridge corridors (World Bank RPW, USD 200, Q3 2025)', f"mean {f['rpw']['mean_pct']:.2f}% · {f['rpw']['share_above_5pct']:.0%} above 5%"),
            ('Most central hub (share of fastest routes)', f"{f['top_hub']} ({f['top_hub_share']:.0%})"),
            ('Worst single-hub failure (α = 1.0)', f"{f['cascade_hub']}: failed {', '.join(f['cascade_failed'])}; unserved demand {f['cascade_unserved']:.0%}"),
            ('Duration MAE vs median baseline', f"{f['duration_mae']:.1f} vs {f['duration_base_mae']:.1f} min"),
            ('Delay calibration error (ECE) raw → calibrated', f"{f['ece_raw']:.3f} → {f['ece_cal']:.3f}"),
            ('80% interval coverage (duration)', f"{f['coverage']:.1%}")]
    risk_rows = ['| Risk | Evidence (computed) | Severity | Mitigation idea |', '|---|---|---|---|']
    risk_rows += [f"| {r['risk']} | {r['evidence']} | {r['severity']} | {r['mitigation']} |" for r in risks]
    return '\n'.join([_header('Executive brief'), '## 1. Computed facts', _table(rows),
                      '\n## 2. Key insights (template-generated from the facts above, not verified)', *[f'- {i}' for i in insights],
                      '\n## 3. Risk register (simulation)', *risk_rows,
                      '\n## 4. Limitations', '- All network, fee and timing figures are synthetic; only the World Bank and G20 figures are real published aggregates.',
                      '- Nexus results are conceptual; the published plan targets 2027. Live operation was not verified in this audit.',
                      '- Published G20 service KPIs and synthetic transaction shares use different denominators; fees omit FX and 24 hours is not a business day.',
                      '- World Bank attribution: The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org. CC BY 4.0. Not an endorsement.', ''])
