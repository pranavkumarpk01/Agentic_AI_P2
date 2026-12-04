# Container image for the Jenkins MCP server
FROM python:3.12-slim

WORKDIR /app

# Install only what the server needs (no Gemini SDK inside the server image)
RUN pip install --no-cache-dir "mcp>=2.3,<3" "requests>=2.32" "python-dotenv>=1.0"

COPY jenkins_mcp_server.py .

# Inside Docker the server speaks HTTP (streamable-http) on port 8000, path /mcp
ENV MCP_TRANSPORT=http \
    MCP_PORT=8000 \
    PYTHONUNBUFFERED=1
EXPOSE 8000

# Run as a normal user, not root
RUN useradd --create-home mcpuser
USER mcpuser

CMD ["python", "jenkins_mcp_server.py"]
