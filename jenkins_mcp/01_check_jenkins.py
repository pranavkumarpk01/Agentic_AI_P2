"""Step 1: check that Python can reach Jenkins with your user + API token.

No MCP and no AI here. If this fails, the MCP server will fail too.
"""
import os

import requests
from dotenv import load_dotenv

load_dotenv()
url = os.getenv("JENKINS_URL", "http://localhost:8080").rstrip("/")
auth = (os.getenv("JENKINS_USER", ""), os.getenv("JENKINS_API_TOKEN", ""))

try:
    response = requests.get(f"{url}/api/json", params={"tree": "jobs[name,color]"}, auth=auth, timeout=10)
except requests.ConnectionError:
    raise SystemExit(f"Cannot reach Jenkins at {url}. Is the container running? (docker ps)")

if response.status_code == 401:
    raise SystemExit("401: wrong JENKINS_USER or JENKINS_API_TOKEN in .env")
response.raise_for_status()

print(f"Connected to Jenkins {response.headers.get('X-Jenkins', '?')} at {url} as {auth[0]}")
for job in response.json()["jobs"]:
    print(f"  - {job['name']:<20} color={job.get('color')}")
