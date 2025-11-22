import re
from unidecode import unidecode
from typing import List, Optional


def normalize_text(text: str) -> str:
    if not text:
        return ""
    
    text = re.sub(r'[^\w\s]', '', text)
    text = unidecode(text)
    text = text.lower()
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text


def contains_both_words(text: str, brand: str, keyword: str) -> bool:
    if not text:
        return False
    
    normalized_text = normalize_text(text)
    normalized_brand = normalize_text(brand)
    normalized_keyword = normalize_text(keyword)
    
    brand_found = normalized_brand in normalized_text
    keyword_found = normalized_keyword in normalized_text
    
    return brand_found and keyword_found


def is_post_eligible(
    caption: Optional[str],
    comments: List[str],
    brand: str,
    keyword: str
) -> bool:
    if caption and contains_both_words(caption, brand, keyword):
        return True
    
    for comment in comments:
        if comment and contains_both_words(comment, brand, keyword):
            return True
    
    return False
