import json
import os
import traceback
from typing import List, Dict, Any, Optional
from datetime import datetime
from filter import is_post_eligible
from ingestion import SocialMediaAPIError
from config import settings


class StorageService:
    
    def __init__(self):
        self.storage_dir = settings.json_storage_path
        self.posts_file = os.path.join(self.storage_dir, "posts.json")
        self.dlq_file = os.path.join(self.storage_dir, "dead_letter_queue.json")
        self.raw_data_file = os.path.join(self.storage_dir, "raw_data.json")
        self._ensure_storage_directory()
    
    def _ensure_storage_directory(self):
        os.makedirs(self.storage_dir, exist_ok=True)
        print(f"[STORAGE] Storage directory ensured: {self.storage_dir}")
    
    def _load_posts(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.posts_file):
            return []
        try:
            with open(self.posts_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[STORAGE] Error loading posts: {e}")
            return []
    
    def _save_posts(self, posts: List[Dict[str, Any]]):
        try:
            print(f"[STORAGE] _save_posts called with {len(posts)} posts")
            print(f"[STORAGE] Posts file path: {self.posts_file}")
            print(f"[STORAGE] Posts file absolute path: {os.path.abspath(self.posts_file)}")
            print(f"[STORAGE] Storage directory exists: {os.path.exists(self.storage_dir)}")
            print(f"[STORAGE] Storage directory: {self.storage_dir}")
            
            if not os.path.exists(self.storage_dir):
                print(f"[STORAGE] Creating storage directory: {self.storage_dir}")
                os.makedirs(self.storage_dir, exist_ok=True)
            
            print(f"[STORAGE] Writing {len(posts)} posts to {self.posts_file}")
            with open(self.posts_file, 'w', encoding='utf-8') as f:
                json.dump(posts, f, indent=2, ensure_ascii=False, default=str)
            
            if os.path.exists(self.posts_file):
                file_size = os.path.getsize(self.posts_file)
                print(f"[STORAGE] ✅ Posts file saved successfully! Size: {file_size} bytes")
            else:
                print(f"[STORAGE] ❌ ERROR: Posts file was not created!")
        except Exception as e:
            print(f"[STORAGE] ❌ ERROR saving posts: {e}")
            traceback.print_exc()
            raise
    
    def _load_dlq(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.dlq_file):
            return []
        try:
            with open(self.dlq_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[STORAGE] Error loading DLQ: {e}")
            return []
    
    def _save_dlq(self, dlq_entries: List[Dict[str, Any]]):
        try:
            with open(self.dlq_file, 'w', encoding='utf-8') as f:
                json.dump(dlq_entries, f, indent=2, ensure_ascii=False, default=str)
        except Exception as e:
            print(f"[STORAGE] Error saving DLQ: {e}")
            traceback.print_exc()
            raise
    
    def _load_raw_data(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.raw_data_file):
            return []
        try:
            with open(self.raw_data_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[STORAGE] Error loading raw data: {e}")
            return []
    
    def _save_raw_data(self, raw_data: List[Dict[str, Any]]):
        try:
            print(f"[STORAGE] Saving {len(raw_data)} raw data entries to {self.raw_data_file}")
            with open(self.raw_data_file, 'w', encoding='utf-8') as f:
                json.dump(raw_data, f, indent=2, ensure_ascii=False, default=str)
            print(f"[STORAGE] ✅ Raw data saved successfully to {self.raw_data_file}")
        except Exception as e:
            print(f"[STORAGE] ❌ ERROR saving raw data: {e}")
            traceback.print_exc()
            raise
    
    def save_raw_scraped_data(
        self,
        post_data: Dict[str, Any],
        brand: str,
        keyword: str
    ) -> bool:
        try:
            if post_data is None:
                print("[STORAGE] ERROR: post_data is None for raw data save")
                return False
            
            post_id = post_data.get("post_id")
            if not post_id:
                print("[STORAGE] ERROR: post_id is missing for raw data save")
                return False
            
            platform = post_data.get("platform", "unknown")
            print(f"[STORAGE] Saving raw scraped data: post_id={post_id}, platform={platform}")
            
            raw_data_list = self._load_raw_data()
            
            existing_idx = None
            for idx, entry in enumerate(raw_data_list):
                if entry.get("post_id") == post_id and entry.get("platform") == platform:
                    existing_idx = idx
                    break
            
            raw_entry = {
                "id": len(raw_data_list) + 1 if existing_idx is None else existing_idx + 1,
                "platform": platform,
                "post_id": post_id,
                "brand": brand,
                "keyword": keyword,
                "scraped_at": datetime.utcnow().isoformat(),
                "raw_data": post_data.copy()
            }
            
            if existing_idx is not None:
                print(f"[STORAGE] Updating existing raw data entry for post_id={post_id}")
                raw_data_list[existing_idx] = raw_entry
            else:
                print(f"[STORAGE] Adding new raw data entry for post_id={post_id}")
                raw_data_list.append(raw_entry)
            
            self._save_raw_data(raw_data_list)
            print(f"[STORAGE] ✅ Raw scraped data saved: post_id={post_id}")
            return True
            
        except Exception as e:
            print(f"[STORAGE] ❌ ERROR saving raw scraped data: {e}")
            traceback.print_exc()
            return False
    
    def save_post(
        self,
        post_data: Dict[str, Any],
        brand: str,
        keyword: str,
        sentiment_score: Optional[float] = None,
        sentiment_label: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        try:
            if post_data is None:
                print("[STORAGE] ERROR: post_data is None")
                return None
            
            platform = post_data.get("platform") or ""
            platform = str(platform).lower()
            post_id = post_data.get("post_id")
            
            if not post_id:
                print("[STORAGE] ERROR: post_id is missing")
                return None
            
            print(f"[STORAGE] Step 1: Starting save operation for post_id={post_id}")
            
            caption = post_data.get("caption")
            comments = post_data.get("comments")
            
            if caption is None:
                caption = ""
            else:
                try:
                    caption = str(caption)
                except Exception:
                    caption = ""
            
            if comments is None:
                comments = []
            elif not isinstance(comments, list):
                try:
                    comments = list(comments) if comments else []
                except Exception:
                    comments = []
            
            try:
                caption_len = len(caption) if caption is not None else 0
            except (TypeError, AttributeError):
                caption_len = 0
            
            try:
                comments_count = len(comments) if comments is not None else 0
            except (TypeError, AttributeError):
                comments_count = 0
            
            print(f"[STORAGE] Step 2: Extracted data - caption_length={caption_len}, comments_count={comments_count}")
            
            comment_texts = []
            if comments and isinstance(comments, list):
                for c in comments:
                    try:
                        if isinstance(c, dict):
                            comment_texts.append(c.get("text", ""))
                        else:
                            comment_texts.append(str(c))
                    except Exception:
                        comment_texts.append("")
            
            print(f"[STORAGE] Step 3: Checking eligibility - brand={brand}, keyword={keyword}")
            is_eligible = is_post_eligible(caption, comment_texts, brand, keyword)
            if is_eligible:
                print(f"[STORAGE] Step 3.RESULT: Post {post_id} IS eligible")
            else:
                print(f"[STORAGE] Step 3.RESULT: Post {post_id} is NOT eligible (brand={brand}, keyword={keyword})")
                print(f"[STORAGE] Step 3.INFO: Post will be saved anyway as raw data (all ingested posts are saved regardless of eligibility)")
            
            try:
                posts = self._load_posts()
                
                existing_post_idx = None
                for idx, post in enumerate(posts):
                    if post.get("post_id") == post_id and post.get("platform") == platform:
                        existing_post_idx = idx
                        break
                
                post_entry = {
                    "id": len(posts) + 1 if existing_post_idx is None else existing_post_idx + 1,
                    "platform": platform,
                    "post_id": post_id,
                    "brand": brand,
                    "keyword": keyword,
                    "caption": caption,
                    "author": post_data.get("author", ""),
                    "url": post_data.get("url", ""),
                    "sentiment_score": sentiment_score,
                    "sentiment_label": sentiment_label,
                    "is_eligible": is_eligible,
                    "created_at": post_data.get("created_at", datetime.utcnow().isoformat()),
                    "ingested_at": datetime.utcnow().isoformat(),
                    "comments": []
                }
                
                print(f"[STORAGE] Step 4: Processing {len(comments)} comments")
                for idx, comment_data in enumerate(comments, 1):
                    comment_text = comment_data.get("text", "") if isinstance(comment_data, dict) else str(comment_data)
                    comment_id = comment_data.get("comment_id", "") if isinstance(comment_data, dict) else ""
                    comment_author = comment_data.get("author", "") if isinstance(comment_data, dict) else ""
                    
                    comment_entry = {
                        "comment_id": comment_id or f"{post_id}_comment_{idx}",
                        "text": comment_text,
                        "author": comment_author,
                        "created_at": comment_data.get("created_at", datetime.utcnow().isoformat()) if isinstance(comment_data, dict) else datetime.utcnow().isoformat()
                    }
                    post_entry["comments"].append(comment_entry)
                    print(f"[STORAGE] Step 4.{idx}: Added comment {idx}/{len(comments)}")
                
                if existing_post_idx is not None:
                    print(f"[STORAGE] Step 5: Updating existing post {post_id}")
                    posts[existing_post_idx] = post_entry
                else:
                    print(f"[STORAGE] Step 5: Adding new post {post_id}")
                    posts.append(post_entry)
                
                print(f"[STORAGE] Step 6: Saving {len(posts)} posts to JSON")
                self._save_posts(posts)
                print(f"[STORAGE] ✅ Step 7: Successfully saved post {post_id} (platform={platform}, brand={brand}, keyword={keyword})")
                print(f"[STORAGE] 📁 Posts file: {self.posts_file}")
                print(f"[STORAGE] ⏰ Saved at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                return post_entry
                
            except Exception as e:
                print(f"[STORAGE] Step 6.ERROR: Error saving post {post_id}: {e}")
                traceback.print_exc()
                raise
        
        except Exception as e:
            print(f"[STORAGE] ERROR: Unexpected error in save_post: {e}")
            traceback.print_exc()
            raise
    
    def save_to_dead_letter_queue(
        self,
        post_data: Dict[str, Any],
        error: Exception,
        retry_count: int = 0
    ):
        try:
            dlq_entries = self._load_dlq()
            
            dlq_entry = {
                "id": len(dlq_entries) + 1,
                "platform": post_data.get("platform", "unknown"),
                "post_id": post_data.get("post_id", "unknown"),
                "brand": post_data.get("brand", ""),
                "keyword": post_data.get("keyword", ""),
                "error_message": str(error),
                "error_type": type(error).__name__,
                "retry_count": retry_count,
                "original_data": post_data,
                "first_failed_at": datetime.utcnow().isoformat(),
                "last_failed_at": datetime.utcnow().isoformat()
            }
            
            dlq_entries.append(dlq_entry)
            self._save_dlq(dlq_entries)
            print(f"Saved post to dead-letter queue: {post_data.get('post_id')} - {error}")
            
        except Exception as e:
            print(f"Failed to save to dead-letter queue: {e}")
            traceback.print_exc()
    
    def get_posts(
        self,
        brand: Optional[str] = None,
        keyword: Optional[str] = None,
        platform: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        posts = self._load_posts()
        
        filtered_posts = posts
        
        if brand:
            filtered_posts = [p for p in filtered_posts if p.get("brand") == brand]
        if keyword:
            filtered_posts = [p for p in filtered_posts if p.get("keyword") == keyword]
        if platform:
            filtered_posts = [p for p in filtered_posts if p.get("platform") == platform.lower()]
        
        filtered_posts.sort(key=lambda x: x.get("ingested_at", ""), reverse=True)
        
        return filtered_posts[offset:offset + limit]
    
    def get_post_by_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        posts = self._load_posts()
        for post in posts:
            if post.get("post_id") == post_id:
                return post
        return None
    
    def get_dead_letter_queue(
        self,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        dlq_entries = self._load_dlq()
        dlq_entries.sort(key=lambda x: x.get("last_failed_at", ""), reverse=True)
        return dlq_entries[offset:offset + limit]
