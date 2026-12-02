# WOODY Job Search OS

A personal AI-workflow architecture reference implementation for evidence-based career documents. This public repository contains **synthetic data only** and a runnable local workflow, not the source code of ChatGPT's hosted task system.

## Quick start

Python 3.10+ and LibreOffice Writer (available on PATH) are required.

```sh
python -m venv .venv
# activate the environment, then:
pip install -e '.[dev]'
woody run --input examples/demo.json
woody status
pytest -q
```

The demo creates a real Word résumé and text PDF under `output/<job key>/`. All employers, evidence, contact details and posting verification in `examples/demo.json` are fictional fixtures. Do not represent the demo as a real job.

## Workflow

1. **Scout intake:** validate source/eligibility flags, pay and weighted job fit, canonicalize URLs, deduplicate and enforce the pilot/daily limit.
2. **Strategist:** choose approved evidence records by skill tags. Claims are copied exactly from approved evidence. No fabricated language or experience.
3. **QA:** separate deterministic evidence review and coverage rubric; reject unknown/restricted evidence, cap revision passes, validate PDF page count and selectable text parity.
4. **Publisher:** generate DOCX and PDF locally; persist states, findings and artifact links in SQLite. Skip duplicate completed versions.
5. **Human approval:** inspect the files visually and fact-check, then `woody approve <key>`. This command only changes local state. No application submission or messaging is implemented.

## Scope and limitations

- The local intake accepts structured jobs and explicit verification/fit inputs; it does **not** automatically crawl job boards or independently verify current listings. A local fixture flag is not proof of live availability.
- The selector and reviewer are deterministic, not independently deployed AI workers. Optional LLM selection and a separate critique call are included; live credentials and production validation are required. The score is an internal rubric, not an employer ATS score or guaranteed outcome.
- The reference version stores local artifacts, not live Google Workspace records; external integration adapters are intentionally excluded from this public distribution. No credentials or external API calls are required for the demo.
- Page count and text parity are automated; human visual inspection and factual review remain mandatory. The short fictional fixture may generate one page, while a full résumé should fit at most two pages.
- Persistent state, daily cap and duplicate claims are tested locally. Crash recovery is conservative (incomplete records are held, not automatically re-created); a production retry/reconciliation service is future work.
- `--live` explicitly leaves the one-job pilot for a local demonstration; only use after successful end-to-end validation. This does not change any external automation.

See `docs/architecture.md` for system design and production integration boundaries. No real applications or messages are sent.

### Optional provider experiments

`woody.providers.greenhouse_feed(board)` reads a public Greenhouse board into unscored intake records. It does not establish posting freshness or eligibility; complete the verification and scoring fields before passing records to the workflow.

For a separate optional LLM selection and critique pass, install `pip install -e '.[ai]'`, configure an authorized API key outside the repo, and run `woody run --model <your-enabled-model> --input examples/demo.json`. This makes external API requests and may cost money. Use synthetic data first; never send restricted or employer-confidential evidence. Model selection is limited to approved IDs, critique can veto publication, and deterministic gates remain mandatory. The API integration was tested with fake responses, not live model calls.
