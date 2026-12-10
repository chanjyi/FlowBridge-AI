import sys, json; sys.path.insert(0, sys.argv[1])
from flowbridge.messages import analyse_message, sample_message, example_messages
ex = example_messages('MY', 'DE'); print('examples:', len(ex))
for k, x in ex.items():
    r = analyse_message(x); f = r['findings']
    print(f"  {k[:42]:42} {r['status']:8} schema={str(r['schema_valid']):5} issue={r['model_issue']:18} codes={sorted(set(c for c in f.indicative_reason_code if c))} layers={sorted(set(f.layer))}")
base = sample_message('MY', 'DE')
extra = {'amount_zero': base.replace('>10000.00<', '>0.00<'), 'amount_negative': base.replace('>10000.00<', '>-5<'),
         'amount_huge': base.replace('>10000.00<', '>99999999999999999.99<'), 'amount_6dp': base.replace('>10000.00<', '>10.123456<'),
         'ccy_unsupported_CHF': base.replace('Ccy="EUR"', 'Ccy="CHF"'), 'ccy_lower': base.replace('Ccy="EUR"', 'Ccy="eur"'),
         'ccy_markdown': base.replace('Ccy="EUR"', 'Ccy="[x](https://e.example)"'),
         'no_e2e': base.replace('<EndToEndId>FB-DEMO-0001</EndToEndId>', ''), 'bad_bic': base.replace('FBRXDEX0', 'NOTABIC'),
         'nboftxs_mismatch': base.replace('<NbOfTxs>1</NbOfTxs>', '<NbOfTxs>2</NbOfTxs>')}
for k, x in extra.items():
    r = analyse_message(x); f = r['findings']
    print(f"  {k:22} {r['status']:8} schema={str(r['schema_valid']):5} cur={r['facts'].get('currency')!s:28} codes={sorted(set(c for c in f.indicative_reason_code if c))} first={(f.message.iloc[0][:70] if len(f) else '')}")
