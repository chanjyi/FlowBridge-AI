# Bundled schema provenance

| Item | Value |
|---|---|
| File | `pacs.008.001.08.xsd` (FIToFICustomerCreditTransferV08) |
| Generator stated in file | ISO 20022 Standards Editor build R1.6.15, 2019-02-14 |
| Obtained from | https://github.com/phoughton/pyiso20022 (MIT-licensed repository), commit `cfb785fcc5174b09adee1419eb83743c85c79398`, path `xsd/payments_clearing_and_settlement/pacs.008/pacs.008.001.08.xsd` |
| Authoritative source | ISO 20022 message catalogue, https://www.iso20022.org/ |
| SHA-256 (pinned in `flowbridge/messages.py`) | `cf048155f70cacd03f1f1dfadf66cba8752be93c249c267351782fd6adb023f7` |

**Source/terms review, 9 December 2026.** The mirror repository is MIT-licensed; that does not replace ISO's own rights in the schema. The [ISO 20022 terms of use](https://www.iso20022.org/terms-use) describe the published material as freely usable and reproducible; the [IPR page](https://www.iso20022.org/intellectual-property-rights) describes royalty-free use. Attribution and this provenance note are retained. This is an unofficial pinned copy, not a verification that it is the latest official catalogue schema. Its hash was tested locally.

`FLOWBRIDGE_SCHEMA_PATH` may point to a user-supplied copy; the expected message version/hash still applies. Missing/unreadable schema produces an explicit unavailable result and overall Review, never Pass. An invalid schema result blocks. Business checks alone do not certify ISO compliance.

**Scope.** Validation against this XSD checks structure, data types and code lists for this one message version only.
It does not apply market-infrastructure usage guidelines (e.g. CBPR+), bank-specific rules or business validation,
and passing it does not mean ISO 20022 compliance.
