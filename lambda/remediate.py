"""Restore the four public-access controls on one designated S3 sandbox bucket."""
import json
import os

FLAGS = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
REQUIRED = dict.fromkeys(FLAGS, True)


def read_flags(s3, request):
    try:
        response = s3.get_public_access_block(**request)
    except s3.exceptions.ClientError as exc:
        if exc.response["Error"]["Code"] != "NoSuchPublicAccessBlockConfiguration":
            raise
        return {}
    return response["PublicAccessBlockConfiguration"]


def matches(event, env):
    detail = event.get("detail") or {}
    return (
        event.get("source") == "aws.config"
        and event.get("detail-type") == "Config Rules Compliance Change"
        and event.get("account") == env["OWNER"]
        and event.get("region") == env["AWS_REGION"]
        and detail.get("configRuleName") == env["RULE_NAME"]
        and detail.get("resourceType") == "AWS::S3::Bucket"
        and detail.get("resourceId") == env["TARGET_BUCKET"]
        and (detail.get("newEvaluationResult") or {}).get("complianceType") == "NON_COMPLIANT"
    )


def process(event, env, s3, sns):
    if not matches(event, env):
        return {"outcome": "ignored"}

    request = {"Bucket": env["TARGET_BUCKET"], "ExpectedBucketOwner": env["OWNER"]}
    before = read_flags(s3, request)
    after = before
    outcome = "already_compliant"
    if any(before.get(flag) is not True for flag in FLAGS):
        s3.put_public_access_block(**request, PublicAccessBlockConfiguration=REQUIRED)
        after = read_flags(s3, request)
        if any(after.get(flag) is not True for flag in FLAGS):
            raise RuntimeError("S3 has not confirmed the four required controls")
        outcome = "restored"

    report = {"event_id": event["id"], "bucket": request["Bucket"],
              "outcome": outcome, "before": before, "after": after}
    message = json.dumps(report, sort_keys=True)
    print(message)
    # Alert on every accepted finding. A retry after an SNS error must still send.
    sns.publish(TopicArn=env["TOPIC_ARN"], Subject=f"S3 sandbox: {outcome}", Message=message)
    return report


def handler(event, context):
    import boto3
    return process(event, os.environ, boto3.client("s3"), boto3.client("sns"))
