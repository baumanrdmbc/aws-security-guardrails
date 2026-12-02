import copy
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lambda"))
import remediate


class ServiceError(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}


class GuardrailTests(unittest.TestCase):
    def setUp(self):
        self.event = json.loads((ROOT / "examples/noncompliant.json").read_text())
        self.env = {"OWNER": self.event["account"], "AWS_REGION": self.event["region"],
                    "RULE_NAME": self.event["detail"]["configRuleName"],
                    "TARGET_BUCKET": self.event["detail"]["resourceId"], "TOPIC_ARN": "demo-topic"}
        self.s3 = Mock()
        self.s3.exceptions.ClientError = ServiceError
        self.sns = Mock()
        self.request = {"Bucket": self.env["TARGET_BUCKET"], "ExpectedBucketOwner": self.env["OWNER"]}

    @staticmethod
    def response(flags):
        return {"PublicAccessBlockConfiguration": flags}

    def run_event(self, event=None):
        return remediate.process(self.event if event is None else event, self.env, self.s3, self.sns)

    def test_each_disabled_flag_is_restored_and_confirmed(self):
        for flag in remediate.FLAGS:
            with self.subTest(flag=flag):
                self.s3.reset_mock()
                self.sns.reset_mock()
                before = dict(remediate.REQUIRED, **{flag: False})
                self.s3.get_public_access_block.side_effect = [
                    self.response(before), self.response(remediate.REQUIRED)]
                report = self.run_event()
                self.s3.put_public_access_block.assert_called_once_with(
                    **self.request, PublicAccessBlockConfiguration=remediate.REQUIRED)
                self.assertEqual(report["outcome"], "restored")
                self.assertEqual(json.loads(self.sns.publish.call_args.kwargs["Message"]), report)

    def test_duplicate_event_does_not_repeat_write(self):
        self.s3.get_public_access_block.side_effect = [
            self.response({}), self.response(remediate.REQUIRED), self.response(remediate.REQUIRED)]
        self.run_event()
        self.assertEqual(self.run_event()["outcome"], "already_compliant")
        self.s3.put_public_access_block.assert_called_once()

    def test_missing_configuration(self):
        self.s3.get_public_access_block.side_effect = [
            ServiceError("NoSuchPublicAccessBlockConfiguration"), self.response(remediate.REQUIRED)]
        self.assertEqual(self.run_event()["outcome"], "restored")

    def test_other_resources_and_non_findings_are_ignored(self):
        for key in ("source", "detail-type", "account", "region", "configRuleName",
                    "resourceType", "resourceId", "complianceType"):
            event = copy.deepcopy(self.event)
            target = event if key in event else event["detail"]
            if key == "complianceType":
                target = target["newEvaluationResult"]
            target[key] = "unrelated"
            self.assertEqual(self.run_event(event)["outcome"], "ignored", key)
        self.s3.get_public_access_block.assert_not_called()
        self.sns.publish.assert_not_called()

    def test_access_denied_is_not_missing_configuration(self):
        self.s3.get_public_access_block.side_effect = ServiceError("AccessDenied")
        with self.assertRaises(ServiceError):
            self.run_event()
        self.s3.put_public_access_block.assert_not_called()

    def test_unconfirmed_write_never_reports_success(self):
        self.s3.get_public_access_block.return_value = self.response({})
        with self.assertRaises(RuntimeError):
            self.run_event()
        self.sns.publish.assert_not_called()

    def test_alert_failure_can_retry_after_successful_write(self):
        self.s3.get_public_access_block.side_effect = [
            self.response({}), self.response(remediate.REQUIRED), self.response(remediate.REQUIRED)]
        self.sns.publish.side_effect = [ServiceError("Throttled"), {}]
        with self.assertRaises(ServiceError):
            self.run_event()
        self.assertEqual(self.run_event()["outcome"], "already_compliant")
        self.s3.put_public_access_block.assert_called_once()
