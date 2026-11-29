import logging
import uuid

import boto3
from botocore.client import BaseClient
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings

logger = logging.getLogger("pathpilot.storage")


class PrivateObjectStorage:
    """Server-side private S3/MinIO wrapper ensuring UUID keys and private ACLs."""

    def __init__(self, *, client: BaseClient | None = None) -> None:
        self._injected_client = client

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(
            self._injected_client is not None
            or (settings.s3_endpoint_url and settings.s3_access_key and settings.s3_secret_key)
        )

    def _client(self) -> BaseClient:
        if self._injected_client is not None:
            return self._injected_client
        settings = get_settings()
        return boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )

    def upload_private_pdf(self, user_id: uuid.UUID, content: bytes) -> str | None:
        """Upload PDF bytes using an opaque UUID object key when S3 is configured."""
        if not self.is_configured():
            return None
        settings = get_settings()
        key = f"resumes/{user_id}/{uuid.uuid4().hex}.pdf"
        client = self._client()
        try:
            client.put_object(
                Bucket=settings.s3_bucket,
                Key=key,
                Body=content,
                ContentType="application/pdf",
            )
            return key
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Private S3 upload unavailable; continuing ephemerally: %s", exc)
            return None

    def delete_object(self, storage_key: str) -> None:
        """Delete an opted-in private resume object if storage is configured."""
        if not storage_key or not self.is_configured():
            return
        settings = get_settings()
        client = self._client()
        try:
            client.delete_object(Bucket=settings.s3_bucket, Key=storage_key)
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Failed to delete S3 object %s: %s", storage_key, exc)
