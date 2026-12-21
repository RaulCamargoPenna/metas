"""Production observability invariants; run with python3 -m unittest discover -s tests."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProductionObservabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(
            ["docker", "compose", "--env-file", ".env.production.example", "-f", "compose.prod.yml", "-f", "compose.observability.yml", "config", "--format", "json"],
            cwd=ROOT, capture_output=True, text=True,
            env={**os.environ, "POSTGRES_DB": "metas", "POSTGRES_USER": "metas"},
        )
        if result.returncode:
            raise AssertionError(result.stderr)
        cls.services = json.loads(result.stdout)["services"]

    def test_only_grafana_publishes_loopback_port(self):
        for name, service in self.services.items():
            ports = service.get("ports", [])
            if name == "grafana":
                self.assertEqual(len(ports), 1)
                self.assertEqual((ports[0]["host_ip"], ports[0]["published"], ports[0]["target"]), ("127.0.0.1", "3000", 3000))
            else:
                self.assertEqual(ports, [], name)

    def test_monitoring_not_connected_to_proxy(self):
        for name in ("grafana", "prometheus", "tempo"):
            self.assertEqual(set(self.services[name]["networks"]), {"internal"})
        self.assertEqual(set(self.services["backend"]["networks"]), {"internal"})
        self.assertIn("metas.raulcamargo.com.br", self.services["backend"]["networks"]["internal"]["aliases"])

    def test_grafana_subpath_is_proxied_without_exposing_prometheus(self):
        nginx = (ROOT / "frontend/nginx.conf").read_text()
        self.assertIn("location = /grafana { return 301 /grafana/; }", nginx)
        self.assertIn("location ^~ /grafana/ {", nginx)
        self.assertIn("proxy_pass http://$grafana_upstream;", nginx)
        self.assertEqual(self.services["grafana"]["environment"]["GF_SERVER_ROOT_URL"], "https://metas.raulcamargo.com.br/grafana/")
        self.assertEqual(self.services["grafana"]["environment"]["GF_SERVER_SERVE_FROM_SUB_PATH"], "true")
        self.assertEqual(set(self.services["prometheus"]["networks"]), {"internal"})
        self.assertFalse(self.services["prometheus"].get("ports"))

    def test_scrape_uses_allowed_host_alias(self):
        config = (ROOT / "prometheus.production.yml").read_text()
        self.assertIn("metas.raulcamargo.com.br:8000", config)
        self.assertIn("X-Forwarded-Proto:\n        values: [https]", config)
        self.assertIn("/api/v1/metrics", config)
        self.assertIn("/etc/prometheus/prometheus.yml", str(self.services["prometheus"]["volumes"]))

    def test_public_metrics_is_blocked(self):
        nginx = (ROOT / "frontend/nginx.conf").read_text()
        self.assertIn("location = /api/v1/metrics { return 404; }", nginx)
        self.assertIn("location = /api/v1/metrics/ { return 404; }", nginx)

    def test_datasources_provisioned(self):
        provision = (ROOT / "grafana/provisioning/datasources/observability.yml").read_text()
        self.assertIn("http://prometheus:9090", provision)
        self.assertIn("http://tempo:3200", provision)
        self.assertIn("/etc/grafana/provisioning/datasources", str(self.services["grafana"]["volumes"]))

    def test_deploy_uses_overlay_and_checks_monitoring(self):
        script = (ROOT / "scripts/deploy.sh").read_text()
        self.assertIn("-f compose.observability.yml", script)
        self.assertIn("for service in backend frontend prometheus tempo grafana", script)
        self.assertIn("up -d --no-deps prometheus tempo grafana", script)
        self.assertIn("chmod 755 grafana grafana/provisioning grafana/provisioning/datasources", script)
        self.assertIn("chmod 644 prometheus.production.yml tempo.yml grafana/provisioning/datasources/observability.yml", script)

    def test_release_checks_grafana_subpath_before_marking_success(self):
        script = (ROOT / "scripts/deploy.sh").read_text()
        self.assertIn('https://metas.raulcamargo.com.br/grafana/login', script)
        self.assertLess(script.index('https://metas.raulcamargo.com.br/grafana/login'), script.index('mv .release.tmp .release'))

    def test_poller_reports_verified_release_to_github(self):
        script = (ROOT / "scripts/deploy-after-ci.sh").read_text()
        self.assertIn('python3 scripts/report_deployment.py "$sha" "$state_dir"', script)
        self.assertLess(script.index('bash scripts/deploy.sh "$sha"'), script.rindex('python3 scripts/report_deployment.py "$sha" "$state_dir"'))

    def test_poller_executes_tested_checkout_script(self):
        script = (ROOT / "scripts/deploy-after-ci.sh").read_text()
        self.assertLess(script.index('git switch --detach "$sha"'), script.index('bash scripts/deploy.sh "$sha"'))

    def test_gunicorn_instrumented_in_worker(self):
        config = (ROOT / "backend/gunicorn.conf.py").read_text()
        self.assertIn("def post_fork(server, worker):", config)
        self.assertIn("initialize(swallow_exceptions=False)", config)
        dockerfile = (ROOT / "backend/Dockerfile.prod").read_text()
        self.assertIn("--config", dockerfile)
        self.assertIn("gunicorn.conf.py", dockerfile)
        overlay = (ROOT / "compose.observability.yml").read_text()
        self.assertIn("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", overlay)
        self.assertIn("OTEL_METRICS_EXPORTER: none", overlay)


if __name__ == "__main__":
    unittest.main()
