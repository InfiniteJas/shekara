FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir fastapi uvicorn auth0-ai-langchain langgraph langchain-openai langgraph-cli google-api-python-client python-dotenv google-auth httpx

# Copy source
COPY app/ ./app/
COPY langgraph.json .
COPY .env .

EXPOSE 54367

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "54367"]
