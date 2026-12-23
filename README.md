# retention-model-service

[![CI](https://github.com/karunaredz/retention-model-service/actions/workflows/ci.yml/badge.svg)](https://github.com/karunaredz/retention-model-service/actions/workflows/ci.yml)

The student early-warning model from
[student-retention-model](https://github.com/karunaredz/student-retention-model), served as a
web API. A model that sits in a notebook helps no one. This repository is the step that puts
it where a student system can call it, with the checks that step needs.

There are two deployments of the same code and the same model file:

| Where | Status | How it is tested |
|---|---|---|
| Render (Docker, free plan) | **Live:** [API docs](https://retention-model.onrender.com/docs) | Smoke test against the live URL |
| AWS Lambda behind API Gateway, in Terraform | **Ready to deploy, not deployed** | In CI: the image runs in AWS's Lambda emulator, and the Terraform is validated and security-scanned |

The AWS version is not running because it needs a paid AWS account. Everything short of
that is built and checked on every push, and `scripts/deploy_aws.sh` deploys it in one step.

## Try it

```bash
curl -s https://retention-model.onrender.com/predict \
  -H 'content-type: application/json' \
  -d @scripts/example_student.json
```

```json
{"score": 0.7334, "flagged": true, "threshold": 0.7156, "known_module": true}
```

The example is a student in module BBB on day 28: six active days, nothing clicked in the
last nine days, and the first assignment missing. The first request after a quiet spell can
take up to a minute while the free service wakes.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness, with the model's name and training time |
| `GET /model-info` | Features, flag policy, thresholds and test-set evaluation |
| `POST /predict` | Score one student |
| `POST /predict/batch` | Score up to 1,000 students in one call |
| `GET /docs` | Interactive documentation (OpenAPI) |

## What a score means

The model ranks students by risk of failing or withdrawing, using what is known 28 days
into a presentation. It was developed on the 2013 and February 2014 presentations of the
Open University Learning Analytics Dataset (OULAD) and tested once on the October 2014
presentations (2014J). The test mimics using last year's model on this year's students.

The flag follows a capacity rule, not a fixed probability. Support staff can contact about
20% of each module, so each module has its own threshold, set at its top 20% of scores. A
module the model has not seen falls back to the overall threshold, and the response says
so with `known_module: false`. The service applies no separate calibration step, so the
flag is the output to act on, not the score read as an exact probability.

Results on the 2014J test set (9,214 students; 95% bootstrap intervals):

| Measure | Estimate | 95% interval |
|---|---|---|
| ROC AUC | 0.725 | 0.715 to 0.736 |
| PR AUC | 0.623 | 0.606 to 0.639 |
| Brier score | 0.215 | 0.210 to 0.220 |
| Precision of the flag | 0.737 | 0.715 to 0.756 |
| Recall of the flag | 0.362 | 0.352 to 0.372 |

About three in four flagged students did go on to fail or withdraw. The flag reaches about
a third of them, which is close to what a 20% contact budget allows. The fairness audit and
the reasons for the model choice are in the source repository. The
[model card](model/MODEL_CARD.md) sets out intended use and limits.

## Serving safely

* **The model file is checked before it loads.** `model/SHA256SUMS` holds the hashes of the
  model and its metadata. A changed file stops the service at start-up rather than serving
  scores from a model nobody tested.
* **The library version is pinned to the one the model was trained with** (scikit-learn
  1.10.0). A mismatch also stops start-up, because a pickled model can load under another
  version and quietly score differently.
* **Inputs are validated.** Each feature has bounds (no negative clicks, no more active days
  than days elapsed, known education levels). Bad input gets a 422 response that names the
  field.
* **Requests are bounded.** Batches are capped at 1,000 rows, and on AWS the API is
  throttled to 5 requests a second with bursts of 10.
* **Tests compare the API with the model itself.** The score returned over HTTP must equal
  the pipeline's own prediction, and the Lambda path must return the same body as the web
  path.

## The AWS deployment

```
client ──HTTPS──▶ API Gateway (HTTP API, throttled, access logs)
                        │
                        ▼
                 Lambda (container image from ECR, 1 GB, X-Ray tracing)
                        │
                        ▼
                 CloudWatch logs (14 days)          AWS Budgets alarm by email
```

`infra/aws` defines it in Terraform:

* an ECR repository with immutable tags, scan on push, and a policy that keeps five images;
* the Lambda function, run from the image, with a role that may write only its own logs and
  traces;
* an HTTP API with a single proxy route to the function, CORS for GET and POST, stage
  throttling and JSON access logs;
* log groups with 14-day retention;
* a monthly budget (USD 5 by default) that emails at 80% of actual and 100% of forecast
  spend.

The same FastAPI app runs in both places. On Lambda, [Mangum](https://mangum.fastapiexpert.com/)
turns API Gateway events into ordinary web requests, so there is one code path to test.

**How it is tested without an AWS account.** The CI `lambda` job builds the image from
`Dockerfile.lambda`, on AWS's own Lambda base image, and runs it. That base image contains
the Lambda Runtime Interface Emulator. `scripts/invoke_lambda.py` then sends the same API
Gateway version 2.0 events that AWS sends, and checks health, a valid prediction, and the
rejection of bad input. The `terraform` job runs `terraform fmt`, `init` and `validate`, then
scans the code with [Checkov](https://www.checkov.io/). Every Checkov rule passes except those
listed in `infra/aws/.checkov.yaml`, each with its reason. For example, there is no VPC,
because the function reaches no private resources, and no reserved concurrency, because new
accounts cannot reserve it and the API throttle caps load instead. What CI cannot check is
anything that needs real AWS: permissions as applied, cold-start time and cost.

**To deploy** (AWS CLI with credentials, Docker and Terraform installed):

```bash
cp infra/aws/terraform.tfvars.example infra/aws/terraform.tfvars   # add your email
./scripts/deploy_aws.sh     # creates ECR, pushes the image tagged with the git commit, applies the rest, smoke-tests
./scripts/destroy_aws.sh    # removes everything, images included
```

The deploy runs in two steps because the function cannot be created before its image
exists. Terraform state is kept locally and is not committed. For shared use it would move
to an S3 backend with locking.

## Run it locally

```bash
uv sync
uv run pytest -q
uv run uvicorn app.service:app --port 8000      # then open http://localhost:8000/docs

# The Lambda image, in the emulator (needs Docker)
docker build --platform linux/amd64 -f Dockerfile.lambda -t retention-model-lambda .
docker run --rm -p 9000:8080 retention-model-lambda
uv run python scripts/invoke_lambda.py http://localhost:9000
```

The Render deployment is defined in `render.yaml`. Render builds the same `Dockerfile` from
GitHub on every push to `main` and checks `/health` before switching traffic.

## Layout

```
app/               FastAPI service, model loading and checks, Lambda handler
model/             model.joblib, metadata.json, SHA256SUMS, MODEL_CARD.md
infra/aws/         Terraform for ECR, Lambda, API Gateway, logs and budget; Checkov settings
scripts/           Lambda emulator test, HTTP smoke test, AWS deploy and destroy scripts
tests/             API, model integrity and Lambda event tests
Dockerfile         web image (Render or any container host, non-root user)
render.yaml        Render deployment (free plan, Singapore, health check)
Dockerfile.lambda  Lambda image
```

## Data

The model was trained on the Open University Learning Analytics Dataset, used under its
CC BY 4.0 licence. No data is stored in this repository; only the fitted model is.

Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open University Learning Analytics dataset.
*Scientific Data*, 4, 170171. https://doi.org/10.1038/sdata.2017.171

## Limitations

The model comes from one institution's distance-learning courses in 2013 and 2014. Before use
anywhere else it would need retraining and testing on local data, and a check of how scores
differ across student groups. A flag should start a supportive conversation. It should not
lead to any decision about a student by itself. This service is a demonstration and is not
for decisions about real students.

## Licence

MIT
