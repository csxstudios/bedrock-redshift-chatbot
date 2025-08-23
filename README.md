# bedrock-redshift-chatbot
Simple RAG chatbot using a Bedrock Knowledge Base querying a Redshift Serverless database with data exported from USAspending.gov. A Websocket API is used instead of a typical REST API due to longer queries reaching the 29s timeout limit.

## Solution Overview
1. S3 Bucket Setup
    - Create an S3 bucket to store exported CSVs from USAspending.gov by Fiscal Year
    - Upload documents
2. Amazon Redshift Serverless
    - Create namespace and workgroup with Amazon Secrets Manager for credentials
    - Integrations -> Create S3 event integration
    - Create autocopy job
3. Bedrock Setup
    - Modify model access to include Titan Text Embeddings V2 and Claude
    - Create a Knowledge Base of structured data pointed to the Redshift Serverless workgroup
    - Once datasource is created, make sure to "Sync"
4. Lambda Function:
    - Create a lambda function that sends chat questions and history to query the Bedrock Knowledge Base
    - Set up environment variables AWS_REGION, WS_ENDPOINT, KNOWLEDGE_BASE_ID, MODEL_ARN
5. API Gateway Setup
    - Create a Websocket API using Amazon API Gateway w/ a sendMessage route to the above lambda function
    - Secure the API by requiring an API key

## Architecture
![alt text](https://github.com/csxstudios/bedrock-redshift-chatbot/blob/main/bedrock-redshift-chatbot-architecture.png?raw=true)