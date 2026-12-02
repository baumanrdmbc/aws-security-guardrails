"""Replay a Config finding locally with an in-memory bucket and SNS subscriber."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lambda"))
import remediate


class Bucket:
    def __init__(self):
        self.flags = {**remediate.REQUIRED, "BlockPublicPolicy": False}
        self.writes = 0

    def get_public_access_block(self, **request):
        return {"PublicAccessBlockConfiguration": self.flags.copy()}

    def put_public_access_block(self, *, PublicAccessBlockConfiguration, **request):
        self.flags = PublicAccessBlockConfiguration.copy()
        self.writes += 1


class Subscriber:
    def __init__(self):
        self.messages = []

    def publish(self, *, TopicArn, Subject, Message):
        self.messages.append(json.loads(Message))


def show(label, flags):
    print(label)
    for flag, value in flags.items():
        print(f"  {flag:<23} {str(value).lower()}")


def main():
    event = json.loads((ROOT / "examples/noncompliant.json").read_text())
    env = {"OWNER": event["account"], "AWS_REGION": event["region"],
           "RULE_NAME": event["detail"]["configRuleName"],
           "TARGET_BUCKET": event["detail"]["resourceId"], "TOPIC_ARN": "local-subscriber"}
    bucket, subscriber = Bucket(), Subscriber()
    show("Before | local replay", bucket.flags)
    remediate.process(event, env, bucket, subscriber)
    show("After | local replay", bucket.flags)
    remediate.process(event, env, bucket, subscriber)
    print(f"Two deliveries | S3 writes: {bucket.writes} | alerts: {len(subscriber.messages)}")
    assert [r["outcome"] for r in subscriber.messages] == ["restored", "already_compliant"]
    assert bucket.writes == 1


if __name__ == "__main__":
    main()
