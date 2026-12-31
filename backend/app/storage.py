import os
from asyncio import to_thread

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, Response
from fastapi.responses import RedirectResponse


def storage_ready() -> bool:
    endpoint = os.getenv("R2_ENDPOINT_URL", "")
    return (
        endpoint.startswith("https://") and "ACCOUNT_ID" not in endpoint
        and all(os.getenv(name) for name in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"))
    )


def _object_url(key: str, content: bytes | None, mime: str = "application/pdf") -> str:
    try:
        client = boto3.client(
            "s3", endpoint_url=os.environ["R2_ENDPOINT_URL"], region_name="auto",
            aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
            config=Config(signature_version="s3v4", connect_timeout=5, read_timeout=10),
        )
        params = {"Bucket": os.environ["R2_BUCKET_NAME"], "Key": key}
        if content is not None:
            client.put_object(**params, Body=content, ContentType=mime, CacheControl="private, no-store",
                              ContentDisposition="attachment" if key.startswith("public/") and mime == "application/pdf" else "inline")
        else:
            metadata = client.head_object(**params)
            if not metadata["ContentLength"] or metadata.get("ContentType") != mime:
                raise HTTPException(422, "Upload a non-empty file with the correct content type.")
        return client.generate_presigned_url("get_object", Params=params, ExpiresIn=300)
    except (BotoCoreError, ClientError, ValueError) as exc:
        raise HTTPException(503, "The requested file is unavailable.") from exc


async def private_pdf(key: str, content: bytes | None = None) -> Response:
    headers = {"Cache-Control": "private, no-store"}
    if storage_ready():
        return RedirectResponse(await to_thread(_object_url, key, content), headers=headers)
    if content is None:
        raise HTTPException(503, "Private PDF storage is not configured.")
    headers["Content-Disposition"] = f'attachment; filename="{key.rsplit("/", 1)[-1]}"'
    return Response(content, media_type="application/pdf", headers=headers)
