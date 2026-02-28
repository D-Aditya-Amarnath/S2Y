"""
Batch Processing Agent
Handles efficient processing of large playlists with rate limiting
"""

import time
from typing import List, Dict, Callable, Any
from datetime import datetime

class BatchManager:
    def __init__(self, batch_size: int = 10, delay_between_batches: float = 1.0):
        self.batch_size = batch_size
        self.delay_between_batches = delay_between_batches
        self.spotify_delay = 0.1
        self.youtube_delay = 0.5
        self.spotify_requests = 0
        self.youtube_requests = 0
        self.last_spotify_request = None
        self.last_youtube_request = None
    
    def create_batches(self, items: List[Any]) -> List[List[Any]]:
        return [items[i:i + self.batch_size] for i in range(0, len(items), self.batch_size)]
    
    def process_in_batches(self, items: List[Any], process_func: Callable, platform: str = 'spotify') -> List[Any]:
        results = []
        total_batches = (len(items) + self.batch_size - 1) // self.batch_size
        
        for batch_num in range(0, len(items), self.batch_size):
            batch = items[batch_num:batch_num + self.batch_size]
            current_batch = batch_num // self.batch_size + 1
            
            batch_results = []
            for item in batch:
                self._apply_rate_limit(platform)
                result = process_func(item)
                batch_results.append(result)
            
            results.extend(batch_results)
            
            if current_batch < total_batches:
                time.sleep(self.delay_between_batches)
        
        return results
    
    def _apply_rate_limit(self, platform: str):
        now = time.time()
        
        if platform == 'spotify':
            if self.last_spotify_request:
                elapsed = now - self.last_spotify_request
                if elapsed < self.spotify_delay:
                    time.sleep(self.spotify_delay - elapsed)
            self.last_spotify_request = time.time()
            self.spotify_requests += 1
        elif platform == 'youtube':
            if self.last_youtube_request:
                elapsed = now - self.last_youtube_request
                if elapsed < self.youtube_delay:
                    time.sleep(self.youtube_delay - elapsed)
            self.last_youtube_request = time.time()
            self.youtube_requests += 1
    
    def estimate_time(self, num_tracks: int, platform: str) -> float:
        if platform == 'spotify':
            base_time = num_tracks * 0.1
        else:
            base_time = num_tracks * 3.0
        
        num_batches = (num_tracks + self.batch_size - 1) // self.batch_size
        batch_overhead = num_batches * self.delay_between_batches
        return base_time + batch_overhead
    
    def get_estimate_message(self, num_tracks: int, platform: str) -> str:
        seconds = self.estimate_time(num_tracks, platform)
        
        if seconds < 60:
            return f"~{int(seconds)} seconds"
        elif seconds < 3600:
            minutes = seconds / 60
            return f"~{int(minutes)} minutes"
        else:
            hours = seconds / 3600
            return f"~{hours:.1f} hours"
    
    def get_progress_stats(self, completed: int, total: int, start_time: datetime) -> Dict:
        elapsed = (datetime.now() - start_time).total_seconds()
        
        if completed > 0:
            avg_time_per_item = elapsed / completed
            remaining = total - completed
            eta_seconds = avg_time_per_item * remaining
        else:
            avg_time_per_item = 0
            eta_seconds = 0
        
        return {
            'completed': completed,
            'total': total,
            'percentage': (completed / total * 100) if total > 0 else 0,
            'elapsed_seconds': elapsed,
            'eta_seconds': eta_seconds,
            'avg_time_per_item': avg_time_per_item
        }
    
    def format_progress_message(self, stats: Dict) -> str:
        completed = stats['completed']
        total = stats['total']
        pct = stats['percentage']
        
        elapsed_mins = int(stats['elapsed_seconds'] / 60)
        eta_mins = int(stats['eta_seconds'] / 60)
        
        msg = f"Progress: {completed}/{total} ({pct:.1f}%)"
        
        if elapsed_mins > 0:
            msg += f" | Elapsed: {elapsed_mins}m"
        
        if eta_mins > 0:
            msg += f" | ETA: {eta_mins}m"
        
        return msg