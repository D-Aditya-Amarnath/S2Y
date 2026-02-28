"""
Discovery & Recommendation Agent
Discovers similar playlists and recommends music
"""

from typing import List, Dict, Set
from collections import Counter
from difflib import SequenceMatcher

class RecommendationEngine:
    def __init__(self):
        self.similarity_threshold = 0.7
    
    def find_similar_playlists(self, source_playlist: Dict, target_playlists: List[Dict], source_tracks: List[Dict]) -> List[Dict]:
        similar = []
        source_track_names = {self._normalize_track_name(t['name'], t['artist']) for t in source_tracks}
        
        for target in target_playlists:
            if target['name'].lower() == source_playlist['name'].lower():
                continue
            
            name_similarity = SequenceMatcher(None, source_playlist['name'].lower(), target['name'].lower()).ratio()
            
            if name_similarity > 0.8:
                similar.append({
                    'playlist': target,
                    'similarity': int(name_similarity * 100),
                    'reason': 'Same or similar name',
                    'type': 'duplicate'
                })
        
        return sorted(similar, key=lambda x: x['similarity'], reverse=True)
    
    def find_missing_tracks(self, source_tracks: List[Dict], target_tracks: List[Dict]) -> List[Dict]:
        target_normalized = {self._normalize_track_name(t['name'], t.get('artist', '')) for t in target_tracks}
        
        missing = []
        for track in source_tracks:
            normalized = self._normalize_track_name(track['name'], track.get('artist', ''))
            if normalized not in target_normalized:
                missing.append(track)
        
        return missing
    
    def _normalize_track_name(self, name: str, artist: str) -> str:
        normalized = f"{name} {artist}".lower()
        normalized = ''.join(c for c in normalized if c.isalnum() or c.isspace())
        normalized = ' '.join(normalized.split())
        return normalized
    
    def recommend_playlists(self, user_playlists: List[Dict], available_playlists: List[Dict]) -> List[Dict]:
        recommendations = []
        user_keywords = self._extract_keywords([p['name'] for p in user_playlists])
        
        for playlist in available_playlists:
            if any(p['id'] == playlist['id'] for p in user_playlists):
                continue
            
            playlist_keywords = self._extract_keywords([playlist['name']])
            common_keywords = user_keywords & playlist_keywords
            
            if common_keywords:
                score = len(common_keywords) / len(user_keywords) * 100
                recommendations.append({
                    'playlist': playlist,
                    'score': int(score),
                    'reason': f"Matches: {', '.join(list(common_keywords)[:3])}",
                    'type': 'keyword_match'
                })
        
        return sorted(recommendations, key=lambda x: x['score'], reverse=True)[:10]
    
    def _extract_keywords(self, texts: List[str]) -> Set[str]:
        stopwords = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to',
            'for', 'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are',
            'my', 'your', 'playlist', 'music', 'mix'
        }
        
        keywords = set()
        for text in texts:
            words = text.lower().split()
            for word in words:
                word = ''.join(c for c in word if c.isalnum())
                if word and word not in stopwords and len(word) > 2:
                    keywords.add(word)
        
        return keywords
    
    def get_discovery_insights(self, spotify_playlists: List[Dict], youtube_playlists: List[Dict]) -> Dict:
        insights = {
            'total_playlists': len(spotify_playlists) + len(youtube_playlists),
            'spotify_only': len(spotify_playlists),
            'youtube_only': len(youtube_playlists),
            'recommendations': []
        }
        
        potential_dupes = []
        for sp in spotify_playlists:
            for yt in youtube_playlists:
                similarity = SequenceMatcher(None, sp['name'].lower(), yt['name'].lower()).ratio()
                if similarity > 0.7:
                    potential_dupes.append({
                        'spotify': sp['name'],
                        'youtube': yt['name'],
                        'similarity': int(similarity * 100)
                    })
        
        insights['potential_duplicates'] = potential_dupes
        
        if len(spotify_playlists) > len(youtube_playlists):
            insights['recommendations'].append("Consider syncing more Spotify playlists to YouTube.")
        elif len(youtube_playlists) > len(spotify_playlists):
            insights['recommendations'].append("Consider syncing YouTube playlists to Spotify.")
        
        if potential_dupes:
            insights['recommendations'].append(f"Found {len(potential_dupes)} potential duplicates.")
        
        return insights