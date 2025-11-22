from typing import Optional, Tuple
from config import settings


def analyze_sentiment(text: str) -> Tuple[Optional[float], Optional[str]]:
    if not text:
        return None, None
    
    print(f"Analyzing sentiment for text: {text[:50]}...")
    
    return 0.0, "neutral"


def analyze_post_sentiment(
    caption: Optional[str],
    comments: Optional[list]
) -> Tuple[Optional[float], Optional[str]]:
    all_text = []
    if caption:
        all_text.append(caption)
    
    if comments is None:
        comments = []
    
    if isinstance(comments, list):
        for comment in comments:
            comment_text = comment.get("text", "") if isinstance(comment, dict) else str(comment)
            if comment_text:
                all_text.append(comment_text)
    
    combined_text = " ".join(all_text)
    
    if not combined_text:
        return None, None
    
    return analyze_sentiment(combined_text)
