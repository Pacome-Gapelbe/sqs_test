# consume_to_json_loop.py
import os
import json
import boto3
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "eu-north-1")
SQS_QUEUE_URL = os.getenv("SQS_QUEUE_URL")

sqs = boto3.client("sqs", region_name=AWS_REGION)
json_file = "sqs_messages.json"

# Load existing messages
all_messages = []
if os.path.exists(json_file):
    with open(json_file, "r") as f:
        all_messages = json.load(f)

while True:
    response = sqs.receive_message(
        QueueUrl=SQS_QUEUE_URL,
        MaxNumberOfMessages=10,  
        WaitTimeSeconds=5         
    )

    messages = response.get("Messages", [])

    if not messages:
        print("No more messages in the queue. Exiting.")
        break

    for msg in messages:
        body = json.loads(msg["Body"])
        all_messages.append(body)
        print("Received message:", json.dumps(body, indent=2))

        # Delete from SQS after saving
        sqs.delete_message(
            QueueUrl=SQS_QUEUE_URL,
            ReceiptHandle=msg["ReceiptHandle"]
        )
        print("✅ Message saved to JSON and deleted from queue.\n")

# Save all messages
with open(json_file, "w") as f:
    json.dump(all_messages, f, indent=2)

print(f"✅ Total messages saved to {json_file}: {len(all_messages)}")
