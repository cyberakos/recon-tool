# recon-tool

Cloud-hosted bank vs. ledger reconciliation service (synthetic data only).
Upload two CSVs, get back missing, duplicate and mismatched transactions, optionally with
plain-language explanations (`?explain=true`).
There is also a small web UI at `/` (upload, filter, CSV download, HU/EN).

The per-item explanations are **rule-based**: one fixed text per discrepancy type (missing in
ledger, missing in bank, amount mismatch, duplicate). With `?ai=true` the response can also
contain an optional **AI summary** (`ai_summary`) written by Google Gemini. It is off unless you
add a key (see below), only aggregate figures (counts and totals per discrepancy type, never transactions or ids) are sent, and if the call
fails the service silently falls back to the rule-based texts.

```
GitHub Actions ──OIDC──► AWS
   lint/test/build           ECR (image) ─► Lambda (FastAPI via Mangum) ◄─ API Gateway HTTP API
   terraform apply                              │            │
                                                ▼            ▼
                                      S3 (reports, 30 d)   SSM (API key)
                                      CloudWatch logs + error alarm ─► SNS e-mail
```

## Local

    pip install -e ".[dev]"
    pytest -q
    API_KEY=dev uvicorn recon.api:app --reload      # or: docker compose up
    recon generate --out data --rows 500            # synthetic CSVs
    curl -H "X-API-Key: dev" -F bank=@data/bank.csv -F ledger=@data/ledger.csv \
      "http://localhost:8000/reconcile?explain=true"

## Deploy to AWS (one-time setup, about 15 minutes)

1. Create a GitHub repo and push this project to `main`.
2. Configure AWS credentials locally (`aws configure`, with a non-root IAM user).
3. Bootstrap (state bucket + GitHub OIDC role):

       cd infra/bootstrap
       terraform init
       terraform apply -var github_repo=YOUR_USER/YOUR_REPO

   If the first deploy fails with `AssumeRoleWithWebIdentity`, your repo may send an ID-based OIDC
   subject (check it with a temporary debug step) - re-run with
   `-var github_repo_id=OWNER@OWNER_ID/REPO@REPO_ID`.

4. In the GitHub repo, Settings > Secrets and variables > Actions > **Variables**, add:
   `AWS_ROLE_ARN` (from `deploy_role_arn`), `AWS_REGION` (default `eu-central-1`),
   `TF_STATE_BUCKET` (from `state_bucket`).
5. Settings > Environments > create `production` (optionally require your approval).
6. Push to `main`. The pipeline runs tests, validates Terraform, builds the image,
   pushes it to ECR, applies the infrastructure and smoke-tests `/health`.
7. Get the URL and key:

       terraform -chdir=infra/main output api_url
       aws ssm get-parameter --name /recon-tool/api-key --with-decryption \
         --query Parameter.Value --output text

## Web UI

Open the API URL in a browser (`/`). Enter the API key, choose the two CSV files (or press
"Load sample data"), and press Reconcile. Results can be filtered by reason, searched by
transaction id and downloaded as a CSV that opens in Excel. The page is served by the same
Lambda, so there is no extra hosting and no CORS setup. It sends the API key only to its own
origin and renders all data as text (no HTML injection); a strict Content-Security-Policy is set.

## Optional: AI summary with Gemini (free tier)

1. Create an API key in Google AI Studio (aistudio.google.com) in a project **without** a linked
   billing account, so it stays on the free tier. Use **synthetic data only**: on the free tier
   Google may use the data to improve its products.
2. Store the key in AWS yourself (it never goes into Terraform or Git):

       aws ssm put-parameter --name /recon-tool/gemini-api-key --type SecureString \
         --value "YOUR_KEY" --region eu-central-1

3. Set the model ID if needed (`gemini_model` in `infra/main/variables.tf`, copy the exact ID from
   AI Studio). Deploy as usual. `?ai=true` now includes `ai_summary`.

Design notes:

- Best-effort: the call has a 22 s timeout (API Gateway cuts requests at 30 s). On any failure
  (timeout, rate limit, bad key) `ai_summary` is `null` and the rule-based explanations are still
  returned. The error is logged to CloudWatch.
- Free-tier rate limits are small (a few requests per minute and about 20 per day for the Flash
  model used here) and change over time; check them in AI Studio under Usage. Every
  `?ai=true` call uses one request.
- Newer Gemini models "think" before answering, which counts against the output token limit and
  adds latency. The request therefore allows 2048 output tokens.
- To keep demo quota safe, do not publish the API URL or key.

## Cost and cleanup

Lambda, API Gateway, S3, ECR and CloudWatch cost cents at demo traffic. Remove everything with
`terraform -chdir=infra/main destroy` (needs the same backend config as in the workflow),
then `terraform -chdir=infra/bootstrap destroy`.

## Security notes

- The deploy role has AdministratorAccess for simplicity; tighten it before real use.
- API Gateway is throttled (10 req/s) and every call except `/health` needs `X-API-Key`.

## Results

Live test against the deployed API (synthetic data, `recon generate --rows 500`):

| Metric | Value |
| --- | --- |
| Bank rows reconciled | 500 |
| Discrepancies found | 80 (20 each: missing in ledger, missing in bank, amount mismatch, duplicate in ledger) |
| Match rate | 84.0 % |
| Deployment | GitHub Actions (OIDC, no stored AWS keys) applies Terraform after every merge to `main` |

All four planted discrepancy types are detected, and every discrepancy gets a plain-language
explanation with `?explain=true`.
