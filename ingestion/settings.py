import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """All configuration comes from environment variables (see .env.example)."""

    warehouse_dsn: str
    s3_endpoint: str | None
    s3_bucket: str
    s3_access_key: str
    s3_secret_key: str
    s3_region: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            warehouse_dsn=os.environ["WAREHOUSE_DSN"],
            # Empty means AWS S3. A URL means an S3-compatible store (SeaweedFS in docker compose).
            s3_endpoint=os.environ.get("LANDING_S3_ENDPOINT") or None,
            s3_bucket=os.environ["LANDING_S3_BUCKET"],
            s3_access_key=os.environ["LANDING_S3_ACCESS_KEY"],
            s3_secret_key=os.environ["LANDING_S3_SECRET_KEY"],
            s3_region=os.environ.get("LANDING_S3_REGION", "eu-central-1"),
        )
