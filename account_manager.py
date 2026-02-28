"""
Account Management System for Playlist Sync CLI
Handles multiple Spotify and YouTube accounts
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm

class AccountManager:
    def __init__(self, config_dir: Path):
        self.config_dir = config_dir
        self.accounts_file = config_dir / 'accounts.json'
        self.console = Console()
        self.accounts = self._load_accounts()
    
    def _load_accounts(self) -> Dict:
        """Load saved accounts from file"""
        if self.accounts_file.exists():
            with open(self.accounts_file, 'r') as f:
                return json.load(f)
        return {
            'spotify': [],
            'youtube': [],
            'last_used': {
                'spotify': None,
                'youtube': None
            }
        }
    
    def _save_accounts(self):
        """Save accounts to file"""
        with open(self.accounts_file, 'w') as f:
            json.dump(self.accounts, f, indent=2)
    
    def add_account(self, platform: str, email: str, display_name: str = None):
        """Add an account to the saved list"""
        account = {
            'email': email,
            'display_name': display_name or email,
            'added_at': datetime.now(timezone.utc).isoformat()
        }
        
        # Check if account already exists
        existing = [a for a in self.accounts[platform] if a['email'] == email]
        if not existing:
            self.accounts[platform].append(account)
            self._save_accounts()
    
    def remove_account(self, platform: str, email: str):
        """Remove an account from the saved list"""
        self.accounts[platform] = [
            a for a in self.accounts[platform] 
            if a['email'] != email
        ]
        if self.accounts['last_used'].get(platform) == email:
            self.accounts['last_used'][platform] = None
        self._save_accounts()
    
    def set_last_used(self, platform: str, email: str):
        """Mark an account as last used"""
        self.accounts['last_used'][platform] = email
        self._save_accounts()
    
    def get_last_used(self, platform: str) -> Optional[str]:
        """Get the last used account email"""
        return self.accounts['last_used'].get(platform)
    
    def list_accounts(self, platform: str) -> List[Dict]:
        """List all saved accounts for a platform"""
        return self.accounts[platform]
    
    def select_account(self, platform: str) -> Optional[str]:
        """Interactive account selection"""
        accounts = self.list_accounts(platform)
        last_used = self.get_last_used(platform)
        
        if not accounts:
            self.console.print(f"[yellow]No saved {platform.title()} accounts[/yellow]")
            if Confirm.ask("Login with new account?", default=True):
                return "NEW"
            return None
        
        # Display account selection
        self.console.print(f"\n[bold cyan]Select {platform.title()} Account:[/bold cyan]\n")
        
        table = Table(show_header=True)
        table.add_column("#", style="cyan")
        table.add_column("Email", style="green")
        table.add_column("Display Name", style="yellow")
        table.add_column("Status", style="magenta")
        
        for idx, account in enumerate(accounts, 1):
            status = "✓ Last used" if account['email'] == last_used else ""
            table.add_row(
                str(idx),
                account['email'],
                account.get('display_name', ''),
                status
            )
        
        self.console.print(table)
        self.console.print(f"[{len(accounts) + 1}] Login with new account")
        self.console.print(f"[{len(accounts) + 2}] Back\n")
        
        choices = [str(i) for i in range(1, len(accounts) + 3)]
        choice = Prompt.ask("Select option", choices=choices)
        choice_num = int(choice)
        
        if choice_num == len(accounts) + 1:
            return "NEW"
        elif choice_num == len(accounts) + 2:
            return None
        else:
            return accounts[choice_num - 1]['email']
    
    def show_current_accounts(self) -> Dict[str, str]:
        """Display currently logged in accounts"""
        spotify_user = self.get_last_used('spotify')
        youtube_user = self.get_last_used('youtube')
        
        self.console.print("\n[bold cyan]╔══════════════════════════════════════════╗[/bold cyan]")
        self.console.print("[bold cyan]║    Current Logged In Accounts            ║[/bold cyan]")
        self.console.print("[bold cyan]╠══════════════════════════════════════════╣[/bold cyan]")
        
        if spotify_user:
            self.console.print(f"[bold cyan]║[/bold cyan] [green]Spotify:[/green]  {spotify_user:<29}[bold cyan]║[/bold cyan]")
        else:
            self.console.print("[bold cyan]║[/bold cyan] [yellow]Spotify:  Not logged in[/yellow]              [bold cyan]║[/bold cyan]")
        
        if youtube_user:
            self.console.print(f"[bold cyan]║[/bold cyan] [red]YouTube:[/red]  {youtube_user:<29}[bold cyan]║[/bold cyan]")
        else:
            self.console.print("[bold cyan]║[/bold cyan] [yellow]YouTube:  Not logged in[/yellow]              [bold cyan]║[/bold cyan]")
        
        self.console.print("[bold cyan]╚══════════════════════════════════════════╝[/bold cyan]\n")
        
        return {
            'spotify': spotify_user,
            'youtube': youtube_user
        }
    
    def manage_accounts_menu(self):
        """Interactive account management menu"""
        while True:
            self.console.print("\n[bold cyan]═══ Account Management ═══[/bold cyan]\n")
            self.console.print("[1] View All Saved Accounts")
            self.console.print("[2] Remove Spotify Account")
            self.console.print("[3] Remove YouTube Account")
            self.console.print("[4] Clear All Saved Accounts")
            self.console.print("[5] Back to Main Menu\n")
            
            choice = Prompt.ask("Select option", choices=['1', '2', '3', '4', '5'])
            
            if choice == '1':
                self._show_all_accounts()
            elif choice == '2':
                self._remove_account_interactive('spotify')
            elif choice == '3':
                self._remove_account_interactive('youtube')
            elif choice == '4':
                if Confirm.ask("[red]Clear all saved accounts?[/red]", default=False):
                    self.accounts = {
                        'spotify': [],
                        'youtube': [],
                        'last_used': {'spotify': None, 'youtube': None}
                    }
                    self._save_accounts()
                    self.console.print("[green]✓ All accounts cleared[/green]")
            elif choice == '5':
                break
    
    def _show_all_accounts(self):
        """Display all saved accounts"""
        self.console.print("\n[bold green]Spotify Accounts:[/bold green]")
        if self.accounts['spotify']:
            table = Table(show_header=True)
            table.add_column("#", style="cyan")
            table.add_column("Email", style="green")
            table.add_column("Display Name", style="yellow")
            
            for idx, acc in enumerate(self.accounts['spotify'], 1):
                table.add_row(str(idx), acc['email'], acc.get('display_name', ''))
            
            self.console.print(table)
        else:
            self.console.print("[dim]No saved accounts[/dim]")
        
        self.console.print("\n[bold red]YouTube Accounts:[/bold red]")
        if self.accounts['youtube']:
            table = Table(show_header=True)
            table.add_column("#", style="cyan")
            table.add_column("Email", style="red")
            table.add_column("Display Name", style="yellow")
            
            for idx, acc in enumerate(self.accounts['youtube'], 1):
                table.add_row(str(idx), acc['email'], acc.get('display_name', ''))
            
            self.console.print(table)
        else:
            self.console.print("[dim]No saved accounts[/dim]")
    
    def _remove_account_interactive(self, platform: str):
        """Interactive account removal"""
        accounts = self.list_accounts(platform)
        
        if not accounts:
            self.console.print(f"[yellow]No saved {platform.title()} accounts[/yellow]")
            return
        
        self.console.print(f"\n[bold]Remove {platform.title()} Account:[/bold]\n")
        
        for idx, acc in enumerate(accounts, 1):
            self.console.print(f"[{idx}] {acc['email']}")
        self.console.print(f"[{len(accounts) + 1}] Cancel\n")
        
        choices = [str(i) for i in range(1, len(accounts) + 2)]
        choice = Prompt.ask("Select account to remove", choices=choices)
        choice_num = int(choice)
        
        if choice_num <= len(accounts):
            email = accounts[choice_num - 1]['email']
            if Confirm.ask(f"Remove {email}?", default=False):
                self.remove_account(platform, email)
                self.console.print(f"[green]✓ Removed {email}[/green]")
