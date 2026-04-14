import boto3
import json
import sys

REGION     = "us-east-1"
ACCOUNT    = "585098516938"
LAMBDA_ARN = f"arn:aws:lambda:{REGION}:{ACCOUNT}:function:honeyscan-api"

ag     = boto3.client("apigateway", region_name=REGION)
lm     = boto3.client("lambda",     region_name=REGION)

# Create API
print("Creating API Gateway...")
api    = ag.create_rest_api(name="HoneyScanAPI", description="HoneyScan UI Backend")
API_ID = api["id"]
print(f"API ID: {API_ID}")

# Get root resource
resources = ag.get_resources(restApiId=API_ID)
ROOT_ID   = resources["items"][0]["id"]

# Routes to create: (path, method)
routes = [
    ("upload",  ["POST", "OPTIONS"]),
    ("logs",    ["GET",  "OPTIONS"]),
    ("status",  ["GET",  "OPTIONS"]),
    ("buckets", ["GET",  "OPTIONS"]),
    ("stats",   ["GET",  "OPTIONS"]),
]

LAMBDA_URI = (
    f"arn:aws:apigateway:{REGION}:lambda:path/2015-03-31"
    f"/functions/{LAMBDA_ARN}/invocations"
)

for path_part, methods in routes:
    print(f"  Creating /{path_part}...")
    resource = ag.create_resource(
        restApiId=API_ID, parentId=ROOT_ID, pathPart=path_part
    )
    res_id = resource["id"]

    for method in methods:
        ag.put_method(
            restApiId=API_ID, resourceId=res_id,
            httpMethod=method, authorizationType="NONE"
        )
        ag.put_integration(
            restApiId=API_ID, resourceId=res_id,
            httpMethod=method, type="AWS_PROXY",
            integrationHttpMethod="POST", uri=LAMBDA_URI
        )

# Deploy to 'prod' stage
print("Deploying to prod stage...")
ag.create_deployment(restApiId=API_ID, stageName="prod")

# Grant Lambda permission
print("Granting API Gateway permission to invoke Lambda...")
lm.add_permission(
    FunctionName="honeyscan-api",
    StatementId="APIGatewayInvoke",
    Action="lambda:InvokeFunction",
    Principal="apigateway.amazonaws.com",
    SourceArn=f"arn:aws:execute-api:{REGION}:{ACCOUNT}:{API_ID}/*/*"
)

API_URL = f"https://{API_ID}.execute-api.{REGION}.amazonaws.com/prod"
print(f"\n{'='*50}")
print(f"API deployed successfully!")
print(f"Base URL: {API_URL}")
print(f"{'='*50}")
print(f"\nCopy this URL into your frontend index.html:")
print(f"const API_BASE = '{API_URL}';")