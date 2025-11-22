import time
import json
import traceback
from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse, Response, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import Message
from pydantic import BaseModel, Field
from storage import StorageService
from ingestion import IngestionService, SocialMediaAPIError
from sentiment import analyze_post_sentiment


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up application...")
    storage_service = StorageService()
    print("Storage service initialized")
    yield
    print("Shutting down application...")


app = FastAPI(title="Brand Sentiment Monitor API", version="1.0.0", lifespan=lifespan)


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        client_host = request.client.host if request.client else "unknown"
        method = request.method
        path = request.url.path
        query_params = dict(request.query_params)
        
        print(f"REQUEST: {method} {path} | Client: {client_host} | Query: {query_params}", flush=True)
        import sys
        sys.stdout.flush()
        
        if request.headers:
            headers_dict = {k: v for k, v in request.headers.items() if k.lower() not in ['authorization', 'cookie']}
            if headers_dict:
                print(f"REQUEST HEADERS: {json.dumps(headers_dict, indent=2)}")
        
        body_bytes = None
        if request.method in ["POST", "PUT", "PATCH"]:
            try:
                body_bytes = await request.body()
                if body_bytes:
                    try:
                        body_json = json.loads(body_bytes.decode())
                        print(f"REQUEST BODY: {json.dumps(body_json, indent=2)}", flush=True)
                        import sys
                        sys.stdout.flush()
                    except Exception as e:
                        body_preview = body_bytes.decode()[:500] if body_bytes else ""
                        print(f"REQUEST BODY: {body_preview}", flush=True)
                        print(f"[MIDDLEWARE] JSON parse error: {e}", flush=True)
                    
                    original_receive = request._receive
                    async def receive():
                        return {"type": "http.request", "body": body_bytes}
                    request._receive = receive
                    print(f"[MIDDLEWARE] Restored request body stream, length: {len(body_bytes)}", flush=True)
            except Exception as e:
                print(f"Failed to read request body: {e}", flush=True)
                traceback.print_exc()
        
        print(f"[MIDDLEWARE] Calling next handler for {path}", flush=True)
        import sys
        import asyncio
        sys.stdout.flush()
        sys.stderr.flush()
        try:
            print(f"[MIDDLEWARE] About to call call_next", flush=True)
            sys.stdout.flush()
            print(f"[MIDDLEWARE] Creating task for call_next", flush=True)
            sys.stdout.flush()
            
            task = asyncio.create_task(call_next(request))
            print(f"[MIDDLEWARE] Task created, waiting...", flush=True)
            sys.stdout.flush()
            
            response = await asyncio.wait_for(task, timeout=300.0)
            print(f"[MIDDLEWARE] Handler returned for {path}", flush=True)
            sys.stdout.flush()
        except asyncio.TimeoutError:
            print(f"[MIDDLEWARE] TIMEOUT: Handler took more than 300 seconds", flush=True)
            sys.stdout.flush()
            raise HTTPException(status_code=504, detail="Request timeout")
        except Exception as e:
            print(f"[MIDDLEWARE] Handler raised exception for {path}: {e}", flush=True)
            traceback.print_exc()
            sys.stdout.flush()
            sys.stderr.flush()
            raise
        
        process_time = time.time() - start_time
        status_code = response.status_code
        
        print(f"RESPONSE: {method} {path} | Status: {status_code} | Time: {process_time:.3f}s")
        
        response.headers["X-Process-Time"] = str(process_time)
        return response


app.add_middleware(LoggingMiddleware)

try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except Exception as e:
    print(f"Warning: Could not mount static files: {e}", flush=True)


class PostResponse(BaseModel):
    id: int
    platform: str
    post_id: str
    brand: str
    keyword: str
    caption: Optional[str]
    author: Optional[str]
    url: Optional[str]
    sentiment_score: Optional[float]
    sentiment_label: Optional[str]
    created_at: str
    ingested_at: str
    
    class Config:
        from_attributes = True


class IngestRequest(BaseModel):
    brand: str = Field(...)
    keyword: str = Field(...)
    limit: int = Field(100, ge=1, le=1000)


class QueryRequest(BaseModel):
    brand: Optional[str] = None
    keyword: Optional[str] = None
    limit: int = Field(100, ge=1, le=1000)
    offset: int = Field(0, ge=0)


def process_and_save_post(
    post_data: dict,
    brand: str,
    keyword: str
):
    import sys
    sys.stdout.flush()
    
    post_id = post_data.get("post_id", "unknown")
    platform = post_data.get("platform", "unknown")
    
    print(f"[STEP 1] ========== BACKGROUND TASK STARTED ==========", flush=True)
    print(f"[STEP 1] Starting post processing: post_id={post_id}, platform={platform}, brand={brand}, keyword={keyword}", flush=True)
    print(f"[STEP 1] Post data keys: {list(post_data.keys())}", flush=True)
    sys.stdout.flush()
    
    try:
        print(f"[STEP 2] Creating storage service for post_id={post_id}", flush=True)
        sys.stdout.flush()
        
        storage_service = StorageService()
        
        caption = post_data.get("caption") or ""
        comments = post_data.get("comments")
        
        if comments is None:
            comments = []
        elif not isinstance(comments, list):
            comments = []
        
        print(f"[STEP 3] Extracted content: caption_length={len(caption)}, comments_count={len(comments)}", flush=True)
        print(f"[STEP 3] Caption preview: {caption[:100] if caption else 'None'}", flush=True)
        sys.stdout.flush()
        
        print(f"[STEP 4] Analyzing sentiment for post_id={post_id}", flush=True)
        sys.stdout.flush()
        sentiment_score, sentiment_label = analyze_post_sentiment(
            caption, comments
        )
        print(f"[STEP 5] Sentiment analysis complete: score={sentiment_score}, label={sentiment_label}", flush=True)
        sys.stdout.flush()
        
        print(f"[STEP 6] Saving post to JSON: post_id={post_id}", flush=True)
        print(f"[STEP 6] Brand: {brand}, Keyword: {keyword}", flush=True)
        sys.stdout.flush()
        saved_post = storage_service.save_post(
            post_data,
            brand,
            keyword,
            sentiment_score,
            sentiment_label
        )
        
        if saved_post:
            is_eligible = saved_post.get('is_eligible', False)
            if is_eligible:
                print(f"[STEP 7] ✅ Post saved successfully (ELIGIBLE): post_id={post_id}, id={saved_post.get('id')}", flush=True)
            else:
                print(f"[STEP 7] ✅ Post saved successfully (NOT ELIGIBLE, but saved as raw data): post_id={post_id}, id={saved_post.get('id')}", flush=True)
                print(f"[STEP 7] Post doesn't contain both '{brand}' and '{keyword}', but saved anyway", flush=True)
            print(f"[STEP 7] Posts file location: {storage_service.posts_file}", flush=True)
        else:
            print(f"[STEP 7] ❌ ERROR: Post was not saved: post_id={post_id}", flush=True)
        sys.stdout.flush()
        
        print(f"[STEP 8] Post processing completed: post_id={post_id}", flush=True)
        sys.stdout.flush()
        
    except Exception as e:
        print(f"[ERROR] ❌ Error processing post {post_id}: {e}", flush=True)
        traceback.print_exc()
        sys.stdout.flush()
        try:
            storage_service = StorageService()
            storage_service.save_to_dead_letter_queue(post_data, e)
            print(f"[STEP 9] Post added to dead-letter queue: post_id={post_id}", flush=True)
            sys.stdout.flush()
        except Exception as dlq_error:
            print(f"[ERROR] Failed to save to DLQ: {dlq_error}", flush=True)
            sys.stdout.flush()


@app.post("/api/v1/ingest")
async def ingest_posts(
    request: IngestRequest,
    background_tasks: BackgroundTasks
):
    import sys
    import os
    print("=" * 80, file=sys.stderr, flush=True)
    print("[INGEST ENTRY] ========== FUNCTION CALLED ==========", file=sys.stderr, flush=True)
    print(f"[INGEST ENTRY] PID: {os.getpid()}", file=sys.stderr, flush=True)
    print(f"[INGEST ENTRY] Function called", file=sys.stderr, flush=True)
    print(f"[INGEST ENTRY] Request: brand={request.brand}, keyword={request.keyword}, limit={request.limit}", file=sys.stderr, flush=True)
    print(f"[INGEST ENTRY] Starting ingestion", file=sys.stderr, flush=True)
    print("=" * 80, file=sys.stderr, flush=True)
    sys.stderr.flush()
    sys.stdout.flush()
    
    import sys
    try:
        print(f"[INGEST START] Request received: brand={request.brand}, keyword={request.keyword}, limit={request.limit}", flush=True)
        sys.stdout.flush()
        
        print(f"[INGEST STEP 1] Initializing ingestion service", flush=True)
        sys.stdout.flush()
        ingestion_service = IngestionService()
        print(f"[INGEST STEP 1] Ingestion service initialized successfully", flush=True)
        sys.stdout.flush()
        
        print(f"[INGEST STEP 2] Calling ingestion service to fetch posts", flush=True)
        print(f"[INGEST STEP 2] Parameters: brand={request.brand}, keyword={request.keyword}, limit={request.limit}", flush=True)
        sys.stdout.flush()
        try:
            posts = ingestion_service.ingest_posts(
                request.brand,
                request.keyword,
                request.limit
            )
            print(f"[INGEST STEP 2] Ingestion service returned successfully", flush=True)
            sys.stdout.flush()
        except Exception as e:
            print(f"[INGEST STEP 2] ERROR in ingest_posts: {e}", flush=True)
            traceback.print_exc()
            sys.stdout.flush()
            raise
        
        print(f"[INGEST STEP 3] Received {len(posts)} posts", flush=True)
        if len(posts) > 0:
            print(f"[INGEST STEP 3.1] First post sample: {json.dumps(posts[0], indent=2, default=str)[:500]}", flush=True)
        sys.stdout.flush()
        
        processed_count = 0
        queued_count = 0
        error_count = 0
        
        if len(posts) == 0:
            print("[INGEST STEP 3.WARNING] No posts returned from scraper! Check scraper logs.", flush=True)
            sys.stdout.flush()
        
        for idx, post_summary in enumerate(posts, 1):
            post_id = post_summary.get("post_id")
            print(f"[INGEST STEP 4.{idx}] Processing post {idx}/{len(posts)}: post_id={post_id}")
            print(f"[INGEST STEP 4.{idx}] Post summary keys: {list(post_summary.keys())}")
            
            try:
                print(f"[INGEST STEP 4.{idx}.1] Fetching post details for post_id={post_id}")
                post_url = post_summary.get("url", f"https://instagram.com/p/{post_id}")
                post_data = ingestion_service.instagram.fetch_post_details(post_id, post_url=post_url)
                
                print(f"[INGEST STEP 4.{idx}.2] Post details fetched: caption_length={len(post_data.get('caption', ''))}, comments_count={len(post_data.get('comments', []))}")
                
                post_data["brand"] = request.brand
                post_data["keyword"] = request.keyword
                
                print(f"[INGEST STEP 4.{idx}.2.5] Saving raw scraped data for post_id={post_id}")
                storage_service = StorageService()
                raw_saved = storage_service.save_raw_scraped_data(
                    post_data,
                    request.brand,
                    request.keyword
                )
                if raw_saved:
                    print(f"[INGEST STEP 4.{idx}.2.5] ✅ Raw data saved successfully for post_id={post_id}")
                else:
                    print(f"[INGEST STEP 4.{idx}.2.5] ⚠️ Warning: Failed to save raw data for post_id={post_id}")
                
                print(f"[INGEST STEP 4.{idx}.3] Queuing background task for post_id={post_id}")
                background_tasks.add_task(
                    process_and_save_post,
                    post_data,
                    request.brand,
                    request.keyword
                )
                queued_count += 1
                print(f"[INGEST STEP 4.{idx}.4] Background task queued successfully for post_id={post_id}")
                
            except SocialMediaAPIError as e:
                error_count += 1
                print(f"[INGEST STEP 4.{idx}.ERROR] Failed to fetch post {post_id}: {e}")
                try:
                    storage_service = StorageService()
                    storage_service.save_to_dead_letter_queue(
                        {"post_id": post_id, "platform": "instagram", "brand": request.brand, "keyword": request.keyword},
                        e
                    )
                    print(f"[INGEST STEP 4.{idx}.ERROR] Post added to dead-letter queue: post_id={post_id}")
                except Exception as dlq_error:
                    print(f"[INGEST STEP 4.{idx}.ERROR] Failed to save to DLQ: {dlq_error}")
        
        print(f"[INGEST STEP 5] Summary: total_posts={len(posts)}, queued={queued_count}, errors={error_count}")
        print(f"[INGEST COMPLETE] Request processed successfully")
        
        return {
            "status": "success",
            "message": f"Processing {len(posts)} posts",
            "posts_fetched": len(posts),
            "queued_for_processing": queued_count,
            "errors": error_count
        }
        
    except SocialMediaAPIError as e:
        print(f"[INGEST ERROR] Social media API error: {e}")
        raise HTTPException(status_code=503, detail=f"Social media API error: {str(e)}")
    except ValueError as e:
        print(f"[INGEST ERROR] Validation error: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {str(e)}")
    except Exception as e:
        print(f"[INGEST ERROR] Unexpected error: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/api/v1/posts", response_model=List[PostResponse])
async def get_posts(
    brand: Optional[str] = None,
    keyword: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    storage_service = StorageService()
    posts = storage_service.get_posts(brand, keyword, None, limit, offset)
    
    return posts


@app.get("/api/v1/posts/{post_id}", response_model=PostResponse)
async def get_post(
    post_id: str
):
    storage_service = StorageService()
    post = storage_service.get_post_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    return post


@app.get("/api/v1/dead-letter-queue")
async def get_dead_letter_queue(
    limit: int = 100,
    offset: int = 0
):
    storage_service = StorageService()
    entries = storage_service.get_dead_letter_queue(limit, offset)
    
    return entries


@app.get("/")
async def root():
    try:
        return FileResponse("static/index.html")
    except Exception as e:
        return {"message": "Web interface not available", "error": str(e)}


@app.get("/ingest")
async def ingest_page():
    try:
        return FileResponse("static/index.html")
    except Exception as e:
        return {"message": "Web interface not available", "error": str(e)}


@app.get("/api/v1/health")
async def health_check():
    print("[HEALTH] Health check called", flush=True)
    import sys
    sys.stdout.flush()
    return {"status": "healthy"}


@app.post("/api/v1/ingest/test")
async def ingest_test(request: IngestRequest):
    import sys
    print("=" * 80, flush=True)
    print("[TEST INGEST] Test endpoint called", flush=True)
    print(f"[TEST INGEST] Request: {request.brand}, {request.keyword}", flush=True)
    sys.stdout.flush()
    return {"status": "test", "message": "Endpoint is working"}


if __name__ == "__main__":
    import uvicorn
    from config import settings
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )
