#!/usr/bin/env python3
"""
Automated Setup Script for Playlist Sync CLI
With integrated account management and February 2026 API compatibility
"""

import os
import sys
import json
import pickle
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
import time

# Import account manager
from account_manager import AccountManager

console = Console()

class AutoSetup:
    def __init__(self):
        self.console = Console()
        self.config_dir = Path.home() / 'S2Y'
        self.setup_complete = False
        
        # Initialize account manager
        self.account_manager = AccountManager(self.config_dir)
        
    def welcome_banner(self):
        """Display welcome banner"""
        banner = """
[bold cyan]╔══════════════════════════════════════════════════════════╗
║                                                          ║
║       🎵 Spotify ↔ YouTube Music Sync CLI 🎵            ║
║                                                          ║
║              Automated Setup Wizard                      ║
║              With Account Management                     ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝[/bold cyan]

[yellow]This wizard will set up everything you need:[/yellow]
  ✓ Create configuration directory
  ✓ Set up Spotify credentials
  ✓ Set up YouTube credentials
  ✓ Test connections
  ✓ Configure account management

[green]Total setup time: ~5 minutes[/green]
"""
        self.console.print(banner)
        
        if not Confirm.ask("\n[bold]Ready to begin setup?[/bold]", default=True):
            self.console.print("[yellow]Setup cancelled.[/yellow]")
            sys.exit(0)
    
    def check_dependencies(self):
        """Check if all required packages are installed"""
        self.console.print("\n[bold cyan]📦 Checking dependencies...[/bold cyan]")
        
        required_packages = {
            'spotipy': 'Spotify API client',
            'google.oauth2': 'Google OAuth',
            'googleapiclient': 'YouTube API client',
            'rich': 'CLI interface'
        }
        
        missing = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console
        ) as progress:
            task = progress.add_task("Checking packages...", total=len(required_packages))
            
            for package, description in required_packages.items():
                try:
                    __import__(package.split('.')[0])
                    progress.console.print(f"  ✓ {description}")
                except ImportError:
                    missing.append(package.split('.')[0])
                    progress.console.print(f"  ✗ {description} [red](missing)[/red]")
                
                progress.advance(task)
                time.sleep(0.1)
        
        if missing:
            self.console.print(f"\n[red]Missing packages: {', '.join(missing)}[/red]")
            self.console.print("\n[yellow]Please run:[/yellow]")
            self.console.print(f"[bold]pip install {' '.join(missing)}[/bold]")
            sys.exit(1)
        
        self.console.print("\n[green]✓ All dependencies installed![/green]")
    
    def create_directory_structure(self):
        """Create configuration directory and subdirectories"""
        self.console.print("\n[bold cyan]📁 Creating directory structure...[/bold cyan]")
        
        directories = [
            self.config_dir,
            self.config_dir / 'backups',
            self.config_dir / 'logs',
            self.config_dir / 'exports'
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            self.console.print(f"  ✓ Created: {directory}")
        
        self.console.print("\n[green]✓ Directory structure created![/green]")
    
    def setup_spotify_credentials(self):
        """Interactive Spotify credentials setup"""
        self.console.print("\n[bold cyan]🎵 Setting up Spotify...[/bold cyan]\n")
        
        creds_file = self.config_dir / 'spotify_credentials.json'
        
        if creds_file.exists():
            if not Confirm.ask("Spotify credentials already exist. Overwrite?", default=False):
                self.console.print("[yellow]Using existing Spotify credentials[/yellow]")
                return
        
        self.console.print("[yellow]You need to create a Spotify Developer App first:[/yellow]")
        self.console.print("  1. Go to: https://developer.spotify.com/dashboard")
        self.console.print("  2. Log in with your Spotify account")
        self.console.print("  3. Click 'Create app'")
        self.console.print("  4. Fill in app details")
        self.console.print("  5. Add redirect URI: http://127.0.0.1:8888/callback")
        self.console.print("  6. Select 'Web API' checkbox")
        self.console.print("  7. Save and get your Client ID and Secret\n")
        
        if not Confirm.ask("Have you created your Spotify app?", default=True):
            self.console.print("[yellow]Please create the app first, then run setup again[/yellow]")
            sys.exit(0)
        
        # Get credentials
        client_id = Prompt.ask("\n[bold]Enter Spotify Client ID[/bold]")
        client_secret = Prompt.ask("[bold]Enter Spotify Client Secret[/bold]")
        redirect_uri = Prompt.ask(
            "[bold]Enter Redirect URI[/bold]",
            default="http://127.0.0.1:8888/callback"
        )
        
        # Save credentials
        credentials = {
            'client_id': client_id,
            'client_secret': client_secret,
            'redirect_uri': redirect_uri
        }
        
        with open(creds_file, 'w') as f:
            json.dump(credentials, f, indent=2)
        
        self.console.print("\n[green]✓ Spotify credentials saved![/green]")
        
        # Important reminders
        self.console.print("\n[yellow]⚠️  IMPORTANT REMINDERS:[/yellow]")
        self.console.print("  1. Add yourself to 'Users and Access' in the dashboard")
        self.console.print("  2. Your Spotify account MUST have Premium")
        self.console.print("  3. Max 5 users can be added to the allowlist")
        self.console.print("  4. Each user needs Spotify Premium")
    
    def setup_youtube_credentials(self):
        """Interactive YouTube credentials setup"""
        self.console.print("\n[bold red]📺 Setting up YouTube...[/bold red]\n")
        
        client_secrets = self.config_dir / 'youtube_client_secret.json'
        
        if client_secrets.exists():
            if not Confirm.ask("YouTube credentials already exist. Overwrite?", default=False):
                self.console.print("[yellow]Using existing YouTube credentials[/yellow]")
                return
        
        self.console.print("[yellow]You need to create a Google Cloud Project first:[/yellow]")
        self.console.print("  1. Go to: https://console.cloud.google.com")
        self.console.print("  2. Create a new project (or select existing)")
        self.console.print("  3. Enable 'YouTube Data API v3'")
        self.console.print("  4. Create OAuth credentials (Desktop app)")
        self.console.print("  5. Download the JSON file\n")
        
        if not Confirm.ask("Have you downloaded the credentials JSON?", default=True):
            self.console.print("[yellow]Please download credentials first, then run setup again[/yellow]")
            sys.exit(0)
        
        # Get file path
        while True:
            json_path = Prompt.ask("\n[bold]Enter path to youtube_client_secret.json[/bold]")
            json_path = Path(json_path).expanduser()
            
            if json_path.exists():
                # Copy to config directory
                import shutil
                shutil.copy(json_path, client_secrets)
                self.console.print(f"[green]✓ Copied to {client_secrets}[/green]")
                break
            else:
                self.console.print("[red]File not found. Please check the path.[/red]")
                if not Confirm.ask("Try again?", default=True):
                    sys.exit(0)
        
        self.console.print("\n[green]✓ YouTube credentials configured![/green]")
        
        # Important note
        self.console.print("\n[cyan]💡 Note:[/cyan]")
        self.console.print("  The YouTube credentials work for ANY Google account")
        self.console.print("  You'll select which account during login")
    
    def test_spotify_connection(self, user_email: str = None):
        """Test Spotify connection"""
        self.console.print("\n[bold cyan]🧪 Testing Spotify connection...[/bold cyan]")
        
        try:
            import spotipy
            from spotipy.oauth2 import SpotifyOAuth
            
            creds_file = self.config_dir / 'spotify_credentials.json'
            with open(creds_file, 'r') as f:
                creds = json.load(f)
            
            # Use account-specific cache
            if user_email:
                cache_suffix = user_email.replace("@", "_at_").replace(".", "_")
            else:
                cache_suffix = "setup"
            
            cache_file = self.config_dir / f'.spotify_cache_{cache_suffix}'
            
            auth_manager = SpotifyOAuth(
                client_id=creds['client_id'],
                client_secret=creds['client_secret'],
                redirect_uri=creds['redirect_uri'],
                scope='user-read-private user-library-read playlist-read-private playlist-read-collaborative',
                cache_path=str(cache_file),
                open_browser=True
            )
            
            sp = spotipy.Spotify(auth_manager=auth_manager)
            
            # Test API call
            user = sp.current_user()
            display_name = user.get('display_name', user.get('id', 'Unknown'))
            user_id = user.get('id', 'Unknown')
            
            # Save account
            email = user_email if user_email else user_id
            self.account_manager.add_account('spotify', email, display_name)
            self.account_manager.set_last_used('spotify', email)
            
            self.console.print(f"[green]✓ Connected as: {display_name}[/green]")
            return True
            
        except Exception as e:
            error_str = str(e)
            if '403' in error_str:
                self.console.print(f"[red]✗ Connection failed: 403 Forbidden[/red]")
                self.console.print("\n[yellow]⚠️  Development Mode Issue![/yellow]")
                self.console.print("[cyan]Fix:[/cyan]")
                self.console.print("  1. Go to: https://developer.spotify.com/dashboard")
                self.console.print("  2. Your App → 'Users and Access'")
                self.console.print("  3. Add your Spotify email")
                self.console.print("  4. Make sure you have Premium")
            else:
                self.console.print(f"[red]✗ Connection failed: {e}[/red]")
            return False
    
    def test_youtube_connection(self, user_email: str = None):
        """Test YouTube connection"""
        self.console.print("\n[bold red]🧪 Testing YouTube connection...[/bold red]")
        
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
            from google.auth.transport.requests import Request
            import pickle
            
            # Use account-specific token
            if user_email:
                token_suffix = user_email.replace("@", "_at_").replace(".", "_")
            else:
                token_suffix = "setup"
            
            token_file = self.config_dir / f'youtube_token_{token_suffix}.pickle'
            client_secrets = self.config_dir / 'youtube_client_secret.json'
            
            creds = None
            
            if token_file.exists():
                with open(token_file, 'rb') as token:
                    creds = pickle.load(token)
            
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        str(client_secrets),
                        ['https://www.googleapis.com/auth/youtube']
                    )
                    creds = flow.run_local_server(port=8080)
                
                with open(token_file, 'wb') as token:
                    pickle.dump(creds, token)
            
            youtube = build('youtube', 'v3', credentials=creds)
            
            # Test API call
            channels = youtube.channels().list(part='snippet', mine=True).execute()
            
            if channels.get('items'):
                channel_name = channels['items'][0]['snippet']['title']
                channel_id = channels['items'][0]['id']
                
                # Save account
                email = user_email if user_email else channel_id
                self.account_manager.add_account('youtube', email, channel_name)
                self.account_manager.set_last_used('youtube', email)
                
                self.console.print(f"[green]✓ Connected as: {channel_name}[/green]")
                return True
            else:
                self.console.print("[red]✗ No YouTube channel found[/red]")
                return False
            
        except Exception as e:
            self.console.print(f"[red]✗ Connection failed: {e}[/red]")
            return False
    
    def display_summary(self):
        """Display setup summary"""
        summary = f"""
[bold green]╔══════════════════════════════════════════════════════════╗
║                                                          ║
║              ✓ Setup Complete! ✓                        ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝[/bold green]

[cyan]Configuration directory:[/cyan] {self.config_dir}

[cyan]What was created:[/cyan]
  ✓ Account management system
  ✓ Spotify credentials
  ✓ YouTube credentials
  ✓ Authentication tokens
  ✓ Directory structure

[cyan]Your accounts:[/cyan]
  • Spotify: {self.account_manager.get_last_used('spotify') or 'Setup required'}
  • YouTube: {self.account_manager.get_last_used('youtube') or 'Setup required'}

[yellow]Next steps:[/yellow]
  1. Run: [bold]python main.py[/bold]
  2. Select account to use (if multiple)
  3. Start syncing playlists!

[yellow]To switch accounts:[/yellow]
  • In main menu, select [5] or [6]
  • Or use [7] for account management

[yellow]Important reminders:[/yellow]
  • All users need Spotify Premium
  • Add users to dashboard allowlist (max 5)
  • Same YouTube credentials work for any Google account

[green]You're all set! Happy syncing! 🎵[/green]
"""
        
        self.console.print(Panel(summary, border_style="green"))
    
    def run_setup(self):
        """Run complete setup process"""
        try:
            self.welcome_banner()
            
            # Step 1: Check dependencies
            self.check_dependencies()
            
            # Step 2: Create directories
            self.create_directory_structure()
            
            # Step 3: Setup Spotify
            self.setup_spotify_credentials()
            
            # Step 4: Setup YouTube
            self.setup_youtube_credentials()
            
            # Step 5: Test connections
            self.console.print("\n[bold cyan]🔌 Testing connections...[/bold cyan]")
            
            # Ask for email to save accounts
            spotify_email = Prompt.ask(
                "\n[bold]Enter your Spotify email (for account management)[/bold]",
                default="spotify_user"
            )
            
            spotify_ok = self.test_spotify_connection(spotify_email)
            
            youtube_email = Prompt.ask(
                "\n[bold]Enter your Google/YouTube email (for account management)[/bold]",
                default="youtube_user"
            )
            
            youtube_ok = self.test_youtube_connection(youtube_email)
            
            if not (spotify_ok and youtube_ok):
                self.console.print("\n[yellow]⚠️  Warning: Not all connections successful[/yellow]")
                self.console.print("You can reconfigure later by running setup again")
            
            # Display summary
            self.display_summary()
            
            self.setup_complete = True
            
        except KeyboardInterrupt:
            self.console.print("\n\n[yellow]Setup interrupted by user[/yellow]")
            sys.exit(0)
        except Exception as e:
            self.console.print(f"\n[red]Setup failed: {e}[/red]")
            import traceback
            traceback.print_exc()
            sys.exit(1)

def main():
    """Main entry point"""
    setup = AutoSetup()
    setup.run_setup()
    
    # Ask if user wants to run the app now
    if Confirm.ask("\n[bold cyan]Launch the application now?[/bold cyan]", default=True):
        import subprocess
        import sys
        
        console.print("\n[yellow]Launching Playlist Sync CLI...[/yellow]\n")
        
        try:
            # Run main.py
            subprocess.run([sys.executable, 'main.py'])
        except Exception as e:
            console.print(f"[red]Could not launch main.py: {e}[/red]")
            console.print("[yellow]Please run manually: python main.py[/yellow]")

if __name__ == '__main__':
    main()
