import boto3
import hashlib
import requests
import os
import json
import logging
from urllib.parse import unquote_plus

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    s3 = boto3.client('s3')
    sf = boto3.client('stepfunctions')

    record = event['Records'][0]['s3']
    bucket = record['bucket']['name']

    # URL-decode the key — S3 encodes special chars like & % + spaces
    # e.g. "SS%26P_file.docx" becomes "SS&P_file.docx"
    key  = unquote_plus(record['object']['key'])
    size = record['object'].get('size', 0)

    logger.info(f"Processing: s3://{bucket}/{key} ({size} bytes)")

    # SHA-256 hash
    try:
        obj    = s3.get_object(Bucket=bucket, Key=key)
        sha256 = hashlib.sha256(obj['Body'].read()).hexdigest()
        logger.info(f"SHA-256: {sha256}")
    except Exception as e:
        logger.error(f"Failed to read S3 object: {e}")
        raise

    # VirusTotal lookup
    api_key = os.environ['VT_API_KEY']
    headers = {"x-apikey": api_key}
    vt_url  = f"https://www.virustotal.com/api/v3/files/{sha256}"

    try:
        resp = requests.get(vt_url, headers=headers, timeout=10)

        if resp.status_code == 404:
            logger.info("Hash not found in VirusTotal — treating as clean")
            detections    = 0
            total_engines = 0
            vt_verdict    = "unknown"
        elif resp.status_code == 200:
            data          = resp.json()
            stats         = data['data']['attributes']['last_analysis_stats']
            detections    = stats.get('malicious', 0)
            total_engines = sum(stats.values())
            vt_verdict    = "malicious" if detections > 0 else "clean"
            logger.info(f"VT result: {detections}/{total_engines} engines flagged")
        else:
            logger.error(f"VirusTotal API error: {resp.status_code}")
            raise Exception(f"VirusTotal returned status {resp.status_code}")

    except requests.exceptions.Timeout:
        logger.error("VirusTotal API timed out")
        raise

    payload = {
        "sha256":        sha256,
        "key":           key,
        "bucket":        bucket,
        "size":          size,
        "detections":    detections,
        "total_engines": total_engines,
        "vt_verdict":    vt_verdict
    }

    logger.info(f"Sending to Step Functions: {json.dumps(payload)}")

    sf.start_execution(
        stateMachineArn=os.environ['STATE_MACHINE_ARN'],
        input=json.dumps(payload)
    )

    return payload