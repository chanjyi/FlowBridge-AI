"""Phase 4 message intelligence for fictional pacs.008.001.08 messages.

Two separate layers, reported separately:
  1. Schema validation against the pinned ISO 20022 pacs.008.001.08 XSD (structure, data types, code lists).
  2. FlowBridge business rules (cross-field consistency, demo network coverage, transparency data). These are
     illustrative rules for this simulation, not a bank's or market infrastructure's usage guidelines.
Passing both does NOT mean ISO 20022 compliance or acceptance by any real institution.

Parsing is hardened: size limit, DTDs/entities rejected by defusedxml, lxml with no network / no entity resolution.
"""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import hashlib
import os
import re
from pathlib import Path
import pandas as pd
from defusedxml import ElementTree as DET
from .network import COUNTRIES

SCHEMA_VERSION = 'pacs.008.001.08'
NS = f'urn:iso:std:iso:20022:tech:xsd:{SCHEMA_VERSION}'
SCHEMA_PATH = Path(__file__).resolve().parents[1] / 'schemas' / 'iso20022' / f'{SCHEMA_VERSION}.xsd'
SCHEMA_SHA256 = 'cf048155f70cacd03f1f1dfadf66cba8752be93c249c267351782fd6adb023f7'
MAX_BYTES = 100_000
MINOR_UNITS = {'JPY': 0}  # every other demo currency uses 2 decimals (ISO 4217)
DEMO_CURRENCIES = {v[1] for v in COUNTRIES.values()}
BIC_RE = re.compile(r'[A-Z0-9]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?')

# category -> (severity, indicative ISO external status reason code, model message_issue)
CATEGORIES = {
    'Parsing / security': ('Blocking', 'FF01', 'format'),
    'Schema / format': ('Blocking', 'FF01', 'format'),
    'Missing reference': ('Blocking', 'FF01', 'missing_reference'),
    'Amount': ('Blocking', 'AM12', 'format'),
    'Currency': ('Blocking', 'AM03', 'format'),
    'Agent identification': ('Blocking', 'RC01', 'format'),
    'Date / time': ('Warning', 'DT01', None),
    'Group header consistency': ('Blocking', None, 'format'),
    'Party transparency': ('Warning', None, None),
    'Demo safeguard': ('Warning', None, None),
}


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_schema():
    """Return (XMLSchema or None, status text). The bundled XSD is verified against its pinned SHA-256."""
    try:
        from lxml import etree
    except ImportError:
        return None, 'lxml is not installed; schema validation unavailable'
    path=Path(os.environ.get('FLOWBRIDGE_SCHEMA_PATH',str(SCHEMA_PATH)))
    if not path.exists(): return None, f'{path.name} not found; schema validation unavailable'
    try:
        raw=path.read_bytes()
    except OSError: return None,'Cannot read local schema; schema validation unavailable'
    if hashlib.sha256(raw).hexdigest() != SCHEMA_SHA256: return None, 'Schema file hash mismatch; refusing to use it'
    return _compile_schema(raw)


@lru_cache(maxsize=1)
def _compile_schema(raw):
    from lxml import etree
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        return etree.XMLSchema(etree.fromstring(raw,parser)), f'ISO 20022 {SCHEMA_VERSION} XSD (SHA-256 pinned)'
    except etree.LxmlError: return None,'Schema could not be compiled; schema validation unavailable'


def _finding(layer, category, message, line=None):
    sev, code, issue = CATEGORIES[category]
    if layer=='schema':
        sev='Blocking'
        issue=issue or 'format'
    return {'layer': layer, 'category': category, 'severity': sev, 'indicative_reason_code': code,
            'model_issue': issue, 'message': message, 'line': line}


def _schema_category(msg):
    for key, cat in (('EndToEndId', 'Missing reference'), ('IntrBkSttlmAmt', 'Amount'), ('TtlIntrBkSttlmAmt', 'Amount'),
                     ("'Ccy'", 'Currency'), ('BICFI', 'Agent identification'), ('Dt', 'Date / time'), ('CreDtTm', 'Date / time')):
        if key in msg: return cat
    return 'Schema / format'


def safe_parse(xml):
    """Returns (ElementTree root or None, findings). Rejects oversize input, DTDs and entities."""
    raw = xml.encode('utf-8') if isinstance(xml, str) else bytes(xml)
    if len(raw) > MAX_BYTES:
        return None, [_finding('parse', 'Parsing / security', f'Message exceeds the {MAX_BYTES // 1000} KB demo limit.')]
    try:
        root = DET.fromstring(raw, forbid_dtd=True)
    except Exception as exc:
        kind = 'DTD / entity declarations are not allowed' if 'DTD' in type(exc).__name__ or 'Entit' in type(exc).__name__ else 'XML is malformed'
        return None, [_finding('parse', 'Parsing / security', f'{kind}.')]
    return root, []


def schema_validate(xml):
    _, parse_findings=safe_parse(xml)
    if parse_findings: return False,'Rejected before schema validation',parse_findings
    schema, status = load_schema()
    if schema is None: return None, status, []
    from lxml import etree
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    try:
        doc = etree.fromstring(xml.encode('utf-8') if isinstance(xml, str) else xml, parser)
    except etree.LxmlError:
        return False,status,[_finding('parse','Parsing / security','XML exceeds parser limits or cannot be parsed safely.')]
    ok = schema.validate(doc)
    findings = []
    for e in schema.error_log:
        msg = e.message.replace('{' + NS + '}', '')
        findings.append(_finding('schema', _schema_category(msg), msg, e.line))
    return ok, status, findings


def _local(tag): return tag.rsplit('}', 1)[-1]


def _find(node, path):
    cur = [node]
    for part in path.split('/'):
        cur = [c for n in cur for c in n if _local(c.tag) == part]
    return cur


def _text(node, path):
    hits = _find(node, path)
    return (hits[0].text or '').strip() if hits else None


def business_rules(root):
    """Cross-field rules a schema cannot express. Returns findings and extracted facts."""
    f, facts = [], {}
    if _local(root.tag) != 'Document':
        return [_finding('business', 'Schema / format', 'Root element must be Document.')], facts
    if root.tag != '{' + NS + '}Document':
        f.append(_finding('business', 'Schema / format', f'Namespace is not {NS}; message version cannot be confirmed.'))
    body = (_find(root, 'FIToFICstmrCdtTrf') or [None])[0]
    if body is None: return f + [_finding('business', 'Schema / format', 'Missing FIToFICstmrCdtTrf.')], facts
    txs = _find(body, 'CdtTrfTxInf')
    if not txs: f.append(_finding('business','Schema / format','At least one transaction is required.'))
    nb = _text(body, 'GrpHdr/NbOfTxs')
    if not nb or not nb.isdigit():
        f.append(_finding('business','Group header consistency','NbOfTxs must be a positive integer.'))
    if nb is not None and nb.isdigit() and int(nb) != len(txs):
        f.append(_finding('business', 'Group header consistency', f'NbOfTxs={nb} but the message contains {len(txs)} transaction(s).'))
    cre = _text(body, 'GrpHdr/CreDtTm')
    cre_dt = None
    if cre:
        try: cre_dt = datetime.fromisoformat(cre.replace('Z', '+00:00'))
        except ValueError: f.append(_finding('business', 'Date / time', f'CreDtTm "{cre}" is not a valid ISO date-time.'))
    ids, total, ccys = [], Decimal(0), set()
    for i, tx in enumerate(txs, 1):
        e2e = _text(tx, 'PmtId/EndToEndId')
        if not e2e: f.append(_finding('business', 'Missing reference', f'Transaction {i}: EndToEndId missing or empty.'))
        else: ids.append(e2e)
        amt_nodes = _find(tx, 'IntrBkSttlmAmt')
        if amt_nodes:
            a = amt_nodes[0]; ccy = a.attrib.get('Ccy', ''); ccys.add(ccy)
            try:
                v = Decimal((a.text or '').strip())
                if not v.is_finite() or v <= 0 or v.adjusted()>17 or v.as_tuple().exponent < -5: raise InvalidOperation
                total += v
                dp = max(0, -v.as_tuple().exponent)
                if dp > MINOR_UNITS.get(ccy, 2):
                    f.append(_finding('business', 'Amount', f'Transaction {i}: {dp} decimals exceeds {MINOR_UNITS.get(ccy, 2)} allowed for {ccy}.'))
                facts.setdefault('amount', float(v))
            except (InvalidOperation, ValueError):
                f.append(_finding('business', 'Amount', f'Transaction {i}: settlement amount must be a positive finite number.'))
            if ccy and ccy not in DEMO_CURRENCIES:
                f.append(_finding('business', 'Currency', f'Transaction {i}: {ccy} is outside the demo network coverage.'))
            facts.setdefault('currency', ccy)
            if not ccy: f.append(_finding('business','Currency',f'Transaction {i}: currency is missing.'))
        else:
            f.append(_finding('business','Amount',f'Transaction {i}: settlement amount is missing.'))
        bics = {}
        for role in ('DbtrAgt', 'CdtrAgt'):
            bic = _text(tx, f'{role}/FinInstnId/BICFI')
            if not bic or not BIC_RE.fullmatch(bic):
                f.append(_finding('business','Agent identification',f'Transaction {i}: {role} requires a valid fictional BIC.'))
            if bic and BIC_RE.fullmatch(bic):  # malformed identifiers are reported by the schema layer
                bics[role] = bic
                if bic[7] != '0':
                    f.append(_finding('business', 'Demo safeguard', f'Transaction {i}: {role} {bic} is not a test-style identifier '
                                      '(location code ending in 0). Use fictional identifiers only.'))
        if len(bics) == 2:
            src, dst = bics['DbtrAgt'][4:6], bics['CdtrAgt'][4:6]
            facts.setdefault('source', src); facts.setdefault('destination', dst)
            if src == dst: f.append(_finding('business', 'Demo safeguard', f'Transaction {i}: both agents are in {src}; not a cross-border payment.'))
            for c in (src, dst):
                if c not in COUNTRIES: f.append(_finding('business', 'Agent identification', f'Transaction {i}: agent country {c} is outside the demo network.'))
        for party in ('Dbtr', 'Cdtr'):
            if not _text(tx, f'{party}/Nm'):
                f.append(_finding('business', 'Party transparency', f'Transaction {i}: {party} name missing; originator/beneficiary information incomplete.'))
        sd = _text(tx, 'IntrBkSttlmDt') or _text(body, 'GrpHdr/IntrBkSttlmDt')
        if sd:
            try:
                d = date.fromisoformat(sd)
                if d.weekday() >= 5: f.append(_finding('business', 'Date / time', f'Settlement date {sd} falls on a weekend (no simulated settlement).'))
                if cre_dt and abs((d - cre_dt.date()).days) > 30:
                    f.append(_finding('business', 'Date / time', f'Settlement date {sd} is more than 30 days from creation.'))
            except ValueError:
                f.append(_finding('business', 'Date / time', f'Settlement date "{sd}" is not a valid ISO date.'))
    if len(ids) != len(set(ids)): f.append(_finding('business', 'Missing reference', 'Duplicate EndToEndId within the message.'))
    ttl = _find(body, 'GrpHdr/TtlIntrBkSttlmAmt')
    if ttl and len(ccys) == 1:
        try:
            if Decimal(ttl[0].text.strip()) != total:
                f.append(_finding('business', 'Group header consistency', f'TtlIntrBkSttlmAmt {ttl[0].text.strip()} ≠ sum of transactions {total}.'))
        except Exception:
            pass
    facts['transactions'] = len(txs)
    return f, facts


def analyse_message(xml):
    """Full analysis: hardened parse, schema layer, business layer, classification and overall status."""
    root, findings = safe_parse(xml)
    result = {'schema_version': SCHEMA_VERSION, 'schema_status': None, 'schema_valid': None, 'facts': {}}
    if root is None:
        result['schema_status'] = 'not run (message rejected before parsing)'
    else:
        ok, status, sf = schema_validate(xml)
        result['schema_valid'], result['schema_status'] = ok, status
        bf, result['facts'] = business_rules(root)
        findings = sf + bf
    df = pd.DataFrame(findings, columns=['layer', 'category', 'severity', 'indicative_reason_code', 'model_issue', 'message', 'line'])
    result['findings'] = df
    result['status'] = 'Blocked' if (df.severity == 'Blocking').any() or result['schema_valid'] is False else 'Review' if len(df) or result['schema_valid'] is None else 'Pass'
    issues = set(df.model_issue.dropna())
    result['model_issue'] = 'missing_reference' if 'missing_reference' in issues else 'format' if 'format' in issues else 'none'
    return result


# ------------------------------------------------------------------ fictional sample messages
def fictional_bic(country, bank='FBRX'):
    """Test-style identifier: location code ending in '0'. Not a real institution."""
    return f'{bank}{country}X0'


def sample_message(source='MY', destination='DE', amount=10000.00, currency=None, created=None, e2e='FB-DEMO-0001', n_tx=1):
    """Schema-valid fictional pacs.008.001.08 message with test-style agent identifiers."""
    currency = currency or COUNTRIES[destination][1]
    created = created or datetime(2025, 3, 4, 9, 30, tzinfo=timezone.utc)
    sttl = created.date().isoformat()
    amt = f'{amount:.0f}' if MINOR_UNITS.get(currency, 2) == 0 else f'{amount:.2f}'

    def tx(ref):
        return f'''    <CdtTrfTxInf>
      <PmtId><InstrId>{ref}-I</InstrId><EndToEndId>{ref}</EndToEndId><TxId>{ref}-T</TxId></PmtId>
      <IntrBkSttlmAmt Ccy="{currency}">{amt}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{sttl}</IntrBkSttlmDt>
      <ChrgBr>SHAR</ChrgBr>
      <Dbtr><Nm>Fictional Sender Sdn Bhd</Nm></Dbtr>
      <DbtrAgt><FinInstnId><BICFI>{fictional_bic(source)}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{fictional_bic(destination)}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>Fictional Supplier GmbH</Nm></Cdtr>
    </CdtTrfTxInf>'''
    body = '\n'.join(tx(e2e if n_tx == 1 else f'{e2e}-{k}') for k in range(1, n_tx + 1))
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="{NS}">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>FB-MSG-{created:%Y%m%d}-001</MsgId>
      <CreDtTm>{created:%Y-%m-%dT%H:%M:%S}Z</CreDtTm>
      <NbOfTxs>{n_tx}</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
    </GrpHdr>
{body}
  </FIToFICstmrCdtTrf>
</Document>'''


DEFECTS = {
    'Valid fictional message': lambda x: x,
    'Missing end-to-end reference': lambda x: re.sub(r'<EndToEndId>[^<]*</EndToEndId>', '', x),
    'Negative amount': lambda x: re.sub(r'(<IntrBkSttlmAmt Ccy="\w+">)[^<]*', r'\g<1>-50.00', x),
    'Too many decimals': lambda x: re.sub(r'(<IntrBkSttlmAmt Ccy="\w+">)([0-9]+)\.?[0-9]*', r'\g<1>\g<2>.125', x),
    'Unsupported currency': lambda x: re.sub(r'Ccy="\w+"', 'Ccy="CHF"', x),
    'Malformed agent identifier': lambda x: re.sub(r'(<CdtrAgt><FinInstnId><BICFI>)[^<]*', r'\g<1>FB-XX-01', x),
    'NbOfTxs mismatch': lambda x: x.replace('<NbOfTxs>1</NbOfTxs>', '<NbOfTxs>3</NbOfTxs>'),
    'Missing debtor name': lambda x: x.replace('<Dbtr><Nm>Fictional Sender Sdn Bhd</Nm></Dbtr>', '<Dbtr></Dbtr>'),
    'Weekend settlement date': lambda x: re.sub(r'<IntrBkSttlmDt>[^<]*</IntrBkSttlmDt>', '<IntrBkSttlmDt>2025-03-08</IntrBkSttlmDt>', x),
    'Wrong message version': lambda x: x.replace('pacs.008.001.08', 'pacs.008.001.02'),
    'Entity-expansion attack (blocked)': lambda x: '<!DOCTYPE d [<!ENTITY x "boom">]><Document>&x;</Document>',
}


def example_messages(source='MY', destination='DE'):
    base = sample_message(source, destination)
    return {k: fn(base) for k, fn in DEFECTS.items()}
