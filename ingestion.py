import time
import random
import traceback
from typing import List, Dict, Optional, Any
from datetime import datetime
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    RetryError
)
import requests
from config import settings
from browser_scraper import InstagramBrowserScraper


class RateLimiter:
    
    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self.min_delay = 60.0 / requests_per_minute
        self.last_request_time = 0.0
    
    def wait_if_needed(self):
        print(f"[RATE LIMITER] Checking rate limit")
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        min_delay_needed = max(0, self.min_delay - time_since_last)
        jitter = random.uniform(0, min(settings.request_delay_max - settings.request_delay_min, 0.1))
        delay = min_delay_needed + jitter
        
        print(f"[RATE LIMITER] Calculated delay: {delay}s")
        
        if delay > 0 and delay < 0.5:
            print(f"[RATE LIMITER] Sleeping for {delay}s")
            time.sleep(delay)
        
        self.last_request_time = time.time()
        print(f"[RATE LIMITER] Rate limit check complete")


class SocialMediaAPIError(Exception):
    pass


class RateLimitError(SocialMediaAPIError):
    pass


class BotDetectedError(SocialMediaAPIError):
    pass


class InstagramIngester:
    
    def __init__(self, use_browser: bool = True):
        self.rate_limiter = RateLimiter(settings.rate_limit_requests_per_minute)
        self.api_key = settings.instagram_api_key
        self.access_token = settings.instagram_access_token
        self.use_browser = use_browser
        self.username = settings.instagram_username
        self.password = settings.instagram_password
        self.browser_scraper = None
        print(f"[INSTAGRAM INGESTER] Initialized - use_browser={use_browser}, has_api_key={bool(self.api_key)}, has_access_token={bool(self.access_token)}, has_credentials={bool(self.username and self.password)}")
    
    @retry(
        stop=stop_after_attempt(settings.max_retries),
        wait=wait_exponential(
            multiplier=settings.retry_base_delay,
            max=settings.retry_max_delay
        ),
        retry=retry_if_exception_type((requests.RequestException, RateLimitError)),
        reraise=True
    )
    def fetch_posts(self, brand: str, keyword: str, limit: int = 100) -> List[Dict[str, Any]]:
        if self.use_browser:
            print(f"[INSTAGRAM BROWSER] Using browser scraper - brand={brand}, keyword={keyword}, limit={limit}")
            try:
                self.rate_limiter.wait_if_needed()
                
                if not self.browser_scraper:
                    print("[INSTAGRAM BROWSER] Creating new browser scraper instance...")
                    self.browser_scraper = InstagramBrowserScraper(headless=False, username=self.username, password=self.password)
                else:
                    print("[INSTAGRAM BROWSER] Reusing existing browser scraper instance...")
                
                posts = self.browser_scraper.search_hashtag(brand, keyword, limit)
                print(f"[INSTAGRAM BROWSER] Browser scraper returned {len(posts)} posts")
                print(f"[INSTAGRAM BROWSER] Browser instance kept alive for future operations")
                return posts
            except Exception as e:
                print(f"[INSTAGRAM BROWSER] ERROR: Browser scraping failed: {e}")
                traceback.print_exc()
                return []
        
        print(f"[INSTAGRAM API] Step 1: Rate limiter check")
        try:
            self.rate_limiter.wait_if_needed()
            print(f"[INSTAGRAM API] Step 1: Rate limiter check complete")
        except Exception as e:
            print(f"[INSTAGRAM API] Step 1.ERROR: Rate limiter failed: {e}")
            raise
        
        try:
            print(f"[INSTAGRAM API] Step 2: Starting fetch - brand={brand}, keyword={keyword}, limit={limit}")
            
            print(f"[INSTAGRAM API] Step 2.1: Checking access token - token_length={len(self.access_token) if self.access_token else 0}")
            if not self.access_token:
                print("[INSTAGRAM API] Step 2.ERROR: Access token not configured, returning empty results")
                print("[INSTAGRAM API] Returning empty list immediately")
                return []
            
            print(f"[INSTAGRAM API] Step 2.2: Access token is configured, proceeding with API call")
            
            search_query = f"{brand} {keyword}"
            url = "https://graph.instagram.com/v18.0/ig_hashtag_search"
            params = {
                "user_id": "me",
                "q": search_query,
                "access_token": self.access_token
            }
            
            print(f"[INSTAGRAM API] Step 3: Making API request - URL={url}, query={search_query}")
            print(f"[INSTAGRAM API] Step 3: Request params (masked token): user_id={params.get('user_id')}, q={params.get('q')}, access_token={'***' + params.get('access_token', '')[-10:] if params.get('access_token') else 'None'}")
            
            try:
                print(f"[INSTAGRAM API] Step 3.1: Sending HTTP GET request to Instagram API")
                response = requests.get(url, params=params, timeout=10)
                print(f"[INSTAGRAM API] Step 4: API response received - status_code={response.status_code}")
                print(f"[INSTAGRAM API] Step 4.1: Response headers: {dict(response.headers)}")
                print(f"[INSTAGRAM API] Step 4.2: Response body preview: {response.text[:500]}")
            except requests.Timeout:
                print("[INSTAGRAM API] Step 3.ERROR: Request timeout after 10 seconds")
                raise SocialMediaAPIError("Instagram API request timeout")
            except requests.RequestException as e:
                print(f"[INSTAGRAM API] Step 3.ERROR: Request failed: {e}", exc_info=True)
                raise
            
            if response.status_code == 429:
                print("[INSTAGRAM API] Step 4.ERROR: Rate limit exceeded")
                raise RateLimitError("Instagram API rate limit exceeded")
            
            if response.status_code == 403:
                print("[INSTAGRAM API] Step 4.ERROR: Bot detection triggered")
                raise BotDetectedError("Bot detection triggered by Instagram")
            
            response.raise_for_status()
            
            print(f"[INSTAGRAM API] Step 5: Parsing response JSON")
            data = response.json()
            posts = []
            
            if "data" in data:
                print(f"[INSTAGRAM API] Step 6: Processing {len(data['data'])} items from response")
                for idx, item in enumerate(data["data"][:limit], 1):
                    post_id = item.get("id", "")
                    posts.append({
                        "post_id": post_id,
                        "platform": "instagram"
                    })
                    print(f"[INSTAGRAM API] Step 6.{idx}: Added post_id={post_id}")
            else:
                print(f"[INSTAGRAM API] Step 6: No 'data' field in response: {data}")
            
            print(f"[INSTAGRAM API] Step 7: Fetch complete - total_posts={len(posts)}")
            return posts
            
        except requests.RequestException as e:
            print(f"Instagram API request failed: {e}")
            raise SocialMediaAPIError(f"Instagram API error: {e}")
    
    def fetch_post_details(self, post_id: str, post_url: Optional[str] = None) -> Dict[str, Any]:
        if self.use_browser and post_url:
            print(f"[INSTAGRAM BROWSER] Using browser scraper for post details: {post_url}")
            try:
                self.rate_limiter.wait_if_needed()
                
                if not self.browser_scraper:
                    print("[INSTAGRAM BROWSER] Creating browser scraper instance for post details...")
                    self.browser_scraper = InstagramBrowserScraper(headless=False, username=self.username, password=self.password)
                else:
                    print("[INSTAGRAM BROWSER] Reusing existing browser scraper instance for post details...")
                
                result = self.browser_scraper.fetch_post_details(post_url)
                print(f"[INSTAGRAM BROWSER] Browser scraper returned post details")
                print(f"[INSTAGRAM BROWSER] Browser instance kept alive for future operations")
                return result
            except Exception as e:
                print(f"[INSTAGRAM BROWSER] ERROR: Browser scraping failed: {e}")
                traceback.print_exc()
                return {
                    "post_id": post_id,
                    "platform": "instagram",
                    "caption": "",
                    "comments": [],
                    "author": "",
                    "url": post_url or f"https://instagram.com/p/{post_id}"
                }
        
        print(f"[INSTAGRAM DETAILS] Step 1: Rate limiter check for post_id={post_id}")
        self.rate_limiter.wait_if_needed()
        
        print(f"[INSTAGRAM DETAILS] Step 2: Starting fetch for post_id={post_id}")
        
        if not self.access_token:
            print(f"[INSTAGRAM DETAILS] Step 2.ERROR: Access token not configured for post_id={post_id}")
            return {
                "post_id": post_id,
                "platform": "instagram",
                "caption": "",
                "comments": [],
                "author": "",
                "url": f"https://instagram.com/p/{post_id}"
            }
        
        try:
            url = f"https://graph.instagram.com/v18.0/{post_id}"
            params = {
                "fields": "id,caption,media_type,media_url,permalink,username,timestamp,comments_count",
                "access_token": self.access_token
            }
            
            print(f"[INSTAGRAM DETAILS] Step 3: Making API request for post_id={post_id}")
            response = requests.get(url, params=params, timeout=30)
            print(f"[INSTAGRAM DETAILS] Step 4: API response received - status_code={response.status_code} for post_id={post_id}")
            response.raise_for_status()
            
            data = response.json()
            print(f"[INSTAGRAM DETAILS] Step 5: Parsed post data - caption_length={len(data.get('caption', ''))}, comments_count={data.get('comments_count', 0)}")
            
            comments = []
            if data.get("comments_count", 0) > 0:
                print(f"[INSTAGRAM DETAILS] Step 6: Fetching comments for post_id={post_id}")
                comments_url = f"https://graph.instagram.com/v18.0/{post_id}/comments"
                comments_params = {
                    "fields": "id,text,username,timestamp",
                    "access_token": self.access_token
                }
                comments_response = requests.get(comments_url, params=comments_params, timeout=30)
                if comments_response.status_code == 200:
                    comments_data = comments_response.json()
                    comments = [{"text": c.get("text", ""), "author": c.get("username", "")} 
                               for c in comments_data.get("data", [])]
                    print(f"[INSTAGRAM DETAILS] Step 6: Fetched {len(comments)} comments for post_id={post_id}")
                else:
                    print(f"[INSTAGRAM DETAILS] Step 6: Failed to fetch comments - status_code={comments_response.status_code}")
            
            result = {
                "post_id": post_id,
                "platform": "instagram",
                "caption": data.get("caption", ""),
                "comments": comments,
                "author": data.get("username", ""),
                "url": data.get("permalink", f"https://instagram.com/p/{post_id}")
            }
            print(f"[INSTAGRAM DETAILS] Step 7: Post details fetch complete for post_id={post_id}")
            return result
        except requests.RequestException as e:
            print(f"[INSTAGRAM DETAILS] ERROR: Failed to fetch post details for post_id={post_id}: {e}")
            return {
                "post_id": post_id,
                "platform": "instagram",
                "caption": "",
                "comments": [],
                "author": "",
                "url": f"https://instagram.com/p/{post_id}"
            }


class IngestionService:
    
    def __init__(self):
        self.instagram = InstagramIngester()
    
    def ingest_posts(
        self,
        brand: str,
        keyword: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        print(f"[INGESTION SERVICE] Starting ingest_posts: brand={brand}, keyword={keyword}, limit={limit}")
        try:
            print(f"[INGESTION SERVICE] Calling Instagram ingester")
            result = self.instagram.fetch_posts(brand, keyword, limit)
            print(f"[INGESTION SERVICE] Instagram ingester returned {len(result)} posts")
            return result
        except RetryError as e:
            print(f"[INGESTION SERVICE] Failed to ingest posts after retries: {e}")
            raise
        except SocialMediaAPIError as e:
            print(f"[INGESTION SERVICE] Social media API error: {e}")
            raise
        except Exception as e:
            print(f"[INGESTION SERVICE] Unexpected error: {e}")
            traceback.print_exc()
            raise
