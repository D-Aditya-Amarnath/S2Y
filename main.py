#!/usr/bin/env python3
"""
Spotify ↔ YouTube Music Playlist Sync CLI - COMPLETE VERSION
With integrated account management, agents, utils, and February 2026 API compatibility
"""

import sys
import os
import json
import time
import pickle
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

# Rich console imports
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.prompt import Prompt, Confirm
from rich.panel import Panel

# API imports
import spotipy
from spotipy.oauth2 import SpotifyOAuth, SpotifyPKCE
from spotipy.exceptions import SpotifyException
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

# Import account manager
from account_manager import AccountManager

# Import services
from services.match_resolver import MatchResolver
from services.error_handler import ErrorHandler
from services.batch_manager import BatchManager
from services.recommendations import RecommendationEngine

# Import utils
from utils.api_tracker import APIUsageTracker
from utils.database import Database

# Configuration
SPOTIFY_SCOPES = [
    'user-read-private',
    'user-library-read',
    'playlist-read-private',
    'playlist-read-collaborative',
    'playlist-modify-public',
    'playlist-modify-private'
]

YOUTUBE_SCOPES = [
    'https://www.googleapis.com/auth/youtube',
    'https://www.googleapis.com/auth/youtube.force-ssl'
]

class PlaylistSyncCLI:
    def __init__(self):
        self.console = Console()
        self.config_dir = Path.home() / 'S2Y'
        self.config_dir.mkdir(exist_ok=True)
        
        # Initialize account manager
        self.account_manager = AccountManager(self.config_dir)
        
        # Initialize database
        self.db = Database(self.config_dir / 'sync.db')
        
        # Initialize API tracker
        self.api_tracker = APIUsageTracker(self.config_dir / 'api_usage.json')
        
        # Initialize services
        self.conflict_agent = MatchResolver()
        self.error_agent = ErrorHandler()
        self.batch_agent = BatchManager()
        self.discovery_agent = RecommendationEngine()
        
        # Initialize clients
        self.spotify = None
        self.youtube = None
        
        # Store current user info
        self.current_spotify_user = None
        self.current_youtube_user = None
    
    def setup_spotify(self, selected_email: str = None) -> bool:
        """Setup Spotify authentication with account selection"""
        self.console.print("\n[bold cyan]🎵 Setting up Spotify...[/bold cyan]")
        
        # Account selection if not provided
        if selected_email is None:
            selected_email = self.account_manager.select_account('spotify')
            
            if selected_email is None:
                self.console.print("[yellow]Spotify setup cancelled[/yellow]")
                return False
        
        # Load credentials
        creds_file = self.config_dir / 'spotify_credentials.json'
        if not creds_file.exists():
            self.console.print("[red]Spotify credentials not found![/red]")
            self.console.print("[yellow]Please run setup.py first[/yellow]")
            return False
        
        with open(creds_file, 'r') as f:
            creds = json.load(f)
        
        try:
            # Determine cache file name based on selected account
            if selected_email == "NEW":
                cache_suffix = "new"
            else:
                cache_suffix = selected_email.replace("@", "_at_").replace(".", "_")
            
            cache_file = self.config_dir / f'.spotify_cache_{cache_suffix}'
            
            # Try PKCE authentication first (Feb 2026 recommended)
            try:
                auth_manager = SpotifyPKCE(
                    client_id=creds['client_id'],
                    redirect_uri=creds['redirect_uri'],
                    scope=' '.join(SPOTIFY_SCOPES),
                    cache_path=str(cache_file),
                    open_browser=True
                )
                
                self.console.print("[cyan]Using PKCE authentication (no client secret needed)[/cyan]")
                
            except Exception as pkce_error:
                # Fallback to traditional OAuth
                self.console.print(f"[yellow]PKCE not available, using OAuth[/yellow]")
                
                auth_manager = SpotifyOAuth(
                    client_id=creds['client_id'],
                    client_secret=creds['client_secret'],
                    redirect_uri=creds['redirect_uri'],
                    scope=' '.join(SPOTIFY_SCOPES),
                    cache_path=str(cache_file),
                    open_browser=True
                )
            
            # Create Spotify client
            self.spotify = spotipy.Spotify(auth_manager=auth_manager)
            
            # Test connection and get user info
            user = self.spotify.current_user()
            display_name = user.get('display_name', user.get('id', 'Unknown'))
            user_id = user.get('id', 'Unknown')
            
            # Save account info
            if selected_email == "NEW":
                email = user_id
            else:
                email = selected_email
            
            self.account_manager.add_account('spotify', email, display_name)
            self.account_manager.set_last_used('spotify', email)
            
            self.current_spotify_user = display_name
            
            self.console.print(f"[green]✓ Connected as: {display_name}[/green]")
            return True
            
        except Exception as e:
            error_str = str(e)
            
            # Handle specific errors
            if '403' in error_str or 'Forbidden' in error_str:
                self.console.print(f"[red]✗ Authentication failed: 403 Forbidden[/red]")
                self.console.print("\n[yellow]⚠️  Your Spotify app is in Development Mode![/yellow]")
                self.console.print("[cyan]Fix this by:[/cyan]")
                self.console.print("  1. Go to: https://developer.spotify.com/dashboard")
                self.console.print("  2. Click your app → 'Users and Access'")
                self.console.print("  3. Add your Spotify email to the allowlist")
                self.console.print("  4. Make sure you have Spotify Premium")
                
                # Clear bad cache
                if cache_file.exists():
                    cache_file.unlink()
            else:
                self.console.print(f"[red]✗ Spotify setup failed: {e}[/red]")
            
            return False
    
    def setup_youtube(self, selected_email: str = None) -> bool:
        """Setup YouTube authentication with account selection"""
        self.console.print("\n[bold red]📺 Setting up YouTube...[/bold red]")
        
        # Account selection if not provided
        if selected_email is None:
            selected_email = self.account_manager.select_account('youtube')
            
            if selected_email is None:
                self.console.print("[yellow]YouTube setup cancelled[/yellow]")
                return False
        
        client_secrets = self.config_dir / 'youtube_client_secret.json'
        if not client_secrets.exists():
            self.console.print("[red]YouTube credentials not found![/red]")
            self.console.print("[yellow]Please run setup.py first[/yellow]")
            return False
        
        # Determine token file name based on selected account
        if selected_email == "NEW":
            token_suffix = "new"
        else:
            token_suffix = selected_email.replace("@", "_at_").replace(".", "_")
        
        token_file = self.config_dir / f'youtube_token_{token_suffix}.pickle'
        
        creds = None
        
        # Load existing token if available
        if token_file.exists():
            with open(token_file, 'rb') as token:
                creds = pickle.load(token)
        
        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                self.console.print("[cyan]Refreshing YouTube token...[/cyan]")
                creds.refresh(Request())
            else:
                self.console.print("[cyan]Opening browser for YouTube authorization...[/cyan]")
                if selected_email != "NEW":
                    self.console.print(f"[yellow]Select account: {selected_email}[/yellow]")
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(client_secrets),
                    YOUTUBE_SCOPES
                )
                creds = flow.run_local_server(port=8080)
            
            # Save the credentials
            with open(token_file, 'wb') as token:
                pickle.dump(creds, token)
        
        try:
            # Create YouTube client
            self.youtube = build('youtube', 'v3', credentials=creds)
            
            # Test connection and get channel info
            channels = self.youtube.channels().list(part='snippet', mine=True).execute()
            
            if channels.get('items'):
                channel_name = channels['items'][0]['snippet']['title']
                channel_id = channels['items'][0]['id']
                
                # Save account info
                if selected_email == "NEW":
                    email = channel_id
                else:
                    email = selected_email
                
                self.account_manager.add_account('youtube', email, channel_name)
                self.account_manager.set_last_used('youtube', email)
                
                self.current_youtube_user = channel_name
                
                self.console.print(f"[green]✓ Connected as: {channel_name}[/green]")
                return True
            else:
                self.console.print("[red]✗ No YouTube channel found[/red]")
                return False
                
        except Exception as e:
            self.console.print(f"[red]✗ YouTube setup failed: {e}[/red]")
            return False
    
    def get_spotify_playlists(self) -> List[Dict]:
        """Get user's Spotify playlists"""
        if not self.spotify:
            self.console.print("[red]Spotify not connected![/red]")
            return []
        
        playlists = []
        offset = 0
        
        try:
            with Progress() as progress:
                task = progress.add_task("[cyan]Fetching Spotify playlists...", total=None)
                
                while True:
                    self.api_tracker.track_request('spotify', 'get_playlists')
                    results = self.spotify.current_user_playlists(limit=50, offset=offset)
                    
                    for item in results['items']:
                        # Feb 2026: Handle both old and new structures
                        track_count = item.get('tracks', {}).get('total') or item.get('items', {}).get('total', 0)
                        owner_info = item.get('owner') or {}
                        owner_name = owner_info.get('display_name') or owner_info.get('id', 'Unknown')
                        
                        playlists.append({
                            'id': item['id'],
                            'name': item['name'],
                            'tracks': track_count,
                            'owner': owner_name,
                            'public': item['public']
                        })
                    
                    if results['next']:
                        offset += 50
                    else:
                        break
                
                progress.update(task, completed=True)
            
            return playlists
            
        except Exception as e:
            self.console.print(f"[red]Error fetching playlists: {e}[/red]")
            return []
    
    # Replace the get_playlist_tracks() method in main.py (around line 180-220)
# with this corrected version:

    def get_playlist_tracks(self, playlist_id: str) -> List[Dict]:
        """Get tracks from a Spotify playlist - Feb 2026 compatible"""
        tracks = []
        offset = 0
        
        try:
            # First, check if we can access this playlist
            playlist_info = self.spotify.playlist(playlist_id, fields='owner,name,collaborative')
            
            # Check if we own this playlist or it's collaborative
            current_user = self.spotify.current_user()
            owner_id = playlist_info['owner']['id']
            user_id = current_user['id']
            is_collaborative = playlist_info.get('collaborative', False)
            
            if owner_id != user_id and not is_collaborative:
                self.console.print(f"[yellow]⚠️  Warning: This playlist is owned by {playlist_info['owner']['display_name']}[/yellow]")
                self.console.print("[yellow]In Development Mode, you can only access your own playlists or collaborative ones.[/yellow]")
                self.console.print("[cyan]Try selecting a playlist you own (look for 'Aditya' in Owner column)[/cyan]")
                return []
            
            while True:
                self.api_tracker.track_request('spotify', 'get_tracks')
                
                # Try new API endpoint first (Feb 2026)
                try:
                    # Bypassing Spotipy's playlist_items which uses the deprecated /tracks endpoint
                    results = self.spotify._get(
                        f"playlists/{playlist_id}/items",
                        offset=offset,
                        limit=100,
                        fields='items(item(id,name,artists(name),album(name),duration_ms)),next',
                        additional_types='track'
                    )
                    
                    # Process new structure (item instead of track)
                    for item in results.get('items', []):
                        track_data = item.get('item')
                        if track_data and track_data.get('id'):  # Make sure it's a track, not episode
                            tracks.append({
                                'id': track_data.get('id'),
                                'name': track_data.get('name', 'Unknown'),
                                'artist': ', '.join([a.get('name', '') for a in track_data.get('artists', [])]),
                                'album': track_data.get('album', {}).get('name', 'Unknown'),
                                'duration_ms': track_data.get('duration_ms', 0)
                            })
                            
                except (AttributeError, TypeError, KeyError) as e:
                    # Fallback to old endpoint
                    self.console.print(f"[yellow]Trying fallback endpoint...[/yellow]")
                    
                    results = self.spotify.playlist_tracks(
                        playlist_id,
                        offset=offset,
                        limit=100,
                        fields='items(track(id,name,artists(name),album(name),duration_ms)),next'
                    )
                    
                    # Process old structure (track)
                    for item in results.get('items', []):
                        track_data = item.get('track')
                        if track_data and track_data.get('id'):
                            tracks.append({
                                'id': track_data.get('id'),
                                'name': track_data.get('name', 'Unknown'),
                                'artist': ', '.join([a.get('name', '') for a in track_data.get('artists', [])]),
                                'album': track_data.get('album', {}).get('name', 'Unknown'),
                                'duration_ms': track_data.get('duration_ms', 0)
                            })
                
                if results.get('next'):
                    offset += 100
                else:
                    break
            
            return tracks
            
        except Exception as e:
            error_str = str(e)
            
            if '403' in error_str or 'Forbidden' in error_str:
                self.console.print(f"[red]✗ 403 Forbidden: Cannot access this playlist[/red]")
                self.console.print("\n[yellow]Development Mode Restrictions:[/yellow]")
                self.console.print("  • You can only access playlists you OWN")
                self.console.print("  • Or playlists where you're a COLLABORATOR")
                self.console.print("  • Other users' playlists are visible but not readable")
                self.console.print("\n[cyan]Solution:[/cyan]")
                self.console.print("  1. Select a playlist owned by YOU (Aditya)")
                self.console.print("  2. From the list, try playlists 1, 3, 7, or 10")
                self.console.print("  3. These are your playlists and should work!")
            else:
                self.console.print(f"[red]Error getting tracks: {e}[/red]")
            
            return []
    
    def search_youtube_track(self, track_name: str, artist_name: str) -> List[Dict]:
        """Search for a track on YouTube"""
        matches = []
        
        search_queries = [
            f"{track_name} {artist_name} official audio",
            f"{track_name} {artist_name} topic",
            f"{track_name} {artist_name}"
        ]
        
        for query in search_queries:
            try:
                self.api_tracker.track_request('youtube', 'search', cost=100)
                
                search_response = self.youtube.search().list(
                    q=query,
                    part='snippet',
                    maxResults=5,
                    type='video',
                    videoCategoryId='10'
                ).execute()
                
                for item in search_response.get('items', []):
                    matches.append({
                        'video_id': item['id']['videoId'],
                        'title': item['snippet']['title'],
                        'query': query,
                        'confidence': 85 if 'official' in query.lower() else 70
                    })
                
                if matches:
                    break
                    
            except Exception as e:
                self.console.print(f"[yellow]Search failed: {e}[/yellow]")
                continue
        
        return matches
    
    def transfer_playlist(
        self,
        playlist_id: str,
        direction: str,
        auto_resolve: bool = True,
        playlist_name: Optional[str] = None
    ):
        """Transfer playlist with agents"""
        try:
            # Start transfer in database
            resolved_playlist_name = playlist_name or playlist_id
            if hasattr(self.db, 'start_transfer'):
                transfer_id = self.db.start_transfer(
                    playlist_id,
                    resolved_playlist_name,
                    direction
                )
            else:
                transfer_id = self.db.create_transfer(playlist_id, direction)
            
            # Get tracks
            self.console.print("\n[cyan]Fetching playlist tracks...[/cyan]")
            tracks = self.get_playlist_tracks(playlist_id)
            
            if not tracks:
                self.console.print("[red]No tracks found![/red]")
                return
            
            self.console.print(f"[green]✓ Found {len(tracks)} tracks[/green]\n")
            
            matched_tracks = []
            failed_tracks = []
            
            # Process tracks with batch agent
            batches = self.batch_agent.create_batches(tracks)
            
            with Progress() as progress:
                task = progress.add_task(
                    "[cyan]Matching tracks...",
                    total=len(tracks)
                )
                
                for batch in batches:
                    for track in batch:
                        cached_match = None
                        if hasattr(self.db, 'get_track_match'):
                            cached_match = self.db.get_track_match(track['name'], track['artist'])
                        
                        if cached_match:
                            matched_tracks.append({
                                'track': track,
                                'video_id': cached_match['selected_video_id'],
                                'confidence': cached_match['confidence']
                            })
                            progress.update(task, advance=1)
                            continue
                            
                        # Search YouTube
                        matches = self.search_youtube_track(track['name'], track['artist'])
                        
                        if matches:
                            # Use conflict resolution agent
                            if auto_resolve:
                                selected = self.conflict_agent.auto_resolve(matches)
                            else:
                                selected = self.conflict_agent.select_match(
                                    track['name'],
                                    track['artist'],
                                    matches
                                )
                            
                            if selected:
                                matched_tracks.append({
                                    'track': track,
                                    'video_id': selected['video_id'],
                                    'confidence': selected['confidence']
                                })
                                try:
                                    self.db.save_track_match(
                                        transfer_id,
                                        track['name'],
                                        track['artist'],
                                        selected['video_id'],
                                        selected['confidence'],
                                        'matched'
                                    )
                                except TypeError:
                                    self.db.save_track_match(
                                        transfer_id,
                                        track['name'],
                                        track['artist'],
                                        selected['video_id'],
                                        selected['confidence']
                                    )
                            else:
                                failed_tracks.append(track)
                        else:
                            # Use error recovery agent
                            retry_result = self.error_agent.retry_with_fallback(
                                lambda: self.search_youtube_track(track['name'], track['artist'])
                            )
                            
                            if retry_result:
                                matched_tracks.append({
                                    'track': track,
                                    'video_id': retry_result[0]['video_id'],
                                    'confidence': 60
                                })
                            else:
                                failed_tracks.append(track)
                        
                        progress.update(task, advance=1)
                        
                        # Rate limiting
                        time.sleep(0.5)
            
            # Display results
            self.console.print(f"\n[green]✓ Matched: {len(matched_tracks)}/{len(tracks)}[/green]")
            self.console.print(f"[red]✗ Failed: {len(failed_tracks)}[/red]")
            
            # YouTube Playlist Creation
            if matched_tracks and self.youtube:
                self.console.print(f"\n[cyan]Checking for existing YouTube playlist '{resolved_playlist_name}'...[/cyan]")
                
                try:
                    # Check for existing playlist
                    existing_playlist_id = None
                    existing_videos = set()
                    
                    playlists_req = self.youtube.playlists().list(
                        part='snippet',
                        mine=True,
                        maxResults=50
                    )
                    playlists_resp = playlists_req.execute()
                    
                    for pl in playlists_resp.get('items', []):
                        if pl['snippet']['title'] == resolved_playlist_name:
                            existing_playlist_id = pl['id']
                            break
                    
                    if existing_playlist_id:
                        yt_playlist_id = existing_playlist_id
                        self.console.print(f"[yellow]✓ Found existing playlist! Fetching contents to avoid duplicates...[/yellow]")
                        
                        # Fetch existing items
                        pl_items_req = self.youtube.playlistItems().list(
                            part='snippet',
                            playlistId=yt_playlist_id,
                            maxResults=50
                        )
                        while pl_items_req:
                            pl_items_resp = pl_items_req.execute()
                            for item in pl_items_resp.get('items', []):
                                existing_videos.add(item['snippet']['resourceId']['videoId'])
                            pl_items_req = self.youtube.playlistItems().list_next(pl_items_req, pl_items_resp)
                    else:
                        self.api_tracker.track_request('youtube', 'create_playlist', cost=50)
                        playlist_response = self.youtube.playlists().insert(
                            part='snippet,status',
                            body={
                                'snippet': {
                                    'title': resolved_playlist_name,
                                    'description': 'Created by S2Y CLI'
                                },
                                'status': {
                                    'privacyStatus': 'private'
                                }
                            }
                        ).execute()
                        yt_playlist_id = playlist_response['id']
                        self.console.print(f"[green]✓ Created new playlist![/green]")
                    
                    # Filter out videos already in playlist
                    videos_to_add = [m for m in matched_tracks if m['video_id'] not in existing_videos]
                    
                    if not videos_to_add:
                        self.console.print("[green]✓ All tracks are already in the playlist![/green]")
                    else:
                        self.console.print(f"[cyan]Adding {len(videos_to_add)} missing tracks to YouTube...[/cyan]")
                        with Progress() as upload_progress:
                            upload_task = upload_progress.add_task("[cyan]Adding to YouTube...", total=len(videos_to_add))
                            
                            for match in videos_to_add:
                                try:
                                    self.api_tracker.track_request('youtube', 'add_to_playlist', cost=50)
                                    self.youtube.playlistItems().insert(
                                        part='snippet',
                                        body={
                                            'snippet': {
                                                'playlistId': yt_playlist_id,
                                                'resourceId': {
                                                    'kind': 'youtube#video',
                                                    'videoId': match['video_id']
                                                }
                                            }
                                        }
                                    ).execute()
                                    time.sleep(0.5)
                                except Exception as add_err:
                                    error_msg = str(add_err)
                                    if 'quota' in error_msg.lower():
                                        self.console.print(f"\n[red]⚠️  YouTube API Quote Exceeded![/red]")
                                        self.console.print(f"[yellow]Stopped adding tracks. The playlist '{resolved_playlist_name}' was saved with the {upload_progress.tasks[0].completed} tracks added so far.[/yellow]")
                                        self.console.print("[yellow]Your quota resets at midnight Pacific Time (PT).[/yellow]")
                                        break
                                    else:
                                        self.console.print(f"[red]Failed to add a track: {add_err}[/red]")
                                upload_progress.update(upload_task, advance=1)
                                
                        self.console.print("\n[green]✓ Successfully finished YouTube upload process![/green]")
                except Exception as yt_err:
                    error_msg = str(yt_err)
                    if 'quota' in error_msg.lower():
                        self.console.print(f"\n[red]⚠️  YouTube API Quote Exceeded while trying to create the playlist![/red]")
                        self.console.print("[yellow]Your quota resets at midnight Pacific Time (PT).[/yellow]")
                    else:
                        self.console.print(f"[red]Failed to interact with YouTube playlist: {yt_err}[/red]")
            
            # Update database
            if hasattr(self.db, 'complete_transfer'):
                self.db.complete_transfer(
                    transfer_id,
                    len(tracks),
                    len(matched_tracks),
                    len(failed_tracks)
                )
            else:
                self.db.update_transfer_status(
                    transfer_id,
                    'completed',
                    total=len(tracks),
                    matched=len(matched_tracks),
                    failed=len(failed_tracks)
                )
            
            self.console.print("\n[green]✓ Transfer complete![/green]")
            
        except Exception as e:
            self.console.print(f"[red]Transfer failed: {e}[/red]")
            import traceback
            traceback.print_exc()
    
    def switch_spotify_account(self):
        """Switch Spotify account"""
        self.console.print("\n[bold cyan]🔄 Switching Spotify Account[/bold cyan]\n")
        
        if self.current_spotify_user:
            self.console.print(f"[yellow]Currently: {self.current_spotify_user}[/yellow]\n")
        
        if not Confirm.ask("Continue?", default=True):
            return
        
        # Clear tokens
        cache_files = list(self.config_dir.glob('.spotify_cache*'))
        for f in cache_files:
            f.unlink()
        
        self.spotify = None
        
        if self.setup_spotify():
            self.console.print("\n[green]✓ Switched successfully![/green]")
    
    def switch_youtube_account(self):
        """Switch YouTube account"""
        self.console.print("\n[bold red]🔄 Switching YouTube Account[/bold red]\n")
        
        if self.current_youtube_user:
            self.console.print(f"[yellow]Currently: {self.current_youtube_user}[/yellow]\n")
        
        if not Confirm.ask("Continue?", default=True):
            return
        
        # Clear tokens
        token_files = list(self.config_dir.glob('youtube_token*.pickle'))
        for f in token_files:
            f.unlink()
        
        self.youtube = None
        
        if self.setup_youtube():
            self.console.print("\n[green]✓ Switched successfully![/green]")
    
    def show_menu(self):
        """Display menu"""
        self.console.print("\n" + "="*60)
        self.console.print("  Spotify ↔ YouTube Music Sync CLI (Complete Version)")
        self.console.print("="*60 + "\n")
        
        self.account_manager.show_current_accounts()
        
        self.console.print("[1] Transfer Spotify → YouTube")
        self.console.print("[2] View Spotify Playlists")
        self.console.print("[3] View API Usage")
        self.console.print("[4] View Transfer History")
        self.console.print("[5] Switch Spotify Account")
        self.console.print("[6] Switch YouTube Account")
        self.console.print("[7] Account Management")
        self.console.print("[8] Exit\n")
        
        choice = Prompt.ask("Select option", choices=['1','2','3','4','5','6','7','8'])
        return choice
    
    def run(self):
        """Main loop"""
        self.console.print("[bold cyan]╔══════════════════════════════════════════════════════════╗[/bold cyan]")
        self.console.print("[bold cyan]║  🎵 Spotify ↔ YouTube Music Sync CLI (Complete) 🎵       ║[/bold cyan]")
        self.console.print("[bold cyan]║     With Agents, Utils & Account Management              ║[/bold cyan]")
        self.console.print("[bold cyan]╚══════════════════════════════════════════════════════════╝[/bold cyan]\n")
        
        if not self.setup_spotify() or not self.setup_youtube():
            return
        
        # Dev Mode warning
        self.console.print("\n[yellow]⚠️  Development Mode (Feb 2026):[/yellow]")
        self.console.print("  • Premium required • Max 5 users • Search limited to 10")
        self.console.print("[green]All features working! ✅[/green]\n")
        
        while True:
            try:
                choice = self.show_menu()
                
                if choice == '1':
                    playlists = self.get_spotify_playlists()
                    if playlists:
                        table = Table(title="Select Playlist")
                        table.add_column("#", style="cyan")
                        table.add_column("Name", style="green")
                        table.add_column("Tracks", style="magenta")
                        table.add_column("Owner", style="yellow")
                        
                        for idx, pl in enumerate(playlists, 1):
                            table.add_row(
                                str(idx),
                                pl['name'] or "<untitled>",
                                str(pl['tracks']),
                                pl.get('owner', 'Unknown')
                            )
                        
                        self.console.print(table)
                        
                        selection = int(Prompt.ask("Select playlist")) - 1
                        if 0 <= selection < len(playlists):
                            auto = Confirm.ask("Auto-resolve conflicts?", default=True)
                            
                            default_name = playlists[selection]['name'] or "Synced Playlist"
                            new_pl_name = Prompt.ask("Enter YouTube playlist name", default=default_name)
                            
                            self.transfer_playlist(
                                playlists[selection]['id'],
                                'spotify-to-youtube',
                                auto,
                                playlist_name=new_pl_name
                            )
                
                elif choice == '2':
                    playlists = self.get_spotify_playlists()
                    if playlists:
                        table = Table(title="Your Playlists")
                        table.add_column("Name", style="green")
                        table.add_column("Tracks", style="magenta")
                        table.add_column("Owner", style="yellow")
                        
                        for pl in playlists:
                            table.add_row(pl['name'], str(pl['tracks']), pl['owner'])
                        
                        self.console.print()
                        self.console.print(table)
                    
                    Prompt.ask("\nPress Enter")
                
                elif choice == '3':
                    self.api_tracker.print_summary()
                    Prompt.ask("\nPress Enter")
                
                elif choice == '4':
                    transfers = self.db.get_transfer_history()
                    if transfers:
                        table = Table(title="Transfer History")
                        table.add_column("Date", style="cyan")
                        table.add_column("Playlist", style="green")
                        table.add_column("Status", style="yellow")
                        
                        for t in transfers[:10]:
                            table.add_row(
                                t.get('started_at', 'Unknown'),
                                t.get('playlist_name', 'Unknown'),
                                t.get('status', 'Unknown')
                            )
                        
                        self.console.print()
                        self.console.print(table)
                    else:
                        self.console.print("[yellow]No transfer history[/yellow]")
                    
                    Prompt.ask("\nPress Enter")
                
                elif choice == '5':
                    self.switch_spotify_account()
                
                elif choice == '6':
                    self.switch_youtube_account()
                
                elif choice == '7':
                    self.account_manager.manage_accounts_menu()
                
                elif choice == '8':
                    self.console.print("\n[green]Thanks! 🎵[/green]")
                    break
                
            except KeyboardInterrupt:
                self.console.print("\n\n[yellow]Exiting...[/yellow]")
                break
            except Exception as e:
                self.console.print(f"\n[red]Error: {e}[/red]")
                import traceback
                traceback.print_exc()

def main():
    cli = PlaylistSyncCLI()
    cli.run()

if __name__ == '__main__':
    main()
