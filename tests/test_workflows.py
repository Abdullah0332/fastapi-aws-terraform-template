"""Static checks on the GitHub Actions workflows."""

import re
from pathlib import Path

import hcl2
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
INFRA = ROOT / "infra"


def load_workflow(name: str) -> dict:
    workflow = yaml.safe_load((WORKFLOWS / name).read_text())
    # YAML 1.1 reads the bare key `on` as the boolean true.
    workflow["on"] = workflow.pop(True)
    return workflow


@pytest.fixture(scope="module")
def ci() -> dict:
    return load_workflow("ci.yml")


@pytest.fixture(scope="module")
def deploy() -> dict:
    return load_workflow("deploy.yml")


def test_ci_runs_on_pull_requests_and_can_be_called(ci):
    assert {"pull_request", "workflow_call"} <= set(ci["on"])


def test_ci_runs_the_tests_and_the_terraform_checks(ci):
    commands = [
        step["run"] for job in ci["jobs"].values() for step in job["steps"] if "run" in step
    ]

    assert "pytest" in commands
    assert "ruff check ." in commands
    assert "terraform fmt -check -recursive" in commands
    assert "terraform validate" in commands


def test_ci_uses_the_python_version_of_the_image(ci):
    setup = next(
        step for step in ci["jobs"]["app"]["steps"] if "setup-python" in step.get("uses", "")
    )
    dockerfile = (ROOT / "Dockerfile").read_text()

    assert f"FROM python:{setup['with']['python-version']}-slim" in dockerfile


def test_deploy_runs_only_after_the_tests(deploy):
    assert deploy["jobs"]["test"]["uses"] == "./.github/workflows/ci.yml"
    assert deploy["jobs"]["deploy"]["needs"] == "test"


def test_deploy_job_may_request_an_oidc_token(deploy):
    assert deploy["permissions"] == {"contents": "read"}
    assert deploy["jobs"]["deploy"]["permissions"] == {"contents": "read", "id-token": "write"}


def test_deploy_uses_no_stored_credentials():
    text = (WORKFLOWS / "deploy.yml").read_text()

    assert "secrets." not in text
    assert "aws-access-key-id" not in text
    assert "aws-secret-access-key" not in text


def test_deploy_assumes_the_role_from_the_repository_variable(deploy):
    step = next(
        step
        for step in deploy["jobs"]["deploy"]["steps"]
        if "configure-aws-credentials" in step.get("uses", "")
    )

    assert step["with"]["role-to-assume"] == "${{ vars.AWS_ROLE_ARN }}"


def test_deploy_trigger_matches_the_trust_policy(deploy):
    """Another branch or a GitHub environment changes the token subject, and the role refuses it."""
    variables = hcl2.loads((INFRA / "variables.tf").read_text())["variable"]
    deploy_branch = next(v['"deploy_branch"'] for v in variables if '"deploy_branch"' in v)
    default_branch = deploy_branch["default"].strip('"')

    assert deploy["on"] == {"push": {"branches": [default_branch]}}
    assert "environment" not in deploy["jobs"]["deploy"]


def test_deploy_reads_exactly_the_variables_terraform_outputs():
    used = set(re.findall(r"vars\.([A-Z_]+)", (WORKFLOWS / "deploy.yml").read_text()))
    outputs = hcl2.loads((INFRA / "outputs.tf").read_text())["output"]
    provided = next(
        o['"github_actions_variables"'] for o in outputs if '"github_actions_variables"' in o
    )["value"]

    assert used == set(provided)
