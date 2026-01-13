# Meeting Summarizer Lambda

**Production-ready AWS Lambda function** that processes meeting transcripts or emails, generates AI-powered summaries using **Amazon Bedrock (Mistral Mixtral 8x7B)**, and persists results to **Amazon S3**. Handles base64-encoded multipart data with comprehensive logging and error handling.

[![Lambda](https://img.shields.io/badge/AWS-Lambda-blue)](https://aws.amazon.com/lambda/)
[![Bedrock](https://img.shields.io/badge/Amazon-Bedrock-orange)](https://aws.amazon.com/bedrock/)
[![S3](https://img.shields.io/badge/Amazon-S3-yellow)](https://aws.amazon.com/s3/)

#### NOTE: Replace the values based on your bucket names, lambda function name, and so on...

## Features

| Feature | Description |
|---------|-------------|
| **Multipart Email Parsing** | Extracts plain text from base64-encoded MIME multipart emails |
| **AI Summarization** | Mistral Mixtral 8x7B generates concise, actionable summaries |
| **S3 Persistence** | Automatic storage with timestamped keys (`summary-YYYYMMDDTHHMMSSZ.txt`) |
| **CloudWatch Logging** | Structured logs for requests, parsing, Bedrock calls, and errors |
| **Error Resilience** | Graceful handling of malformed data, Bedrock failures, S3 issues |
| **Serverless Scale** | Zero-configuration scaling to thousands of concurrent requests |

## How It Works

```
1. Email/Transcript (base64 multipart)
       ↓
2. Lambda: email.message_from_bytes() → plain text extraction
       ↓
3. Bedrock: converse_stream(Mixtral 8x7B) → AI summary
       ↓
4. S3: summary-{timestamp}.txt
       ↓
5. CloudWatch: Full execution trace
```

**Complete Flow:**
1. Receives base64-encoded multipart payload (SES, API Gateway, etc.)
2. Parses MIME structure → extracts `text/plain` content
3. Invokes Bedrock streaming inference for real-time summarization
4. Saves structured summary to S3 bucket
5. Returns S3 key and preview in JSON response

## Example Input/Output

### Input (Truncated Email)
```json
{
  "body": "PCFET0NUWVBFIEhUTUw+PGJvZHk+PGgxPk1lZXRpbmcgTm90ZXM8L2gxPgo8cD5BcHJpbCAxNSwgMjAyNCAtIF... (base64)"
}
```

### Extracted Text
```
Subject: Q2 Planning Meeting
Attendees: Engineering, Product, Sales
Key Decisions:
- Launch MVP by June 15th
- Budget approved: $250K
Action Items:
- John: Complete API spec by Friday
- Sarah: Design mockups by EOW
```

### S3 Summary Output
```
summary-2024-04-15T143022Z.txt:

**Q2 Planning Summary**
Date: April 15, 2024
Decisions: MVP launch June 15 ($250K budget)
Action Items:
• John: API spec (Fri)
• Sarah: Mockups (EOW)
Status: Approved
```

### API Response
```json
{
  "status": "success",
  "s3_key": "summaries/summary-2024-04-15T143022Z.txt",
  "summary_preview": "**Q2 Planning Summary** Date: April 15...",
  "word_count": 48,
  "processing_time_ms": 2847
}
```

## Quick Start

### 1. Prerequisites
```bash
# AWS CLI v2 configured
aws --version

# Python 3.12 for local testing
python3 --version
```

### 2. Clone & Package
```bash
git clone <your-repo>
cd meeting-summarizer-lambda

# Create deployment package with dependencies
pip install -r requirements.txt -t python/
zip -r function.zip python/ lambda_function.py
```

### 3. Deploy Lambda
```bash
aws lambda create-function \
  --function-name meeting-summarizer \
  --runtime python3.12 \
  --role arn:aws:iam::YOUR-ACCOUNT:role/lambda-role \
  --handler lambda_function.lambda_handler \
  --zip-file fileb://function.zip \
  --timeout 30 \
  --memory-size 1536 \
  --environment Variables='{BUCKET_NAME=your-s3-bucket,MODEL_ID=mistral.mixtral-8x7b.instruct-v0:0}'
```

### 4. Required IAM Permissions
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": "bedrock:InvokeModel", "Resource": "*"},
    {"Effect": "Allow", "Action": ["s3:PutObject", "s3:GetBucketLocation"], "Resource": "arn:aws:s3:::your-bucket/*"},
    {"Effect": "Allow", "Action": "logs:*", "Resource": "arn:aws:logs:*:*:*"}
  ]
}
```

## API Details

**Endpoint:** `POST /summarize` (API Gateway or direct Lambda invoke)

**Request:**
```
Content-Type: application/json
{
  "body": "base64_encoded_multipart_data"
}
```

**Response Codes:**
| Status | Meaning |
|--------|---------|
| 200 | Summary generated and saved |
| 400 | Invalid base64 or empty text |
| 500 | Bedrock/S3 failure |

## Lambda Integration

| Config | Value | Purpose |
|--------|-------|---------|
| **Timeout** | 30s | Bedrock streaming + S3 upload |
| **Memory** | 1536 MB | Bedrock inference requirements |
| **Runtime** | Python 3.12 | Latest Bedrock SDK support |

**Custom Layer (Recommended):**
For `boto3/botocore` Bedrock compatibility:
```bash
pip install boto3 botocore -t python/lib/python3.12/site-packages/
zip -r bedrock-layer.zip python/
aws lambda publish-layer-version --layer-name bedrock-deps --zip-file fileb://bedrock-layer.zip
```

## AWS S3 Integration

**Bucket Structure:**
```
your-summary-bucket/
└── summaries/
    ├── summary-2024-04-15T143022Z.txt
    ├── summary-2024-04-15T143045Z.txt
    └── ...
```

**Object Metadata:**
```
Content-Type: text/plain
x-amz-meta-source: meeting-transcript
x-amz-meta-wordcount: 48
```

## Testing with Postman

1. **New Request** → `POST` → Lambda Function URL or API Gateway
2. **Headers:** `Content-Type: application/json`
3. **Body (raw JSON):** Use sample input above
4. **Send** → Copy S3 key from response
5. **Validate:** Check S3 bucket for summary file

## Logging & Monitoring

**CloudWatch Logs:** `/aws/lambda/meeting-summarizer`

**Log Levels:**
```
INFO: Request body_length=2048
INFO: Parsed text=892 words
INFO: Bedrock tokens=127 input / 48 output
INFO: S3 saved key=summaries/summary-2024-04-15T143022Z.txt
ERROR: Bedrock throttled, retrying...
```

**Key Metrics:**
- Duration > 25s (investigate Bedrock)
- Errors (parsing failures)
- IteratorAge (SES dead letter queue)

## Error Handling

| Error | Handling | Response |
|-------|----------|----------|
| Invalid Base64 | Skip parsing | 400: "Malformed input" |
| No Plain Text | Use HTML fallback | INFO: "No text/plain, using HTML" |
| Bedrock Throttle | Exponential backoff | 500: "Model unavailable" |
| S3 Permission | Fallback logging | ERROR: "S3 write failed" |

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| boto3 | >=1.34.0 | Bedrock/S3 clients |
| botocore | >=1.34.0 | Bedrock service models |
| email | stdlib | MIME parsing |

**Note:** Use custom Lambda Layer for Bedrock-compatible `boto3/botocore` versions.

## Production Considerations

- **SES Integration:** Subscribe Lambda to SES receipt rule
- **Dead Letter Queue:** S3 bucket for failed processing
- **Cost:** ~$0.01 per 1000 emails (Bedrock + Lambda + S3)
- **Limits:** Bedrock 10k tokens/min default, request increases

## License

MIT License - see [LICENSE](LICENSE) for details.

**Built with:** AWS Lambda | Bedrock (Mixtral 8x7B) | S3 | Python 3.12
