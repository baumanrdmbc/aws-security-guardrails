"""Read deployed controls and the latest AWS Config evaluation for the lab bucket."""
import json
import subprocess
from preflight import aws, require_account_block


def main():
    outputs = json.loads(subprocess.check_output(["terraform", "output", "-json"]))
    v = {name: output["value"] for name, output in outputs.items()}
    region = v["region"]
    require_account_block(v["account"], region)
    block = aws(region, "s3api", "get-public-access-block", "--bucket", v["sandbox_bucket"],
                "--expected-bucket-owner", v["account"])["PublicAccessBlockConfiguration"]
    keys = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
    if not all(block.get(key) is True for key in keys):
        raise SystemExit(f"Bucket controls still drifting: {block}")
    print("Account and bucket: all four flags enabled.")
    results = aws(region, "configservice", "get-compliance-details-by-config-rule",
                  "--config-rule-name", v["rule_name"])["EvaluationResults"]
    for item in results:
        qualifier = item["EvaluationResultIdentifier"]["EvaluationResultQualifier"]
        if qualifier["ResourceId"] == v["sandbox_bucket"] and item["ComplianceType"] == "COMPLIANT":
            print("AWS Config: COMPLIANT")
            break
    else:
        raise SystemExit("Awaiting a COMPLIANT evaluation for the lab bucket; retry after AWS Config evaluates.")
    subs = aws(region, "sns", "list-subscriptions-by-topic", "--topic-arn", v["alert_topic"])["Subscriptions"]
    if not any(s["Protocol"] == "email" and s["SubscriptionArn"].startswith("arn:") for s in subs):
        raise SystemExit("Confirm the SNS email subscription, then retry.")
    print("SNS: confirmed email subscriber.")


if __name__ == "__main__":
    main()
