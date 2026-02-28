"""
Database utility for storing transfer history and logs
"""

import sqlite3
from pathlib import Path
from datetime import datetime
from typing import List, Tuple, Optional

class Database:
    """SQLite database for tracking transfers and agent activity"""
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.conn = None
        self._init_database()
    
    def _init_database(self):
        """Initialize database schema"""
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        
        cursor = self.conn.cursor()
        
        # Transfers table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transfers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                playlist_id TEXT NOT NULL,
                playlist_name TEXT,
                direction TEXT NOT NULL,
                status TEXT DEFAULT 'processing',
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                total_tracks INTEGER DEFAULT 0,
                matched_tracks INTEGER DEFAULT 0,
                failed_tracks INTEGER DEFAULT 0
            )
        ''')
        
        try:
            cursor.execute('ALTER TABLE transfers ADD COLUMN playlist_name TEXT')
        except sqlite3.OperationalError:
            pass # Column likely already exists
        
        
        # Agent activity logs
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS agent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transfer_id INTEGER,
                agent_name TEXT NOT NULL,
                message TEXT NOT NULL,
                log_level TEXT DEFAULT 'info',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (transfer_id) REFERENCES transfers(id)
            )
        ''')
        
        # Track matches (for conflict resolution)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS track_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transfer_id INTEGER,
                track_name TEXT NOT NULL,
                artist_name TEXT NOT NULL,
                selected_video_id TEXT,
                confidence INTEGER,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (transfer_id) REFERENCES transfers(id)
            )
        ''')
        
        self.conn.commit()
    
    def create_transfer(self, playlist_id: str, direction: str) -> int:
        """
        Create a new transfer record
        
        Args:
            playlist_id: Playlist ID
            direction: 'spotify-to-youtube' or 'youtube-to-spotify'
        
        Returns:
            Transfer ID
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO transfers (playlist_id, direction, status)
            VALUES (?, ?, 'processing')
        ''', (playlist_id, direction))
        
        self.conn.commit()
        return cursor.lastrowid
        
    def start_transfer(self, playlist_id: str, playlist_name: str, direction: str) -> int:
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO transfers (playlist_id, playlist_name, direction, status)
            VALUES (?, ?, ?, 'processing')
        ''', (playlist_id, playlist_name, direction))
        self.conn.commit()
        return cursor.lastrowid
    
    def update_transfer_status(self, transfer_id: int, status: str,
                              total: int = 0, matched: int = 0, failed: int = 0):
        """Update transfer status"""
        cursor = self.conn.cursor()
        
        completed_at = datetime.now() if status == 'completed' else None
        
        cursor.execute('''
            UPDATE transfers
            SET status = ?,
                completed_at = ?,
                total_tracks = ?,
                matched_tracks = ?,
                failed_tracks = ?
            WHERE id = ?
        ''', (status, completed_at, total, matched, failed, transfer_id))
        
        self.conn.commit()

    def complete_transfer(self, transfer_id: int, total: int, matched: int, failed: int):
        self.update_transfer_status(transfer_id, 'completed', total, matched, failed)
    
    def log_agent_activity(self, transfer_id: int, agent_name: str,
                          message: str, log_level: str = 'info'):
        """
        Log agent activity
        
        Args:
            transfer_id: Associated transfer ID
            agent_name: Name of the agent
            message: Log message
            log_level: 'info', 'warning', 'error', or 'success'
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO agent_logs (transfer_id, agent_name, message, log_level)
            VALUES (?, ?, ?, ?)
        ''', (transfer_id, agent_name, message, log_level))
        
        self.conn.commit()
    
    def get_transfer_logs(self, transfer_id: int) -> List[Tuple]:
        """Get all logs for a transfer"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT agent_name, message, log_level, created_at
            FROM agent_logs
            WHERE transfer_id = ?
            ORDER BY created_at DESC
        ''', (transfer_id,))
        
        return cursor.fetchall()
    
    def get_transfer_history(self, limit: int = 50) -> List[dict]:
        """Get transfer history"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT id, playlist_name, direction, status, started_at
            FROM transfers
            ORDER BY started_at DESC
            LIMIT ?
        ''', (limit,))
        
        return [dict(row) for row in cursor.fetchall()]
    
    def get_transfer_details(self, transfer_id: int) -> Optional[dict]:
        """Get detailed information about a transfer"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM transfers WHERE id = ?
        ''', (transfer_id,))
        
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    def get_track_match(self, track_name: str, artist_name: str) -> Optional[dict]:
        """Check if we already matched this track recently"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT selected_video_id, confidence, status
            FROM track_matches
            WHERE track_name = ? AND artist_name = ? AND status = 'matched'
            ORDER BY confidence DESC
            LIMIT 1
        ''', (track_name, artist_name))
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    
    def save_track_match(self, transfer_id: int, track_name: str,
                        artist_name: str, video_id: str,
                        confidence: int, status: str = 'pending'):
        """Save a track match result"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO track_matches
            (transfer_id, track_name, artist_name, selected_video_id, confidence, status)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (transfer_id, track_name, artist_name, video_id, confidence, status))
        
        self.conn.commit()
    
    def get_statistics(self) -> dict:
        """Get overall statistics"""
        cursor = self.conn.cursor()
        
        # Total transfers
        cursor.execute('SELECT COUNT(*) FROM transfers')
        total_transfers = cursor.fetchone()[0]
        
        # Completed transfers
        cursor.execute("SELECT COUNT(*) FROM transfers WHERE status = 'completed'")
        completed = cursor.fetchone()[0]
        
        # Success rate
        if completed > 0:
            cursor.execute('''
                SELECT AVG(CAST(matched_tracks AS FLOAT) / NULLIF(total_tracks, 0))
                FROM transfers
                WHERE status = 'completed' AND total_tracks > 0
            ''')
            success_rate = cursor.fetchone()[0] or 0
        else:
            success_rate = 0
        
        # Total tracks processed
        cursor.execute('SELECT SUM(total_tracks) FROM transfers')
        total_tracks = cursor.fetchone()[0] or 0
        
        return {
            'total_transfers': total_transfers,
            'completed_transfers': completed,
            'success_rate': success_rate * 100,
            'total_tracks_processed': total_tracks
        }
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()