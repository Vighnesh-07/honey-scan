# HoneyScan — System Architecture

## Pipeline Overview

```mermaid
flowchart TD
    A[👤 User\nUploads File] -->|Browser / CLI| B[📦 S3 Drop Zone\nhoneyscan-dropzone]
    B -->|s3:ObjectCreated event| C[⚡ hash-scan Lambda\nPython 3.13]
    C -->|SHA-256 hash only| D[🔍 VirusTotal API v3\n74 Engines]
    D -->|detection count| C
    C -->|JSON payload| E{🔀 Step Functions\nState Machine}

    E -->|detections > 0\nTHREAT| F[🔒 quarantine-lambda]
    E -->|detections = 0\nCLEAN| G[✅ S3 Safe Production\nhoneyscan-safe]

    F --> H[🗄️ S3 Quarantine\nDeny-All Policy\nVersioning ON]
    F --> I[📧 SNS Alert\nEmail to Admin]
    F --> J[📋 DynamoDB\nForensic Log]

    G --> K[📋 DynamoDB\nForensic Log]

    style H fill:#ff6b6b,color:#fff,stroke:#cc0000
    style G fill:#51cf66,color:#fff,stroke:#2f9e44
    style E fill:#339af0,color:#fff,stroke:#1971c2
    style J fill:#845ef7,color:#fff,stroke:#5f3dc4
    style K fill:#845ef7,color:#fff,stroke:#5f3dc4
```

## IAM Least-Privilege Map

```mermaid
graph LR
    subgraph Roles
        R1[honeyscan-hashscan-lambda-role]
        R2[honeyscan-quarantine-lambda-role]
        R3[honeyscan-stepfunctions-role]
    end

    subgraph Permissions
        P1[s3:GetObject\ndropzone only]
        P2[states:StartExecution]
        P3[s3:PutObject\nquarantine only]
        P4[s3:DeleteObject\ndropzone only]
        P5[dynamodb:PutItem]
        P6[sns:Publish]
        P7[lambda:InvokeFunction]
        P8[s3:CopyObject\ns3:PutObject\ns3:DeleteObject]
    end

    R1 --> P1
    R1 --> P2
    R2 --> P3
    R2 --> P4
    R3 --> P5
    R3 --> P6
    R3 --> P7
    R3 --> P8
```

## Step Functions State Machine

```mermaid
stateDiagram-v2
    [*] --> EvaluateThreat
    EvaluateThreat --> QuarantineFile : detections > 0
    EvaluateThreat --> MoveToSafe : detections = 0

    QuarantineFile --> LogThreatToDB
    LogThreatToDB --> SendAlertEmail
    SendAlertEmail --> ThreatHandled
    ThreatHandled --> [*]

    MoveToSafe --> DeleteFromDropzone
    DeleteFromDropzone --> LogCleanToDB
    LogCleanToDB --> FileApproved
    FileApproved --> [*]
```

## DynamoDB Schema

| Attribute | Type | Description |
|---|---|---|
| `sha256` | String (PK) | SHA-256 fingerprint of the file |
| `timestamp` | String (SK) | ISO 8601 scan timestamp |
| `filename` | String | Original filename |
| `bucket` | String | Source bucket name |
| `detections` | Number | Malicious engine count |
| `total_engines` | Number | Total engines that responded |
| `vt_verdict` | String | `malicious`, `clean`, or `unknown` |
| `action_taken` | String | `QUARANTINED` or `APPROVED` |

## API Gateway Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/stats` | GET | Total scans, approved, quarantined, threat rate |
| `/logs` | GET | All DynamoDB forensic entries (latest first) |
| `/buckets` | GET | Live file listing — safe and quarantine S3 |
| `/status` | GET | Recent Step Functions execution history |
| `/upload` | POST | Generate presigned S3 URL for direct upload |

## Security Properties

| Property | Value |
|---|---|
| File bytes sent externally | ❌ Never |
| Hash bytes sent to VirusTotal | ✅ SHA-256 only (64 chars) |
| Quarantine bucket public access | ❌ Blocked |
| Quarantine bucket Deny-All policy | ✅ Active |
| Quarantine bucket versioning | ✅ Enabled |
| DynamoDB records deletable | ❌ Never deleted |
| Lambda roles use AdministratorAccess | ❌ Scoped least-privilege |
| NIST 800-61 phases automated | ✅ Containment, Eradication, Documentation |
