""" Paste this in the terminal to install the dependencies:"""

# Importing Libraries
import json
import boto3
import botocore.config
import base64
from datetime import datetime
from email import message_from_bytes

# Function to extract text from multipart data
def extract_text_from_multipart(data):
    message = message_from_bytes(data)
    text = ""

    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                text += part.get_payload(decode=True).decode('utf-8') + "\n"

    else:
        if message.get_content_type() == "text/plain":
            text += message.get_payload(decode=True).decode('utf-8') + "\n"
    
    return text.strip() if text else None

# Function to generate summary from Bedrock
def generate_summary_from_bedrock(text: str) -> str:
    try:
        bedrock = boto3.client(
            "bedrock-runtime",
            region_name="ap-southeast-2",
            config=botocore.config.Config(read_timeout=300, retries={"max_attempts": 3})
        )

        response = bedrock.converse_stream(
            modelId="mistral.mixtral-8x7b-instruct-v0:1",
            messages=[{"role": "user", "content": [{"text": f"Summarize the meeting notes for: {text}"}]}],
            inferenceConfig={
                "maxTokens": 2048,
                "temperature": 0.1,
                "topP": 0.9,
                "stopSequences": ["\n\nHuman:"]
            }
        )

        summary = ""
        for event in response["stream"]:
            if "contentBlockDelta" in event:
                delta = event["contentBlockDelta"]["delta"]
                if "text" in delta:
                    summary += delta["text"]

        return summary.strip()
    
    except Exception as e:
        print(f"Error: {e}")
        return None

# Function to save summary to S3
def save_summary_to_s3(summary:str, s3_bucket:str, s3_key:str) -> str:
    s3 = boto3.client("s3")
    try:
        s3.put_object(Bucket=s3_bucket, Key=s3_key, Body=summary)
        return s3_key
    except Exception as e:
        print(f"Error: {e}")
        return None

"""
For every lambda function, we need a handler, hence the following:
""" 
def lambda_handler(event, context):
    # Extract data from the event
    data = base64.b64decode(event["body"])
    text_content = extract_text_from_multipart(data)

    if not text_content:
        return{
            "statusCode": 400,
            "body": json.dumps("No text content found in the email.")
        }
    
    summary = generate_summary_from_bedrock(text_content)

    if summary:
        current_time = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        s3_key = f"summary-output/{current_time}.txt"
        s3_bucket = "bedrock-course-bucket-ak"

        save_summary_to_s3(summary, s3_bucket, s3_key)

        return {
            'statusCode': 200,
            'body': json.dumps(f'Summary generated and saved to S3: {s3_key}')
        }
    else:
        return {
            'statusCode': 500,
            'body': json.dumps('Error: No summary was generated!')
        }