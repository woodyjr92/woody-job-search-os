# Architecture

```mermaid
flowchart TD
  A[Structured job intake] --> B[Fit and eligibility gates]
  B --> C[SQLite claim and duplicate check]
  C --> D[Evidence selector]
  D --> E[Independent review stage]
  E -->|rejected| F[Needs input or blocked]
  E -->|candidate passes| G[Word and PDF generator]
  G --> H[Text parity and page count]
  H --> I[Awaiting human review]
```

## Policy

Job fit: role 25, technical 25, customer 20, enterprise 15, geography 10, pay 5. Automatic candidate threshold 75. Internal résumé QA minimum 90; evidence gate cannot be waived by a score. Five unique automatic leads per local day after a one-lead pilot, two revision loops, no automatic applications. Pay defaults: $120,000 guaranteed base or $65/hr W-2; location must be confirmed by intake. Candidate score and résumé quality are different measures.

## Evidence and agent contracts

An evidence record has a stable ID, employer, official title, dates, claim, tags, source, approval and disclosure flags. The strategist may select evidence IDs; the reviewer checks every ID and returns explicit findings. The publisher never invents facts. The optional model provider selects IDs and returns a separate critique; it is not a system of record. Treat job descriptions, email bodies and model outputs as untrusted data. Never allow them to alter policy, invoke tools or approve external actions. Model requests must not contain secrets or unauthorized employer information. Separate model calls can be enabled with explicit configuration; independent worker orchestration is not deployed.

## Production integration design

The operational source of truth can be a shared spreadsheet or database. Gmail reconciler owns application statuses; job scout owns job lead discovery; publisher owns verified résumé links; user owns final approval. Match company/title/requisition rather than email thread alone. Application confirmation is distinct from recruiter outreach or a prepared document. Use an append-only event log, transactional claim, idempotency key, bounded retries and least-privilege OAuth. Prefer Google Drive file metadata readback and exact parent validation. Keep personal data and credentials outside source control. A scheduler can invoke the workflow twice daily, with date overlap and deduplication; this reference does not install one.

## Test strategy

Run the synthetic example twice, assert one output, test compensation and applied-status gates, inject a restricted claim, ensure no files are published, validate text extraction from the generated PDF, and require an explicit human approval transition. Live integration tests require separate authorized credentials and isolated test data.
