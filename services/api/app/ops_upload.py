"""Upload a backup set to S3-compatible storage (requires the `s3` extra). Used by ops/backup.sh."""

import sys
from pathlib import Path


def main() -> None:
    import boto3

    from app.core.config import get_settings

    src, bucket, stamp = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    s = get_settings()
    client = boto3.client("s3", endpoint_url=s.s3_endpoint_url, region_name=s.s3_region)
    for f in sorted(src.iterdir()):
        client.upload_file(
            str(f), bucket, f"honeish/{stamp}/{f.name}", ExtraArgs={"ServerSideEncryption": "AES256"}
        )
    print(f"uploaded {stamp} to s3://{bucket}/honeish/")


if __name__ == "__main__":
    main()
