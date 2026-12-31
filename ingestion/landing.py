"""Landing zone in S3: every version of every file, compressed but otherwise untouched."""

import gzip

import boto3
from botocore.exceptions import ClientError

from ingestion.settings import Settings


class Landing:
    def __init__(self, settings: Settings):
        self.bucket = settings.s3_bucket
        self.s3 = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )

    def ensure_bucket(self) -> None:
        try:
            self.s3.head_bucket(Bucket=self.bucket)
        except ClientError as error:
            if error.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            self.s3.create_bucket(
                Bucket=self.bucket,
                CreateBucketConfiguration={"LocationConstraint": self.s3.meta.region_name},
            )

    def write(self, key: str, content: bytes) -> None:
        # One put is atomic: a reader sees the whole object or nothing.
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=gzip.compress(content, 6, mtime=0))

    def read(self, key: str) -> bytes:
        return gzip.decompress(self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read())
