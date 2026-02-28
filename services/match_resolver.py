"""
Conflict Resolution Agent
Automatically selects the best match when multiple YouTube videos are found
"""

from typing import List, Dict
from difflib import SequenceMatcher

class MatchResolver:
    def __init__(self):
        self.official_indicators = ['vevo', 'topic', 'official']
        self.verified_suffixes = ['vevo', '- topic']
    
    def calculate_confidence(self, track_name: str, artist_name: str, 
                           video_title: str, channel_name: str) -> int:
        confidence = 0
        
        track_lower = track_name.lower()
        artist_lower = artist_name.lower()
        title_lower = video_title.lower()
        channel_lower = channel_name.lower()
        
        if track_lower in title_lower:
            confidence += 40
        else:
            similarity = SequenceMatcher(None, track_lower, title_lower).ratio()
            confidence += int(similarity * 40)
        
        if artist_lower in title_lower:
            confidence += 30
        else:
            artist_words = artist_lower.split()
            matches = sum(1 for word in artist_words if word in title_lower)
            confidence += int((matches / len(artist_words)) * 30)
        
        for indicator in self.verified_suffixes:
            if indicator in channel_lower:
                confidence += 15
                break
        
        if artist_lower in channel_lower or channel_lower in artist_lower:
            confidence += 10
        
        if 'official' in title_lower:
            confidence += 5
        
        return min(confidence, 99)
    
    def auto_resolve(self, matches: List[Dict]) -> Dict:
        if not matches:
            return None
        return sorted(matches, key=lambda x: x.get('confidence', 0), reverse=True)[0]

    def select_match(self, track_name: str, artist_name: str, matches: List[Dict]) -> Dict:
        return self.resolve(matches, track_name, artist_name)
    
    def resolve(self, matches: List[Dict], track_name: str, artist_name: str) -> Dict:
        if not matches:
            return None
        
        if len(matches) == 1:
            return matches[0]
        
        scored_matches = []
        for match in matches:
            score = match['confidence']
            
            channel_lower = match['channel'].lower()
            if any(suffix in channel_lower for suffix in self.verified_suffixes):
                score += 10
            
            views = int(match['views'])
            if views > 100_000_000:
                score += 8
            elif views > 10_000_000:
                score += 5
            elif views > 1_000_000:
                score += 3
            
            scored_matches.append((score, match))
        
        scored_matches.sort(key=lambda x: x[0], reverse=True)
        return scored_matches[0][1]
    
    def requires_manual_review(self, matches: List[Dict]) -> bool:
        if not matches:
            return True
        
        if matches[0]['confidence'] < 70:
            return True
        
        if len(matches) > 1:
            diff = matches[0]['confidence'] - matches[1]['confidence']
            if diff < 10:
                return True
        
        return False
    
    def get_resolution_reasoning(self, selected: Dict, matches: List[Dict]) -> str:
        reasons = []
        
        reasons.append(f"{selected['confidence']}% confidence match")
        
        channel_lower = selected['channel'].lower()
        if 'vevo' in channel_lower:
            reasons.append("Official VEVO channel")
        elif 'topic' in channel_lower:
            reasons.append("Official Topic channel")
        
        views = int(selected['views'])
        if views > 100_000_000:
            reasons.append(f"Popular ({views:,} views)")
        
        if len(matches) > 1:
            next_best = matches[1]['confidence']
            if selected['confidence'] > next_best + 10:
                reasons.append("Significantly better than alternatives")
        
        return " | ".join(reasons)