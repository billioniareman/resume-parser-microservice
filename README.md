# AI Resume Parser Microservice

A FastAPI-based microservice for parsing resumes, generating embeddings, and matching candidates to job descriptions.

## Features

- Resume parsing (PDF, DOCX, TXT)
- Embedding generation using Groq or local models
- Semantic search/matching with pgvector
- API Key and JWT authentication
- Organization-based multi-tenancy
- Async processing with Celery
- PostgreSQL with pgvector support

## Quick Start

### Prerequisites

- Python 3.12+
- Poetry (for local development)
- External PostgreSQL database with pgvector extension

### Local Development

1. Install dependencies:
```bash
poetry install
```

2. Configure the `.env` file with your external database:
```bash
DATABASE_URL=postgresql+asyncpg://user:password@host:port/dbname
JWT_SECRET=your-secret-key
GROQ_API_KEY=your-groq-api-key
```

3. Run database migrations:
```bash
alembic upgrade head
```

4. Create test data:
```bash
python create_test_data.py
```

5. Run the API:
```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/healthz`

## API Usage

### Authentication

The API supports two authentication methods:

1. **API Key** (preferred for service-to-service):
```bash
curl -X POST http://localhost:8000/v1/parse \
  -H "X-API-Key: your-api-key" \
  -F "file=@resume.pdf"
```

2. **JWT Token** (for interactive use):
```bash
# Get token
curl -X POST http://localhost:8000/v1/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=your-email&password=your-password"

# Use token
curl -X POST http://localhost:8000/v1/parse \
  -H "Authorization: Bearer your-jwt-token" \
  -F "file=@resume.pdf"
```

### Endpoints

#### Parse Resume
```bash
POST /v1/parse
Content-Type: multipart/form-data
X-API-Key: your-api-key

file: <resume file>
use_llm: false  # optional, use LLM for parsing
```

#### Get Parsed Resume
```bash
GET /v1/resume/{id}
X-API-Key: your-api-key
```

#### Match Job Description
```bash
POST /v1/match
Content-Type: application/json
X-API-Key: your-api-key

{
  "job_description": "Senior Python developer...",
  "top_k": 5
}
```

#### Generate Embedding
```bash
POST /v1/embedding
Content-Type: application/json
X-API-Key: your-api-key

{
  "text": "Your text here"
}
```

#### Usage Statistics
```bash
GET /v1/usage
X-API-Key: your-api-key
```

## Project Structure

```
ai-resume-parser/
├── app/
│   ├── api/          # API endpoints
│   ├── core/         # Configuration, security, auth
│   ├── db/           # Database models and session
│   ├── services/     # Business logic (parser, embedding, matching)
│   └── workers/      # Celery workers
├── alembic/          # Database migrations
├── tests/            # Integration tests
├── main.py           # FastAPI application entry point
├── docker-compose.yml
├── Dockerfile
├── create_test_data.py
└── pyproject.toml
```

## Configuration

Environment variables (see `.env`):

- `DATABASE_URL`: PostgreSQL connection string (external database)
- `JWT_SECRET`: Secret key for JWT tokens
- `API_KEY_HEADER`: Header name for API key (default: X-API-Key)
- `GROQ_API_KEY`: Groq API key for LLM embeddings
- `OPENAI_API_KEY`: Optional OpenAI API key
- `REDIS_URL`: Redis connection string for Celery
- `S3_*`: S3/MinIO configuration for file storage

## License

MIT License

## Run With Docker

1. Make sure Docker Desktop is running.
2. Start all services:
   - `docker compose up --build -d`
3. Verify API health:
   - `curl http://localhost:8000/healthz`
4. Stop services:
   - `docker compose down`
