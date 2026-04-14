import boto3
import json
import os
import logging
from datetime import datetime

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3        = boto3.client('s3')
dynamodb  = boto3.client('dynamodb')
sf        = boto3.client('stepfunctions')

DROPZONE   = os.environ['DROPZONE_BUCKET']
SAFE       = os.environ['SAFE_BUCKET']
QUARANTINE = os.environ['QUARANTINE_BUCKET']
TABLE      = os.environ['DYNAMO_TABLE']
SM_ARN     = os.environ['STATE_MACHINE_ARN']

HEADERS = {
    "Access-Control-Allow-Origin":  "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    "Content-Type": "application/json"
}

def resp(status, body):
    return {"statusCode": status, "headers": HEADERS, "body": json.dumps(body)}

def lambda_handler(event, context):
    method = event.get("httpMethod", "")
    path   = event.get("path", "")

    if method == "OPTIONS":
        return resp(200, {})

    if method == "POST" and path == "/upload":
        return handle_upload(event)
    if method == "GET"  and path == "/logs":
        return handle_logs()
    if method == "GET"  and path == "/status":
        return handle_status(event)
    if method == "GET"  and path == "/buckets":
        return handle_buckets()
    if method == "GET"  and path == "/stats":
        return handle_stats()

    return resp(404, {"error": "Route not found"})


def handle_upload(event):
    """Generate a presigned URL for direct S3 upload."""
    try:
        body     = json.loads(event.get("body", "{}"))
        filename = body.get("filename", "unknown")
        filetype = body.get("filetype", "application/octet-stream")

        # Sanitize filename
        safe_name = filename.replace(" ", "_").replace("/", "_")
        key       = f"uploads/{safe_name}"

        url = s3.generate_presigned_url(
            "put_object",
            Params={
                "Bucket":      DROPZONE,
                "Key":         key,
                "ContentType": filetype
            },
            ExpiresIn=300  # 5 minutes
        )

        return resp(200, {"url": url, "key": key, "filename": safe_name})

    except Exception as e:
        logger.error(f"Upload error: {e}")
        return resp(500, {"error": str(e)})


def handle_logs(event=None):
    """Fetch all forensic log entries from DynamoDB."""
    try:
        result = dynamodb.scan(
            TableName=TABLE,
            Limit=50
        )

        items = []
        for item in result.get("Items", []):
            items.append({
                "filename":      item.get("filename",      {}).get("S", "—"),
                "sha256":        item.get("sha256",        {}).get("S", "—"),
                "vt_verdict":    item.get("vt_verdict",    {}).get("S", "—"),
                "action_taken":  item.get("action_taken",  {}).get("S", "—"),
                "detections":    item.get("detections",    {}).get("N", "0"),
                "total_engines": item.get("total_engines", {}).get("N", "0"),
                "timestamp":     item.get("timestamp",     {}).get("S", "—"),
                "bucket":        item.get("bucket",        {}).get("S", "—"),
            })

        # Sort by timestamp descending
        items.sort(key=lambda x: x["timestamp"], reverse=True)
        return resp(200, {"logs": items, "count": len(items)})

    except Exception as e:
        logger.error(f"Logs error: {e}")
        return resp(500, {"error": str(e)})


def handle_status(event):
    """Get recent Step Functions executions."""
    try:
        result = sf.list_executions(
            stateMachineArn=SM_ARN,
            maxResults=10
        )

        executions = []
        for ex in result.get("executions", []):
            executions.append({
                "name":      ex["name"],
                "status":    ex["status"],
                "startDate": ex["startDate"].isoformat()
            })

        return resp(200, {"executions": executions})

    except Exception as e:
        logger.error(f"Status error: {e}")
        return resp(500, {"error": str(e)})


def handle_buckets():
    """List files in safe and quarantine buckets."""
    try:
        def list_bucket(bucket):
            result = s3.list_objects_v2(Bucket=bucket)
            files  = []
            for obj in result.get("Contents", []):
                files.append({
                    "key":           obj["Key"],
                    "size":          obj["Size"],
                    "last_modified": obj["LastModified"].isoformat()
                })
            return files

        return resp(200, {
            "safe":       list_bucket(SAFE),
            "quarantine": list_bucket(QUARANTINE)
        })

    except Exception as e:
        logger.error(f"Buckets error: {e}")
        return resp(500, {"error": str(e)})


def handle_stats():
    """Dashboard summary counts."""
    try:
        logs_resp = dynamodb.scan(TableName=TABLE)
        items     = logs_resp.get("Items", [])

        total      = len(items)
        quarantined = sum(1 for i in items if i.get("action_taken", {}).get("S") == "QUARANTINED")
        approved   = sum(1 for i in items if i.get("action_taken", {}).get("S") == "APPROVED")

        return resp(200, {
            "total":       total,
            "quarantined": quarantined,
            "approved":    approved,
            "threat_rate": round((quarantined / total * 100), 1) if total > 0 else 0
        })

    except Exception as e:
        logger.error(f"Stats error: {e}")
        return resp(500, {"error": str(e)})
