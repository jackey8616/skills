"""Upload the catalog to the bucket, public-read."""
import sys

import boto3


def main(path, dest):
    bucket, key = dest.removeprefix("s3://").split("/", 1)
    boto3.client("s3").upload_file(path, bucket, key, ExtraArgs={"ACL": "public-read"})


if __name__ == "__main__":
    main(*sys.argv[1:3])
