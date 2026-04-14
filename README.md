# 🍯 HoneyScan — Serverless Malware Triage Pipeline

<div align="center">

![AWS](https://img.shields.io/badge/AWS-Serverless-FF9900?style=for-the-badge&logo=amazon-aws&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Live-brightgreen?style=for-the-badge)

**An event-driven, serverless security pipeline that automatically intercepts, scans, and quarantines malicious file uploads in real-time — with zero human intervention.**

[Architecture](#architecture) · [Features](#features) · [Quick Deploy](#quick-deploy) · [Demo](#demo) · [Tech Stack](#tech-stack)

</div>

---

## The Problem

Every cloud application accepts file uploads. Almost none of them scan for malware before the file touches production storage. The window between upload and detection is where attacks happen.

**HoneyScan closes that window to under 3 seconds.**

---

## Features

- **Automated triage** — Every uploaded file is automatically hashed, scanned, and routed without human intervention
- **74-engine consensus** — VirusTotal API v3 queries 74 antivirus engines simultaneously, not just one
- **Hash-first privacy** — Only the SHA-256 fingerprint is sent to VirusTotal — raw file bytes never leave your AWS environment
- **Physical isolation** — Threat files are moved to a locked S3 quarantine bucket with a Deny-All IAM policy
- **Immutable forensic log** — Every scan result is permanently written to DynamoDB for post-incident audits
- **Real-time alerts** — Administrator email dispatched via SNS within seconds of any threat detection
- **Live dashboard** — Web UI with drag-and-drop upload, real-time scan status, and forensic log viewer
- **Zero idle cost** — 100% serverless — costs nothing when no files are being processed
- **One-command deploy** — Entire infrastructure reproduced with `sam deploy`

---

## Architecture

```
┌─────────────┐     S3 Event      ┌──────────────────┐     JSON Payload
│  User Upload │ ──────────────▶  │  hash-scan Lambda │ ──────────────────┐
│  (Browser)   │                  │  SHA-256 + VT API │                   ▼
└─────────────┘                   └──────────────────┘        ┌─────────────────────┐
                                                               │   Step Functions    │
                                                               │   State Machine     │
                                                               └────────┬────────────┘
                                                                        │
                                              ┌─────────────────────────┼──────────────────────┐
                                              │ detections > 0          │                      │ detections = 0
                                              ▼                         │                      ▼
                                   ┌──────────────────┐                 │           ┌─────────────────────┐
                                   │ quarantine-lambda │                 │           │  S3 Safe Production │
                                   └────────┬─────────┘                 │           └──────────┬──────────┘
                                            │                           │                       │
                              ┌─────────────┼──────────────┐           │           ┌───────────┘
                              ▼             ▼              ▼            │           ▼
                     ┌──────────────┐  ┌────────┐  ┌──────────┐        │   ┌──────────────┐
                     │ S3 Quarantine│  │   SNS  │  │ DynamoDB │        └──▶│   DynamoDB   │
                     │  (Locked)    │  │ Alert  │  │   Log    │            │     Log      │
                     └──────────────┘  └────────┘  └──────────┘            └──────────────┘
```

### AWS Services

| Service | Role |
|---|---|
| **Amazon S3** | 3-tier storage — dropzone, safe production, quarantine (Deny-All policy) |
| **AWS Lambda** | SHA-256 hashing, VirusTotal API, quarantine operations, REST API backend |
| **AWS Step Functions** | Orchestration — evaluates verdict, routes file to correct branch |
| **Amazon DynamoDB** | Immutable forensic log — all-time scan history |
| **Amazon SNS** | Real-time security alert emails on threat detection |
| **Amazon API Gateway** | REST API for dashboard — 5 endpoints |
| **AWS IAM** | Least-privilege execution roles for every component |
| **AWS SAM** | Infrastructure as Code — one-command full deployment |
| **VirusTotal API v3** | 74-engine malware consensus scoring |

---

## Quick Deploy

### Prerequisites

- AWS Account with CLI configured (`aws configure`)
- AWS SAM CLI (`sam --version`)
- Python 3.8+
- VirusTotal free API key — [get one here](https://www.virustotal.com)

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/honey-scan.git
cd honey-scan
```

### 2. Build

```bash
sam build
```

### 3. Deploy

```bash
sam deploy --guided
```

When prompted:
```
Stack name:          honeyscan-pipeline
Region:              us-east-1
VirusTotalApiKey:    [your VirusTotal API key]
AlertEmail:          [your email address]
Confirm changeset:   y
```

### 4. Confirm SNS subscription

Check your email and click the confirmation link from AWS.

### 5. Test it

```bash
# Upload a clean file
aws s3 cp tests/clean_test.txt s3://honeyscan-dropzone-YOUR_ACCOUNT_ID/clean_test.txt

# Upload the EICAR threat test file
aws s3 cp tests/eicar_test.txt s3://honeyscan-dropzone-YOUR_ACCOUNT_ID/eicar_test.txt
```

Check the forensic log:

```bash
aws dynamodb scan --table-name HoneyScanForensicLog \
    --query "Items[*].{file:filename.S,verdict:vt_verdict.S,action:action_taken.S,detections:detections.N}" \
    --output table
```

---

## Demo

### Clean File → Approved

```
Upload: clean_business_doc.docx
SHA-256: 060f289611f1a114bb78492f89ab59ff...
VirusTotal: 0/0 engines (unknown — hash not in database)
Action: APPROVED → moved to safe-production bucket
DynamoDB: action_taken = APPROVED
Time: ~2 seconds
```

### EICAR Test File → Quarantined

```
Upload: eicar_test.txt
SHA-256: bcb1cc1dd4b78d13d14e4cfdc029f8c1...
VirusTotal: 4/74 engines flagged → malicious
Action: QUARANTINED → moved to locked quarantine bucket
DynamoDB: action_taken = QUARANTINED
SNS: Security alert email dispatched
Time: ~3 seconds
```

### Forensic Log Output

```
+-------------------------+------------------+-------------+
| file                    | verdict          | action      |
+-------------------------+------------------+-------------+
| clean_test.txt          | unknown          | APPROVED    |
| DevOps_Report.docx      | unknown          | APPROVED    |
| eicar_test.txt          | malicious        | QUARANTINED |
| invoice_Q1_2026.txt     | malicious        | QUARANTINED |
+-------------------------+------------------+-------------+
```

---

## Project Structure

```
honey-scan/
├── frontend/                       # Web interface files
│   └── index.html                  # Main UI for the scanning dashboard
├── iam/                            # AWS IAM Policy and Trust documents (JSON)
│   ├── api_lambda_policy.json      # Permissions for the API Lambda
│   ├── api_role_policy.json        # IAM Role definition for the API
│   ├── dropzone_cors.json          # S3 CORS configuration for file uploads
│   ├── hashscan_role_policy.json   # Permissions for the scanning engine
│   ├── lambda_trust_policy.json    # Trust relationship for Lambda execution
│   ├── quarantine_bucket_policy.json # Access control for the quarantine S3 bucket
│   ├── quarantine_role_policy.json # Permissions for the quarantine logic
│   ├── quarantine_trust_policy.json # Trust relationship for quarantine Role
│   ├── s3_notification.json        # S3 event notification configuration
│   ├── stepfunctions_role_policy.json # Permissions for Step Functions execution
│   ├── stepfunctions_trust_policy.json # Trust relationship for Step Functions
│   ├── ui_bucket_policy.json       # Permissions for the static website bucket
│   ├── ui_public_access.json       # Public access block settings for the UI
│   └── ui_website_config.json      # S3 Website hosting configuration
├── lambdas/                        # AWS Lambda function source code
│   ├── api/                        # Lambda for handling API requests
│   ├── hash_scan/                  # Lambda for malware/hash-based scanning
│   └── quarantine/                 # Lambda for moving flagged files
├── scripts/                        # Automation and setup utilities
│   └── setup_api_gateway.py        # Python script to automate API Gateway creation
├── step_functions/                 # Orchestration definitions
│   └── state_machine.asl.json      # Amazon States Language definition for the scan workflow
├── tests/                          # Test files and mock data
│   ├── HR_Onboarding_Form.txt      # Sample clean file for testing
│   ├── SecureVault_Update_v3.2.1.txt # Sample system file for testing
│   ├── clean_test.txt              # Standard clean file
│   ├── eicar_test.txt              # Standard anti-malware test file (EICAR string)
│   ├── invoice_Q1_2026.txt         # Sample business document for testing
│   ├── mock_s3_event.json          # JSON mock of an S3 PutObject event
│   └── threat_test.txt             # Simulated malicious file
├── .gitignore                      # Specifies files for Git to ignore (secrets, builds)
├── LICENSE                         # Project license information
├── README.md                       # Project documentation
├── SECURITY.md                     # Security reporting and policies
├── architecture.md                 # Detailed architectural documentation
└── template.yaml                   # AWS SAM / CloudFormation infrastructure template
```

---

## Tech Stack

- **Runtime** — Python 3.13
- **AWS Services** — Lambda, S3, Step Functions, DynamoDB, SNS, API Gateway, IAM, SAM
- **Threat Intelligence** — VirusTotal API v3
- **Security Framework** — NIST SP 800-61 Rev. 2 (Incident Response)
- **IaC** — AWS SAM / CloudFormation
- **Frontend** — Vanilla HTML/CSS/JavaScript (no framework)

---

## Security Design

| Principle | Implementation |
|---|---|
| Zero Trust | Every file treated as potentially malicious by default |
| Least Privilege | Each Lambda has a scoped IAM role — nothing more than needed |
| Data Privacy | Only SHA-256 hash submitted to VirusTotal — no raw file bytes |
| Physical Isolation | Quarantine bucket has Deny-All policy except whitelisted IAM ARNs |
| Immutable Audit | DynamoDB forensic log is never modified or deleted |
| Defense in Depth | 74-engine consensus — single engine evasion does not bypass detection |

---

## NIST 800-61 Alignment

| Phase | HoneyScan Implementation |
|---|---|
| **Detection** | VirusTotal 74-engine consensus scoring |
| **Containment** | File moved to locked S3 quarantine bucket |
| **Eradication** | Original deleted from dropzone — cannot reach production |
| **Documentation** | Immutable DynamoDB forensic log with SHA-256 and timestamp |
| **Notification** | SNS email alert dispatched to administrator |

---

## Cost Estimate

| Service | Free Tier | This Project |
|---|---|---|
| Lambda | 1M requests/month | ~100 invocations |
| S3 | 5 GB storage | < 1 GB |
| DynamoDB | 25 GB + 25 WCU/RCU | < 1 MB |
| SNS | 1,000 emails/month | < 10 |
| Step Functions | 4,000 state transitions/month | < 100 |
| API Gateway | 1M calls/month | < 1,000 |

**Estimated monthly cost: $0.00** (well within free tier)

---

## Limitations

- VirusTotal free tier: 4 lookups/minute, 500/day
- Unknown files (not in VT database) are treated as clean — novel malware may not be detected
- Single region deployment (us-east-1)
- No pre-upload file type validation

## Future Enhancements

- SQS buffer queue between S3 trigger and Lambda for burst handling
- Manual review queue for low-confidence verdicts (1–3 engine detections)
- S3 Object Lock (WORM) on quarantine bucket for regulatory compliance
- CloudWatch dashboard for pipeline observability
- Amazon Cognito authentication for the web dashboard
- Multi-region deployment with Route 53 latency routing

---

## References

- [AWS Lambda Developer Guide](https://docs.aws.amazon.com/lambda/)
- [AWS Step Functions Developer Guide](https://docs.aws.amazon.com/step-functions/)
- [VirusTotal API v3 Documentation](https://developers.virustotal.com/reference/overview)
- [NIST SP 800-61 Rev. 2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r2.pdf)
- [AWS SAM Developer Guide](https://docs.aws.amazon.com/serverless-application-model/)

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

<div align="center">
Built with ☁️ on AWS | Cloud Computing Mini Project — Vidyalankar Institute of Technology, AY 2025-26
</div>
