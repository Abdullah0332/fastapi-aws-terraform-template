"""Static checks on the Terraform code, parsed with python-hcl2. No Terraform binary needed."""

import re
from pathlib import Path

import hcl2
import pytest

from app.main import HEALTH_PATH

ROOT = Path(__file__).resolve().parents[1]
INFRA = ROOT / "infra"
MODULE_DIRS = sorted(path for path in (INFRA / "modules").iterdir() if path.is_dir())
ALL_DIRS = [INFRA, *MODULE_DIRS]
TF_FILES = sorted(INFRA.rglob("*.tf"))

# Keys python-hcl2 adds to every parsed block.
PARSER_KEYS = {"__is_block__", "__comments__", "__inline_comments__"}


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def unquote(value: str) -> str:
    return value.strip('"')


class Module:
    """The declarations and references found in one directory of .tf files."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.variables: dict[str, dict] = {}
        self.outputs: dict[str, dict] = {}
        self.locals: set[str] = set()
        self.module_calls: dict[str, dict] = {}
        self.resources: dict[tuple[str, str], dict] = {}
        self.data_sources: dict[tuple[str, str], dict] = {}
        self.terraform: dict = {}

        code_lines = []
        for path in sorted(directory.glob("*.tf")):
            text = path.read_text()
            self._collect(hcl2.loads(text))
            code_lines += [line for line in text.splitlines() if not line.lstrip().startswith("#")]
        code = "\n".join(code_lines)

        self.variable_refs = set(re.findall(r"\bvar\.(\w+)", code))
        self.local_refs = set(re.findall(r"\blocal\.(\w+)", code))
        self.module_refs = set(re.findall(r"\bmodule\.(\w+)\.(\w+)", code))
        self.data_refs = set(re.findall(r"\bdata\.(aws_\w+)\.(\w+)", code))
        self.resource_refs = set(re.findall(r"(?<![\w.])(aws_\w+)\.(\w+)", code))

    def _collect(self, parsed: dict) -> None:
        for block in parsed.get("variable", []):
            self.variables.update({unquote(name): body for name, body in block.items()})
        for block in parsed.get("output", []):
            self.outputs.update({unquote(name): body for name, body in block.items()})
        for block in parsed.get("locals", []):
            self.locals.update(set(block) - PARSER_KEYS)
        for block in parsed.get("module", []):
            self.module_calls.update({unquote(name): body for name, body in block.items()})
        for kind, target in (("resource", self.resources), ("data", self.data_sources)):
            for block in parsed.get(kind, []):
                for type_, instances in block.items():
                    for name, body in instances.items():
                        target[(unquote(type_), unquote(name))] = body
        for block in parsed.get("terraform", []):
            self.terraform.update(block)

    def resources_of_type(self, type_: str) -> list[dict]:
        return [body for (t, _), body in self.resources.items() if t == type_]


MODULES = {directory: Module(directory) for directory in ALL_DIRS}
ROOT_MODULE = MODULES[INFRA]


def child(name: str) -> Module:
    return MODULES[INFRA / "modules" / name]


@pytest.mark.parametrize("path", TF_FILES, ids=relative)
def test_file_parses(path):
    hcl2.loads(path.read_text())


@pytest.mark.parametrize("directory", ALL_DIRS, ids=relative)
def test_references_point_at_declarations(directory):
    module = MODULES[directory]

    assert module.variable_refs <= set(module.variables)
    assert module.local_refs <= module.locals
    assert module.resource_refs <= set(module.resources)
    assert module.data_refs <= set(module.data_sources)


@pytest.mark.parametrize("directory", ALL_DIRS, ids=relative)
def test_no_unused_variables_or_locals(directory):
    module = MODULES[directory]

    assert set(module.variables) <= module.variable_refs
    assert module.locals <= module.local_refs


@pytest.mark.parametrize("directory", ALL_DIRS, ids=relative)
def test_variables_and_outputs_are_described(directory):
    module = MODULES[directory]

    for name, body in {**module.variables, **module.outputs}.items():
        assert body.get("description"), f"{name} has no description"


def test_every_module_directory_is_used():
    sources = {
        (INFRA / unquote(call["source"])).resolve() for call in ROOT_MODULE.module_calls.values()
    }

    assert sources == set(MODULE_DIRS)


@pytest.mark.parametrize("name", sorted(ROOT_MODULE.module_calls))
def test_module_call_matches_module_variables(name):
    call = ROOT_MODULE.module_calls[name]
    variables = MODULES[(INFRA / unquote(call["source"])).resolve()].variables
    passed = set(call) - PARSER_KEYS - {"source"}
    required = {name for name, body in variables.items() if "default" not in body}

    assert passed <= set(variables), "argument is not a variable of the module"
    assert required <= passed, "variable without a default is not passed"


def test_module_output_references_exist():
    for module_name, output_name in ROOT_MODULE.module_refs:
        call = ROOT_MODULE.module_calls[module_name]
        outputs = MODULES[(INFRA / unquote(call["source"])).resolve()].outputs
        assert output_name in outputs, f"module.{module_name}.{output_name}"


@pytest.mark.parametrize("directory", MODULE_DIRS, ids=relative)
def test_modules_pin_the_same_versions_as_the_root(directory):
    module_block = MODULES[directory].terraform

    assert module_block["required_version"] == ROOT_MODULE.terraform["required_version"]
    assert module_block["required_providers"] == ROOT_MODULE.terraform["required_providers"]


def test_example_tfvars_sets_every_required_variable():
    example = hcl2.loads((INFRA / "terraform.tfvars.example").read_text())
    required = {name for name, body in ROOT_MODULE.variables.items() if "default" not in body}

    assert set(example) - PARSER_KEYS == required


def test_health_check_path_is_the_app_health_endpoint():
    assert unquote(child("alb").variables["health_check_path"]["default"]) == HEALTH_PATH


def test_container_port_is_the_port_uvicorn_listens_on():
    port = ROOT_MODULE.variables["container_port"]["default"]
    dockerfile = (ROOT / "Dockerfile").read_text()

    assert f"EXPOSE {port}" in dockerfile
    assert f'"--port", "{port}"' in dockerfile


def test_task_definition_only_sets_settings_the_app_reads():
    task_definition = (INFRA / "modules" / "ecs" / "main.tf").read_text()
    set_by_terraform = set(re.findall(r'\{ name = "(\w+)"', task_definition))
    read_by_app = set(
        re.findall(r'os\.environ\.get\("(\w+)"', (ROOT / "app/config.py").read_text())
    )

    assert set_by_terraform
    assert set_by_terraform <= read_by_app


def policy_statements(module: Module, name: str) -> list[dict]:
    return module.data_sources[("aws_iam_policy_document", name)]["statement"]


def unquoted(values: list[str]) -> list[str]:
    return [unquote(value) for value in values]


def test_no_iam_users_or_access_keys():
    for module in MODULES.values():
        types = {type_ for type_, _ in module.resources}
        assert not types & {"aws_iam_user", "aws_iam_access_key"}


def test_deploy_role_trusts_one_repository_and_branch():
    (statement,) = policy_statements(child("github_oidc"), "assume")
    conditions = {
        unquote(c["variable"]).split(":")[-1]: (unquote(c["test"]), unquoted(c["values"]))
        for c in statement["condition"]
    }

    assert unquoted(statement["actions"]) == ["sts:AssumeRoleWithWebIdentity"]
    assert conditions["aud"] == ("StringEquals", ["sts.amazonaws.com"])
    # StringLike on "repo:owner/*" would let any branch, tag or pull request assume the role.
    assert conditions["sub"] == (
        "StringEquals",
        ["repo:${var.github_repository}:ref:refs/heads/${var.deploy_branch}"],
    )


def test_deploy_role_permissions_are_scoped():
    unscoped_allowed = {
        "ecr:GetAuthorizationToken",
        "ecs:DescribeTaskDefinition",
        "ecs:RegisterTaskDefinition",
    }

    for statement in policy_statements(child("github_oidc"), "deploy"):
        actions = unquoted(statement["actions"])
        assert not any("*" in action for action in actions)
        if statement["resources"] == ['"*"']:
            assert set(actions) <= unscoped_allowed

    deploy_role = child("github_oidc")
    assert not deploy_role.resources_of_type("aws_iam_role_policy_attachment")


def test_deploy_role_may_only_pass_roles_to_ecs_tasks():
    statement = next(
        s
        for s in policy_statements(child("github_oidc"), "deploy")
        if unquoted(s["actions"]) == ["iam:PassRole"]
    )
    (condition,) = statement["condition"]

    assert statement["resources"] == "${var.passable_role_arns}"
    assert unquote(condition["variable"]) == "iam:PassedToService"
    assert unquoted(condition["values"]) == ["ecs-tasks.amazonaws.com"]


def test_tasks_accept_traffic_only_from_the_load_balancer():
    (rule,) = child("ecs").resources_of_type("aws_vpc_security_group_ingress_rule")

    assert rule["referenced_security_group_id"] == "${var.alb_security_group}"
    assert "cidr_ipv4" not in rule
    assert "cidr_ipv6" not in rule


def test_task_role_has_no_policies():
    iam = child("iam")
    attachments = iam.resources_of_type("aws_iam_role_policy_attachment")

    assert [a["role"] for a in attachments] == ["${aws_iam_role.execution.name}"]
    assert not iam.resources_of_type("aws_iam_role_policy")


def test_alarms_notify_the_sns_topic():
    alarms = child("monitoring").resources_of_type("aws_cloudwatch_metric_alarm")

    assert len(alarms) == 4
    for alarm in alarms:
        assert alarm["alarm_actions"] == "${local.actions}"
        assert alarm["ok_actions"] == "${local.actions}"
