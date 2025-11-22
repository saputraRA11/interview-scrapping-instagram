# Brand Sentiment Monitor

A backend service that monitors public sentiment about a brand on a specific topic/keyword from Instagram content.

## Features

- **Ingestion Layer**: Fetches posts from Instagram API
- **Filtering**: Filters posts based on brand and keyword matching rules
- **Storage**: Stores eligible posts in JSON files
- **Serving**: RESTful API to query stored posts
- **Reliability**: Retry logic with jitter, dead-letter queue for failed posts
- **Anti-bot Detection**: Rate limiting and request delays to avoid bans
- **Performance**: Handles 10k posts/day scale

## Filtering Rules

A post is eligible only if both the brand and keyword appear in at least one of:
- Main post caption
- Any comment attached to that post

Matching is case-insensitive and ignores diacritics/emoji.

## Setup

1. **Install dependencies**:
```bash
pip install -r requirements.txt
```

2. **Configure environment variables**:
```bash
cp .env.example .env
# Edit .env with your API credentials
```

3. **Storage**: Posts are automatically saved to JSON files in the `./data` directory

## Running the Service

### Using Docker (Recommended)

```bash
docker-compose up --build
```

### Using Python directly

```bash
python main.py
```

The API will be available at `http://localhost:8000`

## API Endpoints

### Ingest Posts

Ingest posts from Instagram based on brand and keyword.

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "brand": "indomilk",
    "keyword": "susu",
    "limit": 100
  }'
```

**Response:**
```json
{
  "status": "success",
  "message": "Processing 100 posts",
  "posts_fetched": 100,
  "queued_for_processing": 100,
  "errors": 0
}
```

### Query Posts

Retrieve posts with optional filters for brand and keyword.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/posts?brand=indomilk&keyword=susu&limit=100&offset=0"
```

**Query Parameters:**
- `brand` (optional): Filter by brand name
- `keyword` (optional): Filter by keyword
- `limit` (optional, default: 100): Maximum number of posts to return
- `offset` (optional, default: 0): Number of posts to skip

**Response:**
```json
[
  {
    "id": 1,
    "platform": "instagram",
    "post_id": "abc123",
    "brand": "indomilk",
    "keyword": "susu",
    "caption": "Love this product!",
    "author": "user123",
    "url": "https://instagram.com/p/abc123",
    "sentiment_score": 0.85,
    "sentiment_label": "positive",
    "created_at": "2024-01-01T00:00:00",
    "ingested_at": "2024-01-01T01:00:00"
  }
]
```

**Examples:**
```bash
# Get all posts
curl "http://localhost:8000/api/v1/posts"

# Get posts for a specific brand
curl "http://localhost:8000/api/v1/posts?brand=indomilk"

# Get posts with pagination
curl "http://localhost:8000/api/v1/posts?limit=50&offset=50"
```

### Get Specific Post

Retrieve a single post by its post_id.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/posts/abc123"
```

**Response:**
```json
{
  "id": 1,
  "platform": "instagram",
  "post_id": "abc123",
  "brand": "indomilk",
  "keyword": "susu",
  "caption": "Love this product!",
  "author": "user123",
  "url": "https://instagram.com/p/abc123",
  "sentiment_score": 0.85,
  "sentiment_label": "positive",
  "created_at": "2024-01-01T00:00:00",
  "ingested_at": "2024-01-01T01:00:00"
}
```

**Error Response (404):**
```json
{
  "detail": "Post not found"
}
```

### Dead Letter Queue

Retrieve posts that failed during ingestion.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/dead-letter-queue?limit=100&offset=0"
```

**Query Parameters:**
- `limit` (optional, default: 100): Maximum number of entries to return
- `offset` (optional, default: 0): Number of entries to skip

**Response:**
```json
[
  {
    "id": 1,
    "platform": "instagram",
    "post_id": "xyz789",
    "brand": "indomilk",
    "keyword": "susu",
    "error_message": "Rate limit exceeded",
    "error_type": "RateLimitError",
    "retry_count": 3,
    "original_data": {...},
    "first_failed_at": "2024-01-01T00:00:00",
    "last_failed_at": "2024-01-01T01:00:00"
  }
]
```

### Health Check

Check if the API is running and healthy.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/health"
```

**Response:**
```json
{
  "status": "healthy"
}
```

## Architecture

- **Ingestion Layer** (`ingestion.py`): Fetches posts from Instagram API with retry logic and rate limiting
- **Filtering Layer** (`filter.py`): Implements brand/keyword matching rules
- **Storage Layer** (`storage.py`): Saves eligible posts to JSON files and manages dead-letter queue
- **Serving Layer** (`main.py`): FastAPI REST endpoints
- **Sentiment Layer** (`sentiment.py`): Placeholder for ML engineer's sentiment model

## Configuration

All configuration is done via environment variables (see `.env.example`):

- JSON storage path
- API credentials (Instagram)
- Retry settings
- Rate limiting settings
- Sentiment model path

## Notes

- The Instagram API integration supports browser-based scraping. Replace with actual API calls if needed.
- The sentiment analysis function is a placeholder. The ML engineer should provide the actual model implementation in `sentiment.py`.
- The service uses JSON file storage. All posts are saved to `./data/posts.json` and failed posts to `./data/dead_letter_queue.json`.

