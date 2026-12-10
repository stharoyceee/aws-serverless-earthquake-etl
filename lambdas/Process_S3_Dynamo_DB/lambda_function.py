import json
import os
import boto3

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")

BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_NAME = os.environ["TABLE_NAME"]


def get_existing_complaint_ids(table):

    existing_ids = set()
    scan_kwargs = {"ProjectionExpression": "complaint_id"}
    while True:
        response = table.scan(**scan_kwargs)
        for item in response.get("Items", []):
            existing_ids.add(int(item["complaint_id"]))
        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key
    return existing_ids


def lambda_handler(event, context):
    table = dynamodb.Table(TABLE_NAME)
    existing_ids = get_existing_complaint_ids(table)

    listed = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix="inbox/")
    files = [
        obj["Key"]
        for obj in listed.get("Contents", [])
        if obj["Key"].endswith(".json")
    ]

    if not files:
        return {"statusCode": 200, "body": "No JSON files found in inbox/."}

    total_inserted = 0

    for key in files:
        obj = s3.get_object(Bucket=BUCKET_NAME, Key=key)
        records = json.loads(obj["Body"].read().decode("utf-8"))

        new_records = [
            rec for rec in records if int(rec["complaint_id"]) not in existing_ids
        ]

        with table.batch_writer(overwrite_by_pkeys=["complaint_id", "product"]) as batch:
            for rec in new_records:
                rec["complaint_id"] = int(rec["complaint_id"])
                rec["product"] = str(rec.get("product") or "Unknown")
                batch.put_item(Item=rec)
                existing_ids.add(rec["complaint_id"])
                total_inserted += 1

        archive_key = key.replace("inbox/", "archive/", 1)
        s3.copy_object(
            Bucket=BUCKET_NAME,
            CopySource={"Bucket": BUCKET_NAME, "Key": key},
            Key=archive_key,
        )
        s3.delete_object(Bucket=BUCKET_NAME, Key=key)

    return {
        "statusCode": 200,
        "body": f"Processed {len(files)} file(s) and inserted {total_inserted} new items into {TABLE_NAME}.",
    }
