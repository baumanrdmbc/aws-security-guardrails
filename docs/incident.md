# Incident replay

**Question:** Can a delayed or repeated compliance event cause an unnecessary change?

1. Open the [sample EventBridge payload](../examples/noncompliant.json). Its `NON_COMPLIANT` evaluation identifies a bucket and a rule. It does not specify which flag is wrong.
2. Run `make simulate`. The first S3 read returns three enabled flags and one disabled flag. The code restores all four, reads them back, logs the before/after values and sends a notification.
3. The script delivers the same event ID again. This time the first read sees all four enabled. The handler reports `already_compliant`. Across two deliveries the simulated bucket records one write and the simulated subscriber receives two alerts.

![Before and after S3 control values from the captured local run](replay.png)

The image shows the local fixture. The [complete replay transcript](replay.txt) contains the JSON emitted by the same Python function used by Lambda. It was captured with in-memory clients. AWS deployment, a CloudWatch invocation and email delivery require a separate live run.

## Collect live evidence

Establish a healthy baseline with `make verify`. Keep the sandbox empty and the account-level protection enabled. In an authorized sandbox exercise, capture the designated bucket's settings before the exercise, the Config rule's evaluation timeline, the Lambda log with event ID, and the restored settings. An email confirms SNS delivery. Check the evaluation timestamps: AWS Config and CloudWatch are asynchronous.

```sh
bucket=$(terraform output -raw sandbox_bucket)
region=$(terraform output -raw region)
aws s3api get-public-access-block --bucket "$bucket" --region "$region"
aws logs tail "$(terraform output -raw log_group)" --region "$region" --since 1h
make verify
```

Record observed timestamps and actual flags before adding live evidence. Keep account IDs, email addresses and raw Terraform state out of public screenshots.
