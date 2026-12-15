"""Report storage: S3 when RESULTS_BUCKET is set, in-memory otherwise (local dev, tests)."""
import json
import os

_memory: dict[str, dict] = {}


def _bucket() -> str | None:
    return os.environ.get("RESULTS_BUCKET") or None


def put_report(report_id: str, report: dict) -> None:
    bucket = _bucket()
    if not bucket:
        _memory[report_id] = report
        return
    import boto3

    boto3.client("s3").put_object(
        Bucket=bucket,
        Key=f"reports/{report_id}.json",
        Body=json.dumps(report).encode(),
        ContentType="application/json",
        ServerSideEncryption="AES256",
    )


def get_report(report_id: str) -> dict | None:
    bucket = _bucket()
    if not bucket:
        return _memory.get(report_id)
    import boto3
    from botocore.exceptions import ClientError

    try:
        obj = boto3.client("s3").get_object(Bucket=bucket, Key=f"reports/{report_id}.json")
    except ClientError as e:
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise
    return json.loads(obj["Body"].read())
