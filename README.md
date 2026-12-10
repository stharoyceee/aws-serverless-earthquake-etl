# Serverless AWS ETL Pipeline (USGS Earthquake Data)

An event-driven, serverless ETL pipeline built on AWS that incrementally ingests seismic event data from the USGS Earthquake Hazards API, tracks ingestion watermarks in MongoDB Atlas, stages raw JSON payloads in Amazon S3, deduplicates records, and loads them into Amazon DynamoDB.

## Architecture

1. **Scheduled Ingestion (`DownloadData` Lambda + EventBridge):**
   - Triggered on a schedule by Amazon EventBridge.
   - Queries **MongoDB Atlas** to retrieve the latest `to_date` watermark so only new date ranges are fetched.
   - Fetches seismic event records from the **USGS Earthquake Hazards GeoJSON API**.
   - Uploads raw JSON payloads to **Amazon S3** under the `inbox/` prefix and updates the watermark in MongoDB Atlas.
2. **Event-Driven Transformation & Load (`ProcessS3ToDynamoDB` Lambda + S3 Event Notification):**
   - Automatically triggered whenever a new `.json` object lands in `s3://<bucket>/inbox/`.
   - Scans existing primary keys in **Amazon DynamoDB** (`FC_data`) to prevent duplicate entries.
   - Batch-writes deduplicated records into DynamoDB (`complaint_id` Number partition key, `product` String sort key).
   - Moves processed JSON files from `inbox/` to `archive/` in S3.

## Tech Stack

- **Compute & Orchestration:** AWS Lambda (Python 3.12), Amazon EventBridge, S3 Event Notifications
- **Storage & Databases:** Amazon S3, Amazon DynamoDB, MongoDB Atlas
- **Libraries:** `boto3`, `pymongo`, `requests`

## Repository Structure

```text
├── lambdas/
│   ├── download_data/           # Incremental API ingestion & MongoDB watermarking
│   │   ├── lambda_function.py
│   │   └── requirements.txt
│   └── process_s3_to_dynamodb/  # S3-triggered deduplication, DynamoDB load & S3 archiving
│       └── lambda_function.py
├── .gitignore
└── README.md
```

## Configuration (Lambda Environment Variables)

1. DownloadData
   - MONGO_DB_URL: MongoDB Atlas connection string
   - BUCKET_NAME: Target Amazon S3 bucket name
   - DATABASE_NAME: MongoDB database name
   - COLLECTION_NAME: MongoDB watermark collection name

2. ProcessS3ToDynamoDB
   - BUCKET_NAME: Source/archive Amazon S3 bucket name
   - TABLE_NAME: Target DynamoDB table name (FC_data)

