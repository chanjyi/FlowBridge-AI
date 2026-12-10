import sys, json; sys.path.insert(0, sys.argv[1])
from flowbridge.messages import analyse_message, sample_message, MAX_BYTES
import flowbridge.messages as M
valid = sample_message('MY', 'DE') if 'sample_message' in dir(M) else None
cases = {
 'xxe_file': '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><Document>&x;</Document>',
 'xxe_http': '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "http://127.0.0.1:9/x">]><Document>&x;</Document>',
 'billion_laughs': '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;"><!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]><Document>&c;</Document>',
 'external_dtd': '<?xml version="1.0"?><!DOCTYPE d SYSTEM "http://127.0.0.1:9/x.dtd"><Document/>',
 'xinclude': '<Document xmlns:xi="http://www.w3.org/2001/XInclude"><xi:include href="file:///etc/passwd" parse="text"/></Document>',
 'oversized': '<Document>' + 'a' * (MAX_BYTES + 10) + '</Document>',
 'deep': '<a>' * 5000 + '</a>' * 5000,
 'malformed': '<Document><unclosed></Document>',
 'empty': '',
 'not_xml': 'hello, world',
 'bad_utf8': b'<Document>\xff\xfe</Document>',
 'wrong_ns': '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.009.001.08"/>',
 'md_currency': None,
}
out = {}
for name, xml in cases.items():
    if xml is None: continue
    try:
        r = analyse_message(xml); out[name] = {'status': r['status'], 'n': len(r['findings']), 'first': r['findings'].message.iloc[0][:90] if len(r['findings']) else ''}
    except Exception as e:
        out[name] = {'EXCEPTION': repr(e)[:200]}
print(json.dumps(out, indent=1))
