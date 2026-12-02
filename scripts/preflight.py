"""Check the reviewed plan against the selected account before creating regional services."""
import json
import subprocess
import sys


def command(*args):
    return subprocess.run(args, text=True, capture_output=True)


def aws(region, *args):
    result = command("aws", "--region", region, "--no-cli-pager", "--output", "json", *args)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def require_account_block(owner, region):
    if aws(region, "sts", "get-caller-identity")["Account"] != owner:
        raise RuntimeError("AWS CLI credentials do not match the sandbox account in the plan")
    flags = aws(region, "s3control", "get-public-access-block", "--account-id", owner)
    required = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
    if not all(flags["PublicAccessBlockConfiguration"].get(key) is True for key in required):
        raise RuntimeError("Enable all four account-level S3 Block Public Access flags in the sandbox")


def main():
    plan = json.loads(subprocess.check_output(["terraform", "show", "-json", sys.argv[1]]))
    region = plan["variables"]["region"]["value"]
    owner = plan["variables"]["sandbox_account_id"]["value"]
    require_account_block(owner, region)
    creating = {r["type"] for r in plan["resource_changes"] if "create" in r["change"]["actions"]}
    checks = [
        ("aws_config_configuration_recorder", "configservice", "describe-configuration-recorders", "ConfigurationRecorders"),
        ("aws_config_delivery_channel", "configservice", "describe-delivery-channels", "DeliveryChannels"),
        ("aws_guardduty_detector", "guardduty", "list-detectors", "DetectorIds"),
    ]
    for kind, service, op, field in checks:
        if kind in creating and aws(region, service, op)[field]:
            raise RuntimeError(f"{kind} already exists in {region}. Use an unused sandbox region.")
    if "aws_securityhub_account" in creating:
        result = command("aws", "--region", region, "securityhub", "describe-hub")
        if result.returncode == 0:
            raise RuntimeError("Security Hub is already enabled in the selected region")
        if "not subscribed" not in result.stderr.lower():
            raise RuntimeError(result.stderr.strip())
    print(f"Preflight passed for sandbox account {owner}, region {region}.")


if __name__ == "__main__":
    main()
