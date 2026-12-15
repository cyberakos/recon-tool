# recon-tool

Cloud-hosted bank vs. ledger reconciliation service (synthetic data only).
Upload two CSVs, get back missing, duplicate and mismatched transactions, optionally with
plain-language explanations (`?explain=true`).

The explanations are **rule-based**: one fixed text per discrepancy type (missing in ledger,
missing in bank, amount mismatch, duplicate). The service makes **no LLM or other external API
calls**, so it needs no API key beyond its own and has no usage-based costs outside AWS.

```
GitHub Actions ──OIDC──► AWS
   lint/test/build           ECR (image) ─► Lambda (FastAPI via Mangum) ◄─ API Gateway HTTP API
   terraform apply                              │            │
                                                ▼            ▼
                                      S3 (reports, 30 d)   SSM (API key)
                                      CloudWatch logs + error alarm ─► SNS e-mail
```

## Local

```bash
pip install -e ".[dev]"
pytest -q
API_KEY=dev uvicorn recon.api:app --reload      # or: docker compose up
recon generate --out data --rows 500            # synthetic CSVs
curl -H "X-API-Key: dev" -F bank=@data/bank.csv -F ledger=@data/ledger.csv \
  "http://localhost:8000/reconcile?explain=true"
```

## Deploy to AWS (one-time setup, about 15 minutes)

1. Create a GitHub repo and push this project to `main`.
2. Configure AWS credentials locally (`aws configure`, with a non-root IAM user).
3. Bootstrap (state bucket + GitHub OIDC role):

   ```bash
   cd infra/bootstrap
   terraform init
   terraform apply -var github_repo=YOUR_USER/YOUR_REPO
   ```

4. In the GitHub repo, Settings > Secrets and variables > Actions > **Variables**, add:
   `AWS_ROLE_ARN` (from `deploy_role_arn`), `AWS_REGION` (default `eu-central-1`),
   `TF_STATE_BUCKET` (from `state_bucket`).
5. Settings > Environments > create `production` (optionally require your approval).
6. Push to `main`. The pipeline runs tests, validates Terraform, builds the image,
   pushes it to ECR, applies the infrastructure and smoke-tests `/health`.
7. Get the URL and key:

   ```bash
   terraform -chdir=infra/main output api_url
   aws ssm get-parameter --name /recon-tool/api-key --with-decryption \
     --query Parameter.Value --output text
   ```

## Cost and cleanup

Lambda, API Gateway, S3, ECR and CloudWatch cost cents at demo traffic. Remove everything with
`terraform -chdir=infra/main destroy` (needs the same backend config as in the workflow),
then `terraform -chdir=infra/bootstrap destroy`.

## Security notes

- The deploy role has AdministratorAccess for simplicity; tighten it before real use.
- API Gateway is throttled (10 req/s) and every call except `/health` needs `X-API-Key`.

## Results

Add your own numbers after the first deployment, e.g. "500 transactions reconciled in
X ms, 4 discrepancy types detected, deployed with zero manual steps after merge."
