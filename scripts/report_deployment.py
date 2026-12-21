#!/usr/bin/env python3
"""Report only a verified VPS release as a GitHub production deployment."""
import json
from pathlib import Path
import re
import subprocess
import sys

REPO = "repos/RaulCamargoPenna/metas"
URL = "https://metas.raulcamargo.com.br/grafana/"


def gh_api(endpoint, payload):
    result = subprocess.run(
        ["gh", "api", "-X", "POST", endpoint, "--input", "-"],
        input=json.dumps(payload), text=True, capture_output=True, check=True,
    )
    return json.loads(result.stdout)


def report(sha, release_file, state_dir, api=gh_api):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid commit SHA")
    if release_file.read_text().strip() != sha:
        raise ValueError("Refusing to report a commit not recorded as released")
    marker = state_dir / "deployment-reported"
    if marker.exists() and marker.read_text().strip() == sha:
        return
    pending = state_dir / "deployment-pending.json"
    data = json.loads(pending.read_text()) if pending.exists() else {}
    if data.get("sha") == sha:
        deployment_id = data["id"]
    else:
        deployment = api(f"{REPO}/deployments", {
            "ref": sha, "environment": "production", "auto_merge": False,
            "required_contexts": [], "production_environment": True,
            "description": "Verified CI-approved VPS release",
        })
        deployment_id = deployment["id"]
        pending.write_text(json.dumps({"sha": sha, "id": deployment_id}) + "\n")
    status = api(f"{REPO}/deployments/{deployment_id}/statuses", {
        "state": "success", "environment_url": URL,
        "description": "Verified VPS release",
    })
    if status.get("state") != "success":
        raise RuntimeError("GitHub did not confirm a successful deployment status")
    marker.write_text(sha + "\n")
    print(f"GitHub production deployment {deployment_id} succeeded for {sha}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: report_deployment.py SHA STATE_DIR")
    report(sys.argv[1], Path(".release"), Path(sys.argv[2]))
