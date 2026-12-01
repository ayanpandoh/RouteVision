"""Cloudflare R2 (S3-compatible) helpers: per-user object keys and short-lived presigned URLs.
Uploads go straight from the browser to R2; the signature binds the declared Content-Length, and the worker re-validates the real file."""
from __future__ import annotations
import os, re
from .limits import Limits

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
UUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
TTL_UPLOAD_S, TTL_DOWNLOAD_S = 600, 900

def upload_key(user_id: str, sha256: str) -> str:
    if not UUID_RE.match(user_id) or not SHA_RE.match(sha256):
        raise ValueError("invalid user id or checksum")
    return f"uploads/{user_id}/{sha256}.mp4"

def result_key(user_id: str, job_id: str) -> str:
    if not UUID_RE.match(user_id) or not UUID_RE.match(job_id):
        raise ValueError("invalid id")
    return f"results/{user_id}/{job_id}.json.gz"

def owns(user_id: str, key: str) -> bool:
    """A user may only touch keys under their own prefix (blocks path traversal and cross-user access)."""
    return bool(UUID_RE.match(user_id)) and (key.startswith(f"uploads/{user_id}/") or key.startswith(f"results/{user_id}/")) and ".." not in key

def client(env=os.environ):
    import boto3
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=f"https://{env['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com", aws_access_key_id=env["R2_ACCESS_KEY_ID"],
                        aws_secret_access_key=env["R2_SECRET_ACCESS_KEY"], region_name="auto", config=Config(signature_version="s3v4"))

def presign_put(s3, bucket: str, key: str, size: int, limits: Limits, content_type: str = "video/mp4") -> str:
    if not (0 < size <= limits.max_bytes):
        raise ValueError(f"file must be between 1 byte and {limits.max_bytes // (1024 * 1024)} MB")
    return s3.generate_presigned_url("put_object", Params={"Bucket": bucket, "Key": key, "ContentType": content_type, "ContentLength": size}, ExpiresIn=TTL_UPLOAD_S)

def presign_get(s3, bucket: str, key: str) -> str:
    return s3.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=TTL_DOWNLOAD_S)

def presign_result_put(s3, bucket: str, key: str) -> str:
    return s3.generate_presigned_url("put_object", Params={"Bucket": bucket, "Key": key, "ContentType": "application/json", "ContentEncoding": "gzip"}, ExpiresIn=TTL_UPLOAD_S)

def delete_user_objects(s3, bucket: str, user_id: str) -> int:
    n = 0
    for prefix in (f"uploads/{user_id}/", f"results/{user_id}/"):
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            keys = [{"Key": o["Key"]} for o in page.get("Contents", [])]
            if keys:
                s3.delete_objects(Bucket=bucket, Delete={"Objects": keys}); n += len(keys)
    return n
