# KYC Solution — Legacy Reference System Under Test

This repository is retained as Verra's legacy natural-person KYC reference workflow. It is useful for adapter, policy-conformance, and regression demonstrations; it is not the independent Assurance layer and is not production-certified.

## Current boundary

The pipeline performs OCR extraction, compares submitted identity fields with an authorized customer reference record, invokes a screening-provider boundary, and produces `PASS / REVIEW / REJECT` output. The customer record is a consistency reference, not independent identity ground truth.

Safety behaviour now fails closed:

- an unconfigured or failed screening provider is `unknown`, never a clear result;
- incomplete screening forces manual `REVIEW` when the score would otherwise pass;
- raw OCR text, identity values, full reports, credentials, and server tracebacks are not logged;
- uploaded files use randomized names and are removed after each request;
- the real `/api/run` route requires a bearer token and CORS is disabled unless explicitly configured.

## Local synthetic demo

Install the dependencies from `requirements.txt`, then run:

```bash
python app.py
```

The synthetic `/api/demo` route is intended only for the public demonstration. For a private real-data route, set:

```text
KYC_API_TOKEN=<customer-runtime-secret>
KYC_ALLOWED_ORIGINS=https://approved-customer-origin.example
KYC_MAX_UPLOAD_BYTES=10485760
KYC_HOST=127.0.0.1
KYC_PORT=5000
KYC_DEBUG=false
```

Do not commit runtime secrets, identity documents, customer CSV files, raw provider responses, or production logs.

## Relationship to Verra

```text
KYC-solution
  legacy reference workflow
        ↓ adapter
verra-evaluation-platform
  policy-conformance + regression

verra-agent-screening
  newer graph-grounded KYC workflow + deterministic Decision Gate
        ↓ observation adapter
verra-evaluation-platform
  independent signed-policy Assurance
```

The newer Agent repository does not overwrite this codebase. Keeping both systems lets Verra demonstrate that the same Assurance layer can evaluate a legacy KYC workflow and a graph-grounded Agent workflow.

## Tests

```bash
python -m unittest discover -s tests -v
```

All committed fixtures must remain synthetic.
