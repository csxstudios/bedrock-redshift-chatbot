import boto3
import json
import os
import logging
import time
import botocore.exceptions

logger = logging.getLogger()
logger.setLevel(logging.INFO)

region = os.environ.get("AWS_REGION", "us-east-1")
apigw = boto3.client("apigatewaymanagementapi", endpoint_url=os.environ["WS_ENDPOINT"], region_name=region)
bedrock_agent = boto3.client('bedrock-agent-runtime', region_name=region)

def safe_post(connection_id, payload):
    try:
        logger.info(f"Sending payload to client: {payload}")
        apigw.post_to_connection(ConnectionId=connection_id, Data=json.dumps(payload).encode("utf-8"))
    except apigw.exceptions.GoneException:
        logger.warning(f"Connection {connection_id} is gone.")
    except Exception as e:
        logger.error(f"Unexpected error posting to connection: {e}")

def retrieve_with_retry(user_message, max_retries=3, base_delay=1, use_streaming=False):
    retryable_errors = ["ThrottlingException", "ServiceUnavailableException"]
    config = {
        "type": "KNOWLEDGE_BASE",
        "knowledgeBaseConfiguration": {
            "knowledgeBaseId": os.environ["KNOWLEDGE_BASE_ID"],
            "modelArn": os.environ.get("MODEL_ARN", "anthropic.claude-3-5-sonnet-20240620-v1:0")
        }
    }
    logger.info(f"Bedrock config: {json.dumps(config, indent=2)}")
    logger.info(f"Input to Bedrock: {json.dumps({'text': user_message}, indent=2)}")

    for attempt in range(1, max_retries + 1):
        try:
            if use_streaming:
                return bedrock_agent.retrieve_and_generate_stream(
                    input={"text": user_message},
                    retrieveAndGenerateConfiguration=config
                )
            else:
                response = bedrock_agent.retrieve_and_generate(
                    input={"text": user_message},
                    retrieveAndGenerateConfiguration=config
                )
                logger.info(f"Non-streaming response: {json.dumps(response, indent=2)}")
                return response
        except botocore.exceptions.ClientError as e:
            error_code = e.response.get("Error", {}).get("Code")
            if error_code in retryable_errors:
                delay = base_delay * (2 ** (attempt - 1))
                logger.warning(f"Error {error_code}. Retrying in {delay}s (attempt {attempt})")
                time.sleep(delay)
            else:
                raise
    raise Exception("Bedrock request failed after retries")

def lambda_handler(event, context):
    connection_id = event["requestContext"]["connectionId"]
    try:
        body = json.loads(event.get("body") or "{}")
        user_message = body.get("message")
        if not user_message or not isinstance(user_message, str):
            raise ValueError("Invalid or missing 'message' in request body")
        if len(user_message) > 1000:
            raise ValueError("Message exceeds maximum length")

        logger.info(f"Received message from connection {connection_id}: {user_message}")
        formatted_input = f"\n\nHuman: {user_message}\n\nAssistant:"  # Match direct testing prompt

        # Toggle between streaming and non-streaming for testing
        use_streaming = False  # Set to False to test non-streaming
        response = retrieve_with_retry(user_message, use_streaming=use_streaming)

        if use_streaming:
            full_response = []
            for event_chunk in response['stream']:
                logger.info(f"Chunk keys: {list(event_chunk.keys())}, full: {event_chunk}")
                payload = {}
                if 'output' in event_chunk and 'text' in event_chunk['output']:
                    payload['chunk'] = event_chunk['output']['text']
                    full_response.append(payload['chunk'])
                if 'generatedText' in event_chunk:
                    payload['chunk'] = event_chunk['generatedText']
                    full_response.append(payload['chunk'])
                if 'metadata' in event_chunk:
                    payload['metadata'] = event_chunk['metadata']
                if 'sources' in event_chunk:
                    logger.info(f"Retrieved sources: {json.dumps(event_chunk['sources'], indent=2)}")
                    payload['sources'] = event_chunk['sources']

                if payload:
                    safe_post(connection_id, payload)

            logger.info(f"Full streamed response: {''.join(full_response)}")
            safe_post(connection_id, {"done": True})
        else:
            generated_text = response.get('output', {}).get('text', '')
            logger.info(f"Non-streaming generated text: {generated_text}")
            if 'citations' in response:
                logger.info(f"Non-streaming sources: {json.dumps(response['citations'], indent=2)}")
            safe_post(connection_id, {"response": response, "done": True})

    except ValueError as ve:
        logger.error(f"Validation error: {ve}")
        safe_post(connection_id, {"error": str(ve)})
    except Exception as e:
        logger.exception(f"Error handling message: {e}")
        safe_post(connection_id, {"error": "An unexpected error occurred"})

    return {"statusCode": 200}