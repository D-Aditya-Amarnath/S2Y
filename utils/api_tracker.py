"""
API Usage Tracker
Tracks and logs API requests for Spotify and YouTube with quota monitoring
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Optional

class APIUsageTracker:
    """
    Tracks API usage for Spotify and YouTube APIs
    Monitors quota limits and provides usage statistics
    """
    
    # YouTube API costs (in quota units)
    YOUTUBE_COSTS = {
        'search': 100,
        'get_video_stats': 1,
        'create_playlist': 50,
        'add_to_playlist': 50,
        'get_playlists': 1,
        'get_playlist_items': 1,
        'delete_playlist': 50
    }
    
    YOUTUBE_DAILY_QUOTA = 10000  # Default quota
    
    def __init__(self, storage_file: Path):
        self.storage_file = storage_file
        self.data = self._load_data()
    
    def _load_data(self) -> Dict:
        """Load usage data from file"""
        if self.storage_file.exists():
            try:
                with open(self.storage_file, 'r') as f:
                    data = json.load(f)
                    # Reset if it's a new day
                    if self._is_new_day(data.get('last_reset')):
                        return self._init_data()
                    return data
            except json.JSONDecodeError:
                return self._init_data()
        return self._init_data()
    
    def _save_data(self):
        """Save usage data to file"""
        with open(self.storage_file, 'w') as f:
            json.dump(self.data, f, indent=2)
    
    def _init_data(self) -> Dict:
        """Initialize empty usage data"""
        return {
            'last_reset': datetime.now().isoformat(),
            'spotify': {},
            'youtube': {},
            'youtube_quota_used': 0,
            'sessions': []
        }
    
    def _is_new_day(self, last_reset: Optional[str]) -> bool:
        """Check if it's a new day since last reset"""
        if not last_reset:
            return True
        
        last_reset_dt = datetime.fromisoformat(last_reset)
        now = datetime.now()
        
        # Reset at midnight Pacific Time (YouTube quota reset time)
        # Simplified: reset after 24 hours
        return (now - last_reset_dt) > timedelta(hours=24)
    
    def track_request(self, platform: str, endpoint: str, cost: int = 1):
        """
        Track an API request
        
        Args:
            platform: 'spotify' or 'youtube'
            endpoint: API endpoint name
            cost: Quota cost (for YouTube)
        """
        # Increment counter
        if endpoint not in self.data[platform]:
            self.data[platform][endpoint] = {
                'count': 0,
                'total_cost': 0
            }
        
        self.data[platform][endpoint]['count'] += 1
        
        if platform == 'youtube':
            self.data[platform][endpoint]['total_cost'] += cost
            self.data['youtube_quota_used'] += cost
        
        self._save_data()
    
    def get_usage_stats(self) -> Dict:
        """Get usage statistics"""
        return {
            'spotify': self.data['spotify'],
            'youtube': self.data['youtube'],
            'youtube_quota': {
                'used': self.data['youtube_quota_used'],
                'limit': self.YOUTUBE_DAILY_QUOTA,
                'remaining': self.YOUTUBE_DAILY_QUOTA - self.data['youtube_quota_used'],
                'percentage': (self.data['youtube_quota_used'] / self.YOUTUBE_DAILY_QUOTA) * 100
            },
            'last_reset': self.data['last_reset']
        }
    
    def get_youtube_quota_remaining(self) -> int:
        """Get remaining YouTube quota"""
        return self.YOUTUBE_DAILY_QUOTA - self.data['youtube_quota_used']
    
    def can_make_youtube_request(self, cost: int) -> bool:
        """Check if YouTube request can be made without exceeding quota"""
        return (self.data['youtube_quota_used'] + cost) <= self.YOUTUBE_DAILY_QUOTA
    
    def estimate_youtube_quota(self, num_tracks: int, operation: str = 'transfer') -> int:
        """
        Estimate YouTube quota needed for operation
        
        Args:
            num_tracks: Number of tracks
            operation: 'transfer' or 'search'
        
        Returns:
            Estimated quota units
        """
        if operation == 'transfer':
            # Search + get video stats + add to playlist per track
            # Plus create playlist
            search_cost = num_tracks * self.YOUTUBE_COSTS['search']
            stats_cost = num_tracks * self.YOUTUBE_COSTS['get_video_stats'] * 3  # avg 3 results
            add_cost = num_tracks * self.YOUTUBE_COSTS['add_to_playlist']
            playlist_cost = self.YOUTUBE_COSTS['create_playlist']
            
            return search_cost + stats_cost + add_cost + playlist_cost
        
        elif operation == 'search':
            return num_tracks * self.YOUTUBE_COSTS['search']
        
        return 0
    
    def get_quota_warning(self) -> Optional[str]:
        """Get quota warning message if needed"""
        quota_pct = (self.data['youtube_quota_used'] / self.YOUTUBE_DAILY_QUOTA) * 100
        
        if quota_pct >= 90:
            return f"⚠️  CRITICAL: {quota_pct:.1f}% of daily YouTube quota used!"
        elif quota_pct >= 75:
            return f"⚠️  WARNING: {quota_pct:.1f}% of daily YouTube quota used"
        elif quota_pct >= 50:
            return f"ℹ️  {quota_pct:.1f}% of daily YouTube quota used"
        
        return None
    
    def reset_daily_quota(self):
        """Manually reset daily quota (for testing or new day)"""
        self.data['youtube_quota_used'] = 0
        self.data['last_reset'] = datetime.now().isoformat()
        self._save_data()
    
    def log_session_start(self):
        """Log start of a sync session"""
        session = {
            'start_time': datetime.now().isoformat(),
            'end_time': None,
            'spotify_requests': 0,
            'youtube_requests': 0,
            'youtube_quota_used': 0
        }
        
        self.data['sessions'].append(session)
        self._save_data()
    
    def log_session_end(self):
        """Log end of sync session"""
        if self.data['sessions']:
            self.data['sessions'][-1]['end_time'] = datetime.now().isoformat()
            self._save_data()
    
    def get_session_stats(self) -> Dict:
        """Get statistics for current session"""
        if not self.data['sessions']:
            return {}
        
        current_session = self.data['sessions'][-1]
        
        if current_session['end_time']:
            start = datetime.fromisoformat(current_session['start_time'])
            end = datetime.fromisoformat(current_session['end_time'])
            duration = (end - start).total_seconds()
        else:
            start = datetime.fromisoformat(current_session['start_time'])
            duration = (datetime.now() - start).total_seconds()
        
        return {
            'duration_seconds': duration,
            'spotify_requests': current_session.get('spotify_requests', 0),
            'youtube_requests': current_session.get('youtube_requests', 0),
            'youtube_quota_used': current_session.get('youtube_quota_used', 0)
        }
    
    def export_usage_report(self, output_file: Path):
        """Export detailed usage report"""
        stats = self.get_usage_stats()
        
        report = {
            'generated_at': datetime.now().isoformat(),
            'report_period': f"Since {stats['last_reset']}",
            'spotify': {
                'total_requests': sum(
                    endpoint['count'] for endpoint in stats['spotify'].values()
                ),
                'endpoints': stats['spotify']
            },
            'youtube': {
                'total_requests': sum(
                    endpoint['count'] for endpoint in stats['youtube'].values()
                ),
                'quota_used': stats['youtube_quota']['used'],
                'quota_remaining': stats['youtube_quota']['remaining'],
                'quota_percentage': stats['youtube_quota']['percentage'],
                'endpoints': stats['youtube']
            },
            'sessions': self.data['sessions']
        }
        
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)
    
    def print_summary(self):
        """Print usage summary to console"""
        stats = self.get_usage_stats()
        
        print("\n" + "="*50)
        print("API USAGE SUMMARY")
        print("="*50)
        
        # Spotify
        total_spotify = sum(ep['count'] for ep in stats['spotify'].values())
        print(f"\nSpotify API:")
        print(f"  Total Requests: {total_spotify}")
        
        # YouTube
        total_youtube = sum(ep['count'] for ep in stats['youtube'].values())
        print(f"\nYouTube API:")
        print(f"  Total Requests: {total_youtube}")
        print(f"  Quota Used: {stats['youtube_quota']['used']:,} / {stats['youtube_quota']['limit']:,}")
        print(f"  Quota Remaining: {stats['youtube_quota']['remaining']:,}")
        print(f"  Percentage Used: {stats['youtube_quota']['percentage']:.1f}%")
        
        # Warning
        warning = self.get_quota_warning()
        if warning:
            print(f"\n{warning}")
        
        print("="*50 + "\n")