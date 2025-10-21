# send_to_sqs.py
import os
import json
import boto3
import psycopg2
from dotenv import load_dotenv
from math import ceil
from datetime import datetime

load_dotenv()

# Config from .env
PGHOST = os.getenv("PGHOST")
PGDATABASE = os.getenv("PGDATABASE")
PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGPORT = os.getenv("PGPORT", "5432")

AWS_REGION = os.getenv("AWS_REGION", "eu-north-1")
SQS_QUEUE_URL = os.getenv("SQS_QUEUE_URL")

# Connect to Postgres
conn = psycopg2.connect(
    host=PGHOST,
    dbname=PGDATABASE,
    user=PGUSER,
    password=PGPASSWORD,
    port=PGPORT
)
cur = conn.cursor()

# Fetch new or updated rows
cur.execute("""
    SELECT id, action_id, ranking, ranking_comment, unique_account_id
    FROM repo_ranking
    WHERE last_sent_at IS NULL OR updated_at > last_sent_at
    ORDER BY updated_at
""")
rows = cur.fetchall()

if not rows:
    print("No new or updated rows found.")
    cur.close()
    conn.close()
    exit(0)

# Prepare SQS client
sqs = boto3.client("sqs", region_name=AWS_REGION)

# Helper: split list into chunks
def chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i+n]

total_sent = 0

for batch in chunks(rows, 10):
    entries = []
    for i, r in enumerate(batch):
        idx = r[0]  # id
        body = {
            "action_id": r[1],
            "ranking": float(r[2]) if r[2] is not None else None,
            "ranking_comment": r[3],
            "unique_account_id": r[4]
        }
        entries.append({
            "Id": str(idx),
            "MessageBody": json.dumps(body)
        })

    # Send batch to SQS
    resp = sqs.send_message_batch(QueueUrl=SQS_QUEUE_URL, Entries=entries)

    # Check for failures
    if 'Failed' in resp and resp['Failed']:
        print("Some messages failed:", resp['Failed'])
    else:
        # Mark rows as sent and update last_sent_at
        ids = [r[0] for r in batch]
        cur.execute("""
            UPDATE repo_ranking
            SET sent_to_sqs = TRUE,
                last_sent_at = NOW()
            WHERE id = ANY(%s);
        """, (ids,))
        conn.commit()
        total_sent += len(batch)
        print(f"Sent batch of {len(batch)} messages.")

print(f"✅ Total messages sent: {total_sent}")
cur.close()
conn.close()
