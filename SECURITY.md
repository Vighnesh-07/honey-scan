# Security Policy

## Overview

HoneyScan is a security-focused project. We take the security of this codebase seriously.

## Supported Versions

| Version | Supported |
|---|---|
| main branch | ✅ |

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please do **not** open a public GitHub issue.

Instead, report it privately by emailing the maintainer directly. Include:

- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

We will acknowledge receipt within 48 hours and aim to resolve critical issues within 7 days.

## Security Design Notes

### What this project does NOT do

- **Does not store raw file bytes** — Only SHA-256 hashes are retained and submitted to VirusTotal
- **Does not expose quarantined files** — The quarantine S3 bucket has a Deny-All IAM policy
- **Does not use root AWS credentials** — All operations use scoped IAM execution roles
- **Does not log API keys** — VirusTotal API key is stored in Lambda environment variables (encrypted at rest)

### VirusTotal API Key

The `VT_API_KEY` environment variable must never be committed to this repository.
It is passed at deploy time via `sam deploy --guided` and stored encrypted in Lambda.

### AWS Credentials

Never commit `.aws/` directories, `aws-credentials` files, or any file containing
`aws_access_key_id` or `aws_secret_access_key` to this repository.

The `.gitignore` file in this repository explicitly excludes these files.

## Security Checklist for Deployment

Before deploying to production, verify:

- [ ] VirusTotal API key is set via environment variable — not hardcoded
- [ ] All S3 buckets have public access blocked
- [ ] Quarantine bucket has Deny-All bucket policy applied
- [ ] Each Lambda function uses its scoped execution role
- [ ] SAM template does not contain any hardcoded credentials
- [ ] `samconfig.toml` is excluded from version control (contains account IDs)
