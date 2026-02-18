# E-Commerce Inventory & Auth API

High-scale RESTful API built with FastAPI, MongoDB, and Redis.

## Tech Stack

- **Framework:** FastAPI (async)
- **Database:** MongoDB (Motor async driver)
- **Cache:** Redis (token blacklist, rate limiting, analytics cache)
- **Auth:** JWT (access + refresh tokens with rotation)
- **Testing:** pytest + testcontainers
- **Container:** Docker + Docker Compose

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.10+ (for local development)

### Run with Docker (Recommended)

```bash
# Clone and enter directory
cd technical-case-study

# Create local environment file (required by Docker Compose)
cp .env.example .env

# Start all services
docker-compose up --build

# API will be available at http://localhost:8000
# Swagger docs at http://localhost:8000/docs
# Mongo Express at http://localhost:8081 (admin/admin123)
```

> Docker Compose reads variables from `.env`. Keep this file local and do not commit it.

### Run Locally

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
# Edit .env with your MongoDB/Redis URLs

# Start MongoDB and Redis (if not using Docker)
# ...

# Run application
python -m app.main
# or
uvicorn app.main:app --reload --port 8000
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_ENV` | Environment (development/staging/production) | development |
| `APP_PORT` | Application port | 8000 |
| `MONGO_URI` | MongoDB connection string | mongodb://localhost:27017 |
| `MONGO_DB_NAME` | Database name | inventory_db |
| `REDIS_URL` | Redis connection string | redis://localhost:6379/0 |
| `MONGO_URI_DOCKER` | Optional override used only in Docker Compose | mongodb://mongodb:27017 |
| `REDIS_URL_DOCKER` | Optional override used only in Docker Compose | redis://redis:6379/0 |
| `JWT_SECRET` | Secret key for JWT signing | **required** |
| `JWT_ALGORITHM` | JWT algorithm | HS256 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token TTL | 15 |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL | 7 |
| `BCRYPT_ROUNDS` | Bcrypt hashing rounds | 12 |
| `RATE_LIMIT_LOGIN_PER_MINUTE` | Login attempts per minute | 5 |
| `LOG_LEVEL` | Logging level | INFO |

## API Endpoints

### Authentication

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/users/register` | - | Register new user |
| POST | `/api/users/login` | - | Login, get tokens |
| POST | `/api/users/refresh` | Refresh Token | Refresh access token |
| POST | `/api/users/logout` | Access Token | Invalidate token |

### User Profile

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/users/profile` | Access Token | Get profile |
| PUT | `/api/users/profile` | Access Token | Update profile |

### Items

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/items` | - | List items (paginated) |
| POST | `/api/items` | Access Token | Create item |
| GET | `/api/items/{id}` | - | Get single item |
| PUT | `/api/items/{id}` | Access Token | Update item |
| DELETE | `/api/items/{id}` | Access Token | Soft delete item |

### Analytics

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/items/analytics/category-density` | - | Category distribution |

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness probe |

## Example Requests

### Register

```bash
curl -X POST http://localhost:8000/api/users/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123",
    "first_name": "John",
    "last_name": "Doe"
  }'
```

### Login

```bash
curl -X POST http://localhost:8000/api/users/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123"
  }'
```

Response:
```json
{
  "success": true,
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "token_type": "bearer",
    "expires_in": 900
  }
}
```

### Create Item (Authenticated)

```bash
curl -X POST http://localhost:8000/api/items \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <access_token>" \
  -d '{
    "name": "Gaming Laptop",
    "description": "High-end gaming laptop",
    "category": "electronics",
    "status": "active",
    "price": 1999.99,
    "quantity": 50
  }'
```

### List Items with Filters

```bash
curl "http://localhost:8000/api/items?page=1&per_page=10&category=electronics&sort_by=price&sort_order=desc"
```

### Category Density Analytics

```bash
curl http://localhost:8000/api/items/analytics/category-density
```

Response:
```json
{
  "success": true,
  "data": {
    "total_items": 1000,
    "categories": [
      {"category": "electronics", "count": 350, "percentage": 35.0},
      {"category": "clothing", "count": 450, "percentage": 45.0},
      {"category": "books", "count": 200, "percentage": 20.0}
    ]
  }
}
```

## Running Tests

```bash
# Run all tests with coverage
pytest

# Run only unit tests
pytest tests/unit/

# Run only integration tests
pytest tests/integration/

# Run with verbose output
pytest -v

# Generate HTML coverage report
pytest --cov-report=html
# Open htmlcov/index.html in browser
```

**Note:** Integration tests use testcontainers to spin up real MongoDB and Redis instances. Docker must be running.

**AI Usage Note:** AI tools were used to assist with test case drafting and review in the testing workflow.

## Latest Test Results

Last verified on **2026-02-18** with:

```bash
pytest
```

| Metric | Result |
|--------|--------|
| Test suite status | ✅ Passed |
| Total tests | 132 |
| Passed | 132 |
| Failed | 0 |
| Warnings | 3 |
| Total coverage | 92% |
| Runtime | 24.31s |
| Environment | Windows , Python 3.11.3 |

Coverage HTML report is generated under `htmlcov/` (open `htmlcov/index.html`).

## Project Structure

```
app/
├── modules/
│   ├── auth/          # Authentication (register, login, refresh, logout)
│   ├── users/         # User profile management
│   ├── items/         # Item CRUD operations
│   ├── analytics/     # Analytics endpoints
│   └── health/        # Health checks
├── shared/            # Shared utilities
│   ├── database.py    # MongoDB connection
│   ├── redis.py       # Redis connection
│   ├── security.py    # JWT, password hashing
│   ├── exceptions.py  # Custom exceptions
│   ├── schemas.py     # Common schemas
│   └── middleware.py  # Request middleware
├── core/
│   └── config.py      # Configuration
└── main.py            # Application entry point

tests/
├── unit/              # Unit tests
├── integration/       # Integration tests
└── conftest.py        # Test fixtures
```

## Architecture Decisions

### 1. Modular Architecture

Code is organized by **domain/feature** rather than by layer. Each module contains its own router, service, repository, and schemas. This provides:
- High cohesion within modules
- Easy navigation for developers
- Simple transition to microservices if needed

### 2. Async Everything (Where It Matters)

- All database operations use async drivers (Motor, redis-py)
- CPU-bound operations (bcrypt) run in threadpool to avoid blocking event loop
- External calls have timeouts

### 3. Token Security

- Access tokens: Short-lived (15 min)
- Refresh tokens: Longer-lived (7 days) with rotation
- Reuse detection: If old refresh token is used, entire token family is revoked
- Logout: Adds token JTI to Redis blacklist

### 4. Cache Stampede Prevention

Analytics endpoint uses distributed locking:
1. Check cache
2. If miss, acquire Redis lock
3. Calculate from DB
4. Store in cache
5. Release lock

Concurrent requests wait for lock instead of all hitting DB.

### 5. Rate Limiting

Login endpoint is protected against brute force:
- 5 attempts per minute per email
- Redis-based counter with TTL
- Returns 429 with Retry-After header

### 6. Soft Delete

Items are never hard deleted. `is_deleted` flag allows:
- Recovery if needed
- Audit trail
- Referential integrity

## Error Response Format

All errors follow consistent format:

```json
{
  "success": false,
  "error": "ERROR_CODE",
  "message": "Human readable message",
  "details": {}
}
```