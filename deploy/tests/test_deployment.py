import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TERRAFORM = ROOT / "deploy" / "terraform"
WORKFLOW = ROOT / ".github" / "workflows" / "clouddesk.yml"

FORBIDDEN_ROLES = (
    "roles/owner",
    "roles/editor",
    "roles/iam.securityAdmin",
    "roles/pubsub.admin",
    "roles/run.admin",
    "roles/spanner.admin",
    "roles/iam.serviceAccountAdmin",
)


def terraform_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(TERRAFORM.glob("*.tf")))


def test_workload_identity_is_used_and_no_json_key_is_checked_in():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "workload_identity_provider" in workflow
    assert "google-github-actions/auth@v2" in workflow
    assert "id-token: write" in workflow
    assert "credentials_json" not in workflow
    assert "service_account_key" not in workflow.lower()
    for path in ROOT.rglob("*.json"):
        if any(part in {"node_modules", ".venv", "target", ".next", ".terraform"} for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "private_key" not in text or "service_account" not in text


def test_iam_is_least_privilege():
    text = terraform_text()
    for role in FORBIDDEN_ROLES:
        assert role not in text
    iam = (TERRAFORM / "iam.tf").read_text(encoding="utf-8")
    assert iam.count('role    = "roles/run.developer"') == 1
    assert "roles/monitoring" not in text
    assert "monitoring.googleapis.com" not in text
    assert "cloudtrace.googleapis.com" in text
    trace_bindings = iam.split("roles/cloudtrace.agent")[1:]
    assert len(trace_bindings) == 3
    trace_members = "".join(binding[:180] for binding in trace_bindings)
    assert "google_service_account.ticket.email" in trace_members
    assert "google_service_account.assistant.email" in trace_members
    assert "google_service_account.portal.email" in trace_members
    assert "google_service_account.deployer.email" not in trace_members
    assert iam.count("roles/secretmanager.secretAccessor") == 1
    accessor = iam.split("roles/secretmanager.secretAccessor", 1)[1]
    assert "google_service_account.ticket.email" in accessor[:250]
    for binding in iam.split("roles/pubsub.publisher")[1:]:
        assert "google_service_account.ticket.email" in binding[:220]
    assert "allUsers" not in iam
    run = (TERRAFORM / "run.tf").read_text(encoding="utf-8")
    assert run.count('member   = "allUsers"') == 1
    assert "portal_public" in run
    assert "refs/heads/main" in iam


def test_event_topics_and_images_are_declared():
    text = terraform_text()
    assert 'name       = "ticket.created"' in text or 'name  = "ticket.created"' in text or 'name = "ticket.created"' in text
    assert "ticket.updated" in text
    assert "ticket.created.delivery" in text
    assert "ticket.updated.delivery" in text
    assert "clouddesk-spanner-database" in text
    for dockerfile in (
        ROOT / "ticket-service" / "Dockerfile",
        ROOT / "assistant" / "Dockerfile",
        ROOT / "portal" / "Dockerfile",
    ):
        body = dockerfile.read_text(encoding="utf-8")
        assert "USER" in body
        assert "private_key" not in body


def test_pipeline_builds_tests_containerizes_and_deploys():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    for job in ("test:", "containerize:", "deploy:", "verify:"):
        assert job in workflow
    assert "mvn -B test" in workflow
    assert "docker build" in workflow
    assert "docker push" in workflow
    assert "gcloud run services update" in workflow
    assert "--container ticket" in workflow
    text = terraform_text()
    assert "127.0.0.1:4318" in text
    assert "otel-collector" in text
    assert "smoke.py" in workflow
    assert "event_delivery.py" in workflow
    parsed = json.dumps({"jobs": ["test", "containerize", "deploy", "verify"]})
    assert "verify" in parsed
