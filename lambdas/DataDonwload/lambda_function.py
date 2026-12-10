import os
import json
import pymongo
import logging
import certifi
import boto3
import datetime
import requests
 
ca = certifi.where()

DATABASE_NAME = os.getenv("DATABASE_NAME")
COLLECTION_NAME = os.getenv("COLLECTION_NAME")
MONGDOB_URL = os.getenv("MONGODB_URL")
BUCKET_NAME = os.getenv("BUCKET_NAME")

DATA_SOURCE_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=<fromdate>&endtime=<todate>&limit=500"
client = pymongo.MongoClient(MONGDOB_URL, tlsCAFile=ca)

def get_from_date_to_date():

    from_date = "2026-12-01"
    from_date = datetime.datetime.strptime(from_date, "%Y-%m-%d")

    if COLLECTION_NAME in client[DATABASE_NAME].list_collection_names():

        res = client[DATABASE_NAME][COLLECTION_NAME].find_one(sort=[("to_date", pymongo.DESCENDING)])
        if res is not None:
            from_date = res["to_date"]
        
    to_date = datetime.datetime.now()

    response = {
        "from_date": from_date.strftime("%Y-%m-%d"),
        "to_date": to_date.strftime("%Y-%m-%d"),
        "from_date_obj": from_date,
        "to_date_obj": to_date
    }

    logging.info(f"From date: {response['from_date']}, To date: {response['to_date']}")
    return response

def save_from_date_to_date(data, status=True):
    data.update({'status': status})
    logging.info(f"Saving from date and to date: {data}")
    client[DATABASE_NAME][COLLECTION_NAME].insert_one(data)

def lambda_handler(event, context):
    print(event, context)

    from_date, to_date, from_date_obj, to_date_obj = get_from_date_to_date().values()

    if to_date == from_date:
        return {
            'statusCode': 200,
            'body': json.dumps('Pipeline has already downloaded all data upto yesterday')
        }

    url = DATA_SOURCE_URL.replace("<fromdate>", from_date).replace("<todate>", to_date)
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    raw_data = response.json()

    finance_complaint_data = [
        {
            "complaint_id": int(feat["properties"]["time"]),
            "product": feat["properties"].get("place") or "Unknown",
            "event_id": feat.get("id", ""),
            "magnitude": str(feat["properties"].get("mag", "")),
            "event_type": feat["properties"].get("type", "earthquake"),
            "date_received": from_date,
        }
        for feat in raw_data.get("features", [])
        if feat.get("properties", {}).get("time") is not None
    ]


    s3 = boto3.resource('s3')
    s3object = s3.Object(BUCKET_NAME, f"inbox/{from_date.replace('-','_')}_{to_date.replace('-','_')}_finance_complaint.json")
    s3object.put(
        Body= (bytes(json.dumps(finance_complaint_data).encode('UTF-8')))
    )

    save_from_date_to_date({'from_date': from_date_obj, 'to_date': to_date_obj})

    return {
        'statusCode': 200,
        'body': json.dumps(f'Pipeline executed successfully and saved data from {from_date} to {to_date}')
    }
    



    


