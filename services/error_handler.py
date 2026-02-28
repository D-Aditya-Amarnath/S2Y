"""
Error Recovery Agent
Handles failed track matches with retry strategies
"""

import time
from typing import Optional, Callable, Any

class ErrorHandler:
    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries
        self.retry_strategies = ['exact_match', 'topic_search', 'fuzzy_search', 'artist_only']
    
    def retry_with_fallback(self, func: Callable, *args, **kwargs) -> Any:
        """Call a function with retries and backoff. Main.py uses this for fallback."""
        return self.retry_with_backoff(func, *args, **kwargs)

    def retry_with_backoff(self, func: Callable, *args, **kwargs) -> Any:
        retry_delays = [0, 1, 2, 5]
        
        for attempt in range(self.max_retries):
            try:
                result = func(*args, **kwargs)
                if result:
                    return result
            except Exception as e:
                if attempt == self.max_retries - 1:
                    return None
            
            if attempt < len(retry_delays):
                time.sleep(retry_delays[attempt])
        
        return None
    
    def get_search_strategy(self, track_name: str, artist_name: str, attempt: int) -> str:
        strategies = {
            0: f"{track_name} {artist_name} official audio",
            1: f"{track_name} {artist_name} topic",
            2: f"{track_name} {artist_name}",
            3: f"{artist_name} {track_name[:20]}"
        }
        return strategies.get(attempt, f"{track_name} {artist_name}")
    
    def should_retry(self, error: Exception, attempt: int) -> bool:
        if attempt >= self.max_retries:
            return False
        
        if isinstance(error, (ConnectionError, TimeoutError)):
            return True
        
        error_str = str(error).lower()
        if 'rate limit' in error_str or 'quota' in error_str:
            return True
        
        if 'auth' in error_str or 'permission' in error_str:
            return False
        
        return True
    
    def handle_quota_exceeded(self, platform: str):
        if platform == 'youtube':
            print("\n⚠️  YouTube API quota exceeded!")
            print("Daily quota: 10,000 units")
            print("Quota resets at midnight Pacific Time")
        elif platform == 'spotify':
            print("\n⚠️  Spotify API rate limit reached")
            print("Waiting 60 seconds...")
            time.sleep(60)
    
    def alternative_match_strategies(self, track_name: str, artist_name: str) -> list:
        strategies = []
        
        if 'feat' in track_name.lower() or 'ft.' in track_name.lower():
            clean_name = track_name.split('feat')[0].split('ft.')[0].strip()
            strategies.append(f"{clean_name} {artist_name}")
        
        if '(' in track_name:
            clean_name = track_name.split('(')[0].strip()
            strategies.append(f"{clean_name} {artist_name}")
        
        if ',' in artist_name or '&' in artist_name:
            first_artist = artist_name.split(',')[0].split('&')[0].strip()
            strategies.append(f"{track_name} {first_artist}")
        
        return strategies
    
    def categorize_error(self, error: Exception) -> str:
        error_str = str(error).lower()
        
        if 'quota' in error_str or 'limit' in error_str:
            return 'quota_exceeded'
        elif '403' in error_str or 'forbidden' in error_str:
            return 'forbidden_error'
        elif 'auth' in error_str or 'unauthorized' in error_str:
            return 'authentication_error'
        elif 'network' in error_str or 'connection' in error_str:
            return 'network_error'
        elif 'timeout' in error_str:
            return 'timeout_error'
        elif 'not found' in error_str:
            return 'not_found'
        else:
            return 'unknown_error'
    
    def get_error_message(self, error_category: str) -> str:
        messages = {
            'quota_exceeded': "⚠️  API quota exceeded. Please wait or try tomorrow.",
            'authentication_error': "🔐 Authentication failed. Please reconnect.",
            'forbidden_error': "🚫 Access Forbidden. Spotify Dev Mode now requires owning the playlist or having Premium.",
            'network_error': "🌐 Network error. Check your connection.",
            'timeout_error': "⏱️  Request timed out. Retrying...",
            'not_found': "🔍 Track not found. Trying alternative search...",
            'unknown_error': "❌ An error occurred. Retrying..."
        }
        return messages.get(error_category, "❌ An error occurred.")