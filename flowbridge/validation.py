"""LEGACY limited ISO 20022-inspired precheck, NOT standards compliance.

Superseded in the app by flowbridge/messages.py (pinned XSD + business rules); kept only because
tests/test_core.py still exercises it. Do not add new callers.
"""
from defusedxml import ElementTree as ET
from decimal import Decimal, InvalidOperation
import re
from .network import COUNTRIES

def precheck(xml):
    if len(xml.encode('utf-8'))>100_000: return ['File exceeds 100 KB demo limit.']
    try: root=ET.fromstring(xml)
    except Exception: return ['XML is malformed or contains prohibited constructs.']
    def local(tag): return tag.rsplit('}',1)[-1]
    if local(root.tag)!='Document': return ['Expected a Document root.']
    txs=[x for x in root.iter() if local(x.tag)=='CdtTrfTxInf']
    if not txs: return ['Missing CdtTrfTxInf transaction element.']
    issues=[]
    for i,tx in enumerate(txs,1):
        def find(tag): return next((x for x in tx.iter() if local(x.tag)==tag),None)
        def missing(tag):
            x=find(tag); return x is None or not (x.text or '').strip()
        if missing('EndToEndId'): issues.append(f'Transaction {i}: missing EndToEndId.')
        amt=find('IntrBkSttlmAmt')
        if amt is None: issues.append(f'Transaction {i}: missing IntrBkSttlmAmt.')
        else:
            try:
                v=Decimal(amt.text or '')
                if not v.is_finite() or v<=0: raise InvalidOperation
            except (InvalidOperation,ValueError): issues.append(f'Transaction {i}: invalid positive amount.')
            c=amt.attrib.get('Ccy','')
            if not re.fullmatch('[A-Z]{3}',c): issues.append(f'Transaction {i}: currency must be three uppercase letters.')
            elif c not in {x[1] for x in COUNTRIES.values()}: issues.append(f'Transaction {i}: currency outside demo network coverage.')
    return issues
