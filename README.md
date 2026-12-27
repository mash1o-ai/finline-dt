# FinLife

**Current stage · [M3 P3](docs/04-develop/m3-p3.md)** adds family chat, scan review, tax estimates, long-term projections, dictation and emergency instructions. The Docker launcher applies migrations and rebuilds the backend for OCR. [Try the demo](docs/04-develop/m3-p1.md) for guided entry, bank reconciliation, cash explanations and purchase planning.

AI settings · Choose Local only, Hosted with approval, or AI off under **Account and data → AI models and privacy**. Hosted requests require a review of the data before sending. See the [P0 guide](docs/04-develop/m3-p0.md) and [ranked backlog](docs/02-plan/m3-user-stories.md).

FinLife is an India-first personal finance platform for tracking net worth, upcoming commitments, and how income covers obligations.

Select **Home → Mind map** for the personal or family view. [Try the training walkthrough](docs/05-test/mind-map-training.md) to load a sample portfolio, explore linked costs and recover a saved version.

## Run locally with Docker

Install Git and Python 3.10+, then start Docker Desktop or Docker Engine with Compose v2. For a first installation run these commands in a terminal.

```sh
git clone --branch main https://github.com/mash1o-ai/finline-dt.git
cd finline-dt
python run.py
```

On Windows you can use `py -3 run.py`. On macOS or Linux use `python3 run.py` if needed. Choose a passphrase when prompted. Sign in as `finlife` at [https://localhost:8443](https://localhost:8443/). The first run generates a self-signed certificate and starts an empty ledger.

**Already running FinLife?** Back up PostgreSQL and the private `local/` directory. Run the following from your existing checkout with a clean working tree.

```sh
git switch main
git pull --ff-only origin main
python run.py
```

For a custom login replace the last command with `python run.py --username YOUR_USERNAME` on both installation and upgrade. The launcher preserves an existing account's passphrase. See the [deployment guide](docs/06-deliver/docker-postgresql.md#one-command-localhost-setup) for verification, troubleshooting and restart commands.

## Milestone status

The design baseline is frozen. The [M0 foundation](docs/06-deliver/m0-signoff.md) was signed off on 16 December 2026 at `199ebd6` on `phase-0-foundation` for local development with synthetic data. [M1 is complete](docs/06-deliver/m1-ui-approval.md) for local use as of 22 December 2026. Hosted deletion remains a separate release gate. See the [M1 implementation plan](docs/04-develop/m1-implementation-plan.md).

| Milestone | Scope |
| --- | --- |
| M0 | Offline React and FastAPI foundation, SQLite and Alembic, local security, diagnostics, and CI |
| M1 | Personal finance, dashboards, forecasting, and family planning |
| M2 | Document imports, simulations, assistant, market pricing, and support |
| M3 | P0–P3 cover 38 ranked stories for local evaluation. Release review remains open. |
| M4 | [Business and self-employed financial management](docs/02-plan/m4-user-stories.md) · Eight planned features across P0–P2. |

- [Delivery plan and milestone gates](docs/02-plan/README.md)
- [Requirements baseline](docs/01-requirements-gathering/BRD.md)
- [Frozen design and UI design pack](docs/03-design/README.md)
- [Development handoff](docs/04-develop/README.md)
- [Test design](docs/05-test/TDD.md) and [M0 browser walkthrough](docs/05-test/m0-setup-walkthrough.md)
- [Codex Evidence Pack](docs/CODEX-EVIDENCE-PACK.md)

See [local setup and test commands](docs/04-develop/README.md#running-the-m0-foundation) to run the M0 foundation. See [Docker Compose setup](docs/04-develop/README.md#running-m0-with-docker-compose) for the separate Nginx and Python images.

## PostgreSQL account deletion

See the [opt-in setup and restore runbook](docs/06-deliver/hosted-deletion.md). Hosted release approval remains open.

### Custom AI providers

Open **Account and data → AI models and privacy → Hosted with approval**. For a saved profile choose **Edit API configuration**. Select the API format, enter the trusted provider URL, model ID and a key issued for that destination. **Save to my account** encrypts the key and destination together using the backend's persistent `FINLIFE_AI_ENCRYPTION_KEY`. **Use in this tab** applies a temporary override. **Use official URL** restores the selected format's default. Re-enter the key when changing destinations.

| Format | Default base | Request path appended |
| --- | --- | --- |
| OpenAI compatible | `https://api.openai.com/v1` | `/chat/completions` |
| Claude compatible | `https://api.anthropic.com/v1` | `/messages` |

For example, use `https://gateway.example/tenant/v1` with your gateway's actual domain. A full matching endpoint also works. A bare host defaults to `/v1`. Gateways must accept the selected format's headers, request options and JSON responses. Model IDs can include a vendor prefix such as `vendor/model`.

Only public HTTPS DNS names on port 443 are supported. Redirects, private network addresses, embedded credentials, query strings and fragments are blocked. Never put secrets in a URL. Check the destination and the evidence in the approval dialog before sharing financial data. Saving settings does not test provider availability or billing.

**Test connection** is available under **AI models and privacy → Hosted with approval**. Enter a URL, model ID and key to check a draft before saving, or test an existing profile directly. Editing a destination requires a new key. For Gemini through the OpenAI format, use `https://generativelanguage.googleapis.com/v1beta/openai` with a text model that supports JSON.

Each click authorizes one potentially billable request with a fixed synthetic JSON prompt and a 128-token output limit. Financial records, documents and conversation history are excluded. A successful check verifies that the model returned the expected JSON. It does not save settings or grant consent for future requests. If a model requires a larger reasoning budget it may fail this short test.
