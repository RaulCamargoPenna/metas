"""GitHub deployment state must reflect a verified release, with safe retries."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from scripts import report_deployment


SHA = "a" * 40


class DeploymentReportingTests(unittest.TestCase):
    def test_rejects_unreleased_sha_without_api_calls(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".release").write_text("b" * 40 + "\n")
            api = Mock()
            with self.assertRaises(ValueError):
                report_deployment.report(SHA, root / ".release", root, api)
            api.assert_not_called()

    def test_creates_successful_deployment_only_once(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".release").write_text(SHA + "\n")
            api = Mock(side_effect=[{"id": 123}, {"state": "success"}])
            report_deployment.report(SHA, root / ".release", root, api)
            self.assertEqual((root / "deployment-reported").read_text().strip(), SHA)
            self.assertEqual(len(api.call_args_list), 2)
            create = api.call_args_list[0]
            self.assertEqual(create.args[0], "repos/RaulCamargoPenna/metas/deployments")
            self.assertEqual(create.args[1]["ref"], SHA)
            self.assertEqual(create.args[1]["environment"], "production")
            self.assertEqual(create.args[1]["auto_merge"], False)
            status = api.call_args_list[1]
            self.assertEqual(status.args[0], "repos/RaulCamargoPenna/metas/deployments/123/statuses")
            self.assertEqual(status.args[1]["state"], "success")
            report_deployment.report(SHA, root / ".release", root, api)
            self.assertEqual(len(api.call_args_list), 2)

    def test_retries_status_on_same_deployment_after_api_failure(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".release").write_text(SHA + "\n")
            api = Mock(side_effect=[{"id": 123}, RuntimeError("API unavailable"), {"state": "success"}])
            with self.assertRaises(RuntimeError):
                report_deployment.report(SHA, root / ".release", root, api)
            self.assertFalse((root / "deployment-reported").exists())
            report_deployment.report(SHA, root / ".release", root, api)
            self.assertEqual(api.call_args_list[-1].args[0], "repos/RaulCamargoPenna/metas/deployments/123/statuses")
            self.assertEqual((root / "deployment-reported").read_text().strip(), SHA)


if __name__ == "__main__":
    unittest.main()
