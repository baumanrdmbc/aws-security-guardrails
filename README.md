# AWS security guardrails

A sandbox bucket has four S3 Block Public Access settings. This lab checks those settings at two points: Checkov reads proposed Terraform changes in GitHub, and a Lambda function repairs the bucket when AWS Config reports a noncompliant evaluation. The function can change the public-access block on exactly one bucket.

```mermaid
flowchart TD
    PR["Terraform pull request"] --> Scan["Checkov"]
    Scan --> Result["Pass or fail in GitHub"]
    S3["Sandbox S3 bucket"] --> Config["AWS Config evaluation"]
    Config --> Event["EventBridge"]
    Event --> Repair["Lambda reads current settings"]
    Repair --> S3
    Repair --> SNS["SNS email alert"]
```

## Start in GitHub

Open the [one-line pull request exercise](https://github.com/baumanrdmbc/aws-security-guardrails/pull/2). Its first commit changes one setting on the sandbox bucket. Compare the [initial check run](https://github.com/baumanrdmbc/aws-security-guardrails/actions/runs/46990950854) with the checks on the corrected commit.

For subsequent changes, open **Actions → Guardrails**. **S3 policy gate** runs four flag checks and a fifth check that requires a block resource on each bucket. For example, `CKV_AWS_54` identifies `block_public_policy = false`. **Terraform and remediation tests** validates the Terraform and replays the handler with a simulated S3 response. Neither job has AWS credentials. The scanner uses its bundled rules in a container with networking disabled.

## Replay the incident on your computer

From the repo in Ubuntu or WSL, run:

```sh
make simulate
```

This step needs only Python 3 and Make. The [input event](examples/noncompliant.json) targets a fictional account and one bucket. The script starts with the bucket's `BlockPublicPolicy` flag disabled, sends the same event twice, and prints the flags and handler logs. The [incident walkthrough](docs/incident.md) includes the captured output. Run `python3 -m unittest discover -s tests` for the error paths.

## Deploy in a disposable AWS account

Use an unused AWS region with all four **account-level** S3 public-access settings enabled. The lab leaves those account settings under the account owner's control. The recorder records S3 bucket configuration items across the region. The rule and repair are limited to the demo bucket.

Install Terraform 1.12.2, Docker, AWS CLI v2, Make and Python 3. Configure sandbox credentials and confirm the identity with `aws sts get-caller-identity`. In your local terminal set:

```sh
export TF_VAR_sandbox_account_id="$(aws sts get-caller-identity --query Account --output text)"
export TF_VAR_alert_email="your-address@example.com"
# Ohio is the default.
make deploy
```

`make deploy` runs Checkov, builds a saved Terraform plan, checks the account protections and existing regional services, and asks you to approve that plan. Confirm the SNS subscription from your email. Run `make verify` after Config delivers its first evaluation. It checks the account and bucket settings, the Config evaluation, and the confirmed subscription. This check establishes the healthy baseline. Live repair requires observing a later finding and Lambda invocation.

The optional `TF_VAR_enable_security_services=true` adds a GuardDuty detector and Security Hub CSPM in that region. Neither service triggers the S3 repair. Default Security Hub standards are disabled for this narrow exercise. Use a dedicated account and region. Preflight stops if the plan would create a service already in use.

## Cost and teardown

The base design uses metered services. For a low-traffic Ohio sandbox, an illustrative one-hour exercise with **10 configuration items and 10 first-tier rule evaluations** accounts for about **$0.04 in AWS Config charges**. At that same volume every hour for 730 hours the Config portion would be **$29.20/month**. A month with only those original ten items and ten evaluations would still have roughly $0.04 in Config charges. S3 storage and requests, Lambda, SNS and CloudWatch Logs add usage-based charges. Actual item and evaluation counts depend on the account. Optional security services have separate pricing.

Run `make cost` with a configured Infracost CLI for its supported estimate. Compare the skipped and usage-based items against current regional prices. The example above is a calculation, not a measured AWS bill. [AWS Config rates](https://aws.amazon.com/config/pricing/) · [GuardDuty rates](https://aws.amazon.com/guardduty/pricing/) · [Security Hub rates](https://aws.amazon.com/security-hub/pricing/)

Run `make destroy` from the same directory with the same credentials and variables. The dedicated Config delivery bucket and its lab history are deleted on teardown. The sandbox bucket must be empty. Check `terraform state list` after destroy. If an operation is interrupted, keep the state and rerun from the same directory.

[Design decisions](DECISIONS.md) · [Managed Config rule](https://docs.aws.amazon.com/config/latest/developerguide/s3-bucket-level-public-access-prohibited.html) · [Config event format](https://docs.aws.amazon.com/config/latest/developerguide/example-config-rule-compliance-notification.html)
