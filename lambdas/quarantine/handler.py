import boto3
import os
import logging
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    s3 = boto3.client('s3')

    src_bucket  = event['bucket']
    key         = event['key']
    sha256      = event['sha256']
    detections  = event['detections']
    vt_verdict  = event['vt_verdict']
    dest_bucket = os.environ['QUARANTINE_BUCKET']

    logger.info(f"THREAT CONFIRMED — Quarantining: s3://{src_bucket}/{key}")
    logger.info(f"SHA-256: {sha256} | Detections: {detections} | Verdict: {vt_verdict}")

    # --- Copy file to quarantine bucket with forensic metadata tags ---
    try:
        s3.copy_object(
            CopySource={'Bucket': src_bucket, 'Key': key},
            Bucket=dest_bucket,
            Key=key,
            TaggingDirective='REPLACE',
            Tagging=(
                f"sha256={sha256}"
                f"&detections={detections}"
                f"&vt_verdict={vt_verdict}"
                f"&quarantine_time={datetime.now(timezone.utc).isoformat()}"
                f"&original_bucket={src_bucket}"
            )
        )
        logger.info(f"File copied to quarantine: s3://{dest_bucket}/{key}")
    except Exception as e:
        logger.error(f"Failed to copy to quarantine: {e}")
        raise

    # --- Delete original from dropzone ---
    try:
        s3.delete_object(Bucket=src_bucket, Key=key)
        logger.info(f"Original deleted from dropzone: s3://{src_bucket}/{key}")
    except Exception as e:
        logger.error(f"Failed to delete from dropzone: {e}")
        raise

    return {
        "status":           "quarantined",
        "key":              key,
        "quarantine_bucket": dest_bucket,
        "sha256":           sha256
    }
