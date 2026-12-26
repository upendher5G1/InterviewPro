"""Private object storage. Files live behind authenticated download views and are never exposed by a public URL.

Backend selection happens in settings: the local filesystem by default, or any S3-compatible bucket
(AWS S3, Cloudflare R2, MinIO) when AWS_STORAGE_BUCKET_NAME is set. Application code only uses Django's storage API.
"""
from django.core.files.storage import storages


def private_storage():
    return storages["private"]
