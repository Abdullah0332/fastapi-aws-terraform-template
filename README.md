# fastapi-aws-terraform-template

Terraform code and a GitHub Actions pipeline that run a containerised FastAPI service on AWS ECS Fargate, behind an application load balancer. It exists to show the whole path from a commit to a running container, and which identity is allowed to do what along the way.

Status: the infrastructure has never been applied to an AWS account, and the workflows have never run on GitHub. The Python app and its tests run locally. The Terraform code is checked by static tests that parse it, but `terraform fmt` and `terraform validate` have not been run on it yet. See [Results](#results) and [Not run yet](#not-run-yet) for what that covers.

The repository has three parts:

- `app/`: a small FastAPI service with `GET /health`, `GET /version` and one example endpoint, `POST /v1/summary`, which returns summary statistics for a list of numbers. Logs are JSON on stdout.
- `infra/`: Terraform for the ECR repository, the ECS cluster and Fargate service, the load balancer, the IAM roles, the CloudWatch log group and five alarms. Six modules, 27 resource blocks.
- `.github/workflows/`: a CI workflow (lint, tests, Terraform checks) and a deploy workflow that builds the image, pushes it to ECR and updates the ECS service. The deploy job gets temporary AWS credentials through OIDC, so no access key is stored in GitHub.

## How it works

```
push to main
    |
    v
GitHub Actions: ci.yml (ruff, pytest, terraform fmt/validate)
    |
    v
deploy job --OIDC token--> AWS STS --temporary credentials--> deploy role
    |
    +--> docker build, push to ECR (tag = commit SHA)
    +--> register a task definition revision with the new image
    +--> update the ECS service, wait until it is stable
    +--> GET /version on the load balancer must return the commit SHA

client --> ALB (80, or 443 with a certificate) --> Fargate tasks (8000) --> CloudWatch Logs
```

### Terraform modules

| Module | Creates |
| --- | --- |
| `ecr` | Image repository with immutable tags and scan on push. A lifecycle policy keeps the newest 20 images. |
| `alb` | Load balancer, target group, security group and listeners. Without a certificate it serves HTTP on port 80. With `certificate_arn` set it serves HTTPS on 443 and redirects port 80 to it. |
| `iam` | The task execution role (pull the image, write logs) and the task role (the identity of the app code, with no policies attached). |
| `ecs` | Cluster, task definition, service, log group and the security group of the tasks. |
| `monitoring` | CloudWatch alarms: 5xx responses from the app, unhealthy targets, p95 response time, CPU and memory. |
| `github_oidc` | The GitHub OIDC identity provider and the role the deploy job assumes. |

The stack does not create a VPC. It takes a VPC ID and subnet IDs as variables, and the default VPC is enough to try it.

### Design decisions

#### OIDC trust policy

The deploy role can be assumed only by a token whose `sub` claim is exactly `repo:<owner>/<name>:ref:refs/heads/main`, matched with `StringEquals`. A workflow in a fork, on another branch or in a pull request gets a different subject and is refused. Adding `environment:` to the deploy job would also change the subject (to `repo:...:environment:<name>`), so the job does not use one. A test checks this.

#### Deploy role permissions

The role can push to the one ECR repository, register task definitions, update the one ECS service and pass the two task roles to `ecs-tasks.amazonaws.com`. Three actions are allowed on `*`: `ecr:GetAuthorizationToken`, `ecs:DescribeTaskDefinition` and `ecs:RegisterTaskDefinition`. The first two take no resource in an IAM policy. `ecs:RegisterTaskDefinition` is left on `*` as well. Whether it can be narrowed to the task family has not been checked. The role cannot run Terraform. Infrastructure changes are applied by a person.

#### Who owns the task definition

Terraform creates the first revision. After that, every deploy registers a new revision with the new image, and the service has `ignore_changes = [task_definition]` so that the next `terraform apply` does not move it back to the first one. The cost of this split is that a change to CPU, memory or environment variables in Terraform creates a new revision but does not roll it out. The next deploy then copies the latest revision, which includes the change.

#### Immutable image tags

Each image is tagged with its commit SHA and the tag cannot be overwritten, so a task definition revision always points at the same code. Because a second push of the same tag would fail, the deploy job first checks whether the image exists and skips the build on a re-run.

#### Failed deploys

The ECS deployment circuit breaker is on with rollback. If the new tasks fail to start or fail the health check, ECS returns to the previous revision. The deploy job waits for the service to become stable and then requires `/version` to return the new commit SHA. After a rollback the old version is serving, so that last step fails the job even if the wait itself succeeds.

#### Network rules

The tasks accept traffic only from the load balancer's security group, on the container port. Their only outbound rule is HTTPS, for image pulls and log delivery. The load balancer can only send traffic to the container port inside the VPC.

#### Health check logging

The load balancer calls `/health` every 15 seconds from each availability zone. The request log middleware skips that path so those calls are not stored in CloudWatch.

## How to run

### The app, locally

Requires Python 3.12 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --port 8000 --no-access-log
```

```bash
curl localhost:8000/health
curl localhost:8000/version
curl -X POST localhost:8000/v1/summary -H 'content-type: application/json' -d '{"values": [1, 2, 3, 4]}'
```

The app reads three optional environment variables, listed in `.env.example`. None of them is a secret, and there are no API keys anywhere in this project.

### The infrastructure

This creates resources that cost money while they exist, mainly the load balancer and the two Fargate tasks. Run `terraform destroy` when you are done. You need Terraform 1.10 or newer, AWS credentials that can create the resources above, and an S3 bucket for the state.

```bash
cd infra
cp backend.hcl.example backend.hcl                # state bucket
cp terraform.tfvars.example terraform.tfvars      # VPC, subnets, GitHub repository
terraform init -backend-config=backend.hcl
terraform plan
terraform apply
terraform output github_actions_variables
```

Then:

1. In the GitHub repository, open Settings > Secrets and variables > Actions > Variables and create one repository variable for each entry of the `github_actions_variables` output. They are identifiers, not secrets.
2. Push to `main`. The deploy workflow builds the first image and rolls it out.

Until that first deploy, the service has no working tasks. The first task definition points at the image tag `bootstrap`, which does not exist in the new repository, so the tasks fail to start and the CPU and memory alarms report missing data as breaching. Both clear after the first deploy.

If the AWS account already has an OIDC provider for `token.actions.githubusercontent.com`, set `create_oidc_provider = false`. An account can hold only one.

As long as the repository variable `AWS_ROLE_ARN` is not set, the deploy job is skipped and a push to `main` only runs the tests.

## Tests

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

| File | Tests | What it checks |
| --- | --- | --- |
| `tests/test_stats.py` | 3 | The statistics function, including a single value and empty input. |
| `tests/test_api.py` | 13 | The three endpoints, input validation at the limits, settings from the environment, the JSON request log, and that `/health` is not logged. |
| `tests/test_logging.py` | 3 | The JSON log formatter. |
| `tests/test_infra.py` | 75 | The Terraform code, parsed with python-hcl2. Every file parses; every `var.`, `local.`, `module.` and resource reference points at a declaration; no variable or local is unused; each module call passes the variables the module requires; the health check path and container port agree with the app and the Dockerfile; the IAM and security group rules described above are in place. |
| `tests/test_workflows.py` | 9 | The workflows, parsed as YAML. The deploy job runs after the tests, requests an OIDC token, uses no stored credentials, triggers only on the branch the trust policy allows, and reads exactly the repository variables that Terraform outputs. |

The Terraform and workflow tests are static. They read the files and never contact AWS or GitHub. python-hcl2 checks HCL syntax but knows nothing about the AWS provider, so it cannot tell whether a resource argument exists or has the right type. That is what `terraform validate` in the CI workflow is for.

## Results

Run locally on macOS with Python 3.13.9, on 2026-12-20. The Dockerfile and the CI workflow use Python 3.12, and the tests have not been run on that version.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest` | 103 passed |
| `.venv/bin/ruff check .` | All checks passed |
| `.venv/bin/ruff format --check .` | 11 files already formatted (the 10 Python files and this README, whose code blocks ruff also checks) |

The app was also started once with the uvicorn command above and the three endpoints were called with curl. `/health` returned `{"status":"ok"}`, `/version` returned `{"version":"dev","environment":"local"}`, and the summary request above returned a mean of 2.5 and a standard deviation of 1.29.

There are no performance numbers, cost figures or deployment timings in this README, because nothing was deployed.

## Not run yet

| What | Needed to run it |
| --- | --- |
| `terraform fmt -check -recursive` and `terraform validate` | Terraform 1.10 or newer. It was not installed on the machine used for the local run. The commands are in the `terraform` job of `.github/workflows/ci.yml`, so the first pull request will run them. Until then, the Terraform code may contain formatting differences or provider-level errors that the static tests cannot see. |
| `terraform plan` and `terraform apply` | An AWS account, a state bucket and the two files described under "The infrastructure". |
| `docker build` | Docker. The Dockerfile has not been built. |
| Both GitHub Actions workflows | Pushing the repository to GitHub. The deploy job also needs the applied infrastructure and the repository variables. |
| The OIDC role assumption, the rolling deployment, the circuit breaker rollback and the alarms | All of the above. None of this behaviour has been observed. The descriptions in this README are what the configuration is written to do. |

## Limitations

- One environment. To add staging you would apply the stack a second time with a different `environment` value and state key, and add a second deploy role and workflow trigger.
- No VPC, NAT gateway or VPC endpoints. With the default settings the tasks run in public subnets with public IPs. They are still reachable only through the load balancer, but private subnets are the usual choice for production. Set `assign_public_ip = false` and pass private subnets that have a route to ECR and CloudWatch.
- No autoscaling. The service runs a fixed number of tasks (`desired_count`, default 2).
- No DNS record, no WAF, and HTTPS only if you bring an ACM certificate.
- The alarms notify an SNS topic only if you pass `alarm_sns_topic_arn`. The stack does not create a topic or a subscription.
- The app has no database, no authentication and no secrets. The task role is empty, and the task definition has no `secrets` block.
- Only the request log is JSON. Uvicorn's own start-up, shutdown and error lines are plain text.
- The state bucket has to exist before `terraform init`. There is no bootstrap code for it.
- No lock file with hashes. `requirements.txt` pins the two direct dependencies, and their own dependencies are resolved at install time.
- Action versions are pinned to major version tags (`@v7`), not to commit SHAs.

## Next steps

1. Run `terraform fmt` and `terraform validate`, then apply the stack to a sandbox account and record what happens in the first deploy.
2. Deploy a commit that breaks `/health` and check that the circuit breaker rolls back and the deploy job fails.
3. Add target tracking autoscaling on CPU.
4. Add a `terraform plan` job for pull requests, with a second, read-only OIDC role.
5. Pin the GitHub Actions to commit SHAs.

## License

MIT. See [LICENSE](LICENSE).
