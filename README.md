# Spotify ↔ YouTube Music Sync CLI

> **🚧 Work in Progress 🚧**
> This tool is currently under active development and being actively iterated upon.

A powerful, command-line interface application that allows you to seamlessly transfer and sync your playlists from Spotify to YouTube Music. Built with Python, this tool utilizes specialized utilities and services to handle batch processing, conflict resolution, and error recovery, ensuring a smooth transfer process even with strict API rate limits.

## Features

- **Account Management**: Connect and switch between multiple Spotify and YouTube accounts securely via OAuth.
- **Intelligent Track Matching**: Automatically searches YouTube for the best match using song name, artist, and official/topic indicators.
- **Conflict Resolution**: Determines the most accurate YouTube video using a confidence scoring system when multiple matches exist.
- **Batch Processing & Rate Limiting**: Processes tracks in manageable batches and respects API rate limits to avoid getting blocked.
- **Graceful Quota Handling**: Automatically catches YouTube API quota limits, successfully saving your playlist progress up to the limit so you can resume when the quota resets.
- **Smart Resume (Cache Engine)**: Actively skips duplicate searches and tracks already inside existing YouTube playlists, cleanly picking up exactly where you left off yesterday without wasting a single quota API unit.
- **Local Database Tracking**: Stores transfer history, matched tracks, and logs in a local SQLite database (`sync.db`) so you never lose track of a sync session.

## Prerequisites

- Python 3.8+
- Spotify Developer Account & App (Note: In Development mode, you must have Spotify Premium and be on the app's allowlist).
- Google Cloud Console Project with the YouTube Data API v3 enabled.

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Credentials**:
   Run the setup wizard to securely configure your API credentials.
   ```bash
   python setup.py
   ```
   *(Note: The setup wizard will prompt you to enter your Client IDs and Secrets. These are securely stored locally on your machine and never shared).*

3. **Run the Application**:
   ```bash
   python main.py
   ```

## Usage

When you run `main.py`, you will be greeted with an interactive CLI menu:

1. **Transfer Spotify → YouTube**: Select a Spotify playlist and transfer it to YouTube. You can choose to auto-resolve conflicts and define a custom name for the new YouTube playlist.
2. **View Spotify Playlists**: View all available playlists in your Spotify account.
3. **View API Usage**: Monitor your daily YouTube API quota usage to prevent unexpected drops.
4. **View Transfer History**: View past transfers mapped and securely stored in your local database.
5. **Account Management**: Manage saved accounts for easy profile switching.

## How it Works

The sync process is powered by a robust **Service-Oriented Architecture** designed to handle the nuances of transferring music metadata between two entirely different platforms.

### 1. The Extraction Phase
When you initiate a transfer, the application connects to your Spotify account using OAuth (via PKCE). It calls the newly updated `/v1/playlists/{id}/items` API endpoint to extract all track metadata (Song Title, Artist, Album) from your selected playlist.

### 2. The BatchManager (`services/batch_manager.py`)
To prevent Google from temporarily banning your IP or throwing a `429 Too Many Requests` error, the application does not bombard the YouTube API with hundreds of search requests simultaneously.
Instead, the `BatchManager` chunks the massive list of Spotify tracks into manageable slices. It actively enforces a configurable micro-delay (`time.sleep()`) between executing these batches, smoothing out the request volume to ensure safe, continuous processing.

### 3. The MatchResolver (`services/match_resolver.py`)
This serves as the core "brain" of the application. A simple YouTube search for `"Song Name - Artist"` often yields 5-10 completely different videos. Some might be 8D remixes, some live concert videos, and some fan-made covers.

The `MatchResolver` evaluates the incoming YouTube Search results and ranks them using a heuristic **confidence scoring algorithm**:
* **Official Channel Checks**: +15 points if the channel name explicitly contains `VEVO` or `- Topic`.
* **String Similarity**: Utilizing Python's `difflib.SequenceMatcher`, the engine meticulously calculates how closely the YouTube video title matches the raw Spotify track name and artist pair. Exactly identical names get massive point boosts.
* **View Count & Authority**: Finally, the system heavily favors videos surpassing 1 Million or 100 Million views, effectively filtering out small fan re-uploads.
The highest-scoring video is crowned the absolute match.

### 4. The ErrorHandler (`services/error_handler.py`)
APIs fail, timeouts happen, and search strings can occasionally be too complex. The `ErrorHandler` acts as an intelligent safety net. 
If a specific track search fails to yield any valid results, the handler employs an exponential backoff strategy. It systematically tries again using fallback query variants (for example, attempting to strip featured artists like *"ft. Snoop Dogg"* from the query strings, as those often confuse the YouTube search engine algos).

### 5. Final Assembly & Smart Resume
Once every single track in your Spotify playlist is confidently mapped to a definitive YouTube `videoId`, the final assembly phase begins:
1. **The Smart Check**: The system queries both your local SQLite `sync.db` and the YouTube API to see if you have an existing playlist with the specified name, and if tracks were already matched previously. By bypassing duplicate searches, this strictly preserves precious API quota (100 units saved per track!).
2. **Playlist Insertion**: The script securely loop inserts every missing, newly-mapped video sequentially onto the YouTube playlist (costing 50 quota units each).
3. **The Quota Safety Valve**: Knowing YouTube only grants 10,000 units per day, this phase actively listens for Google returning a `403 quotaExceeded` wrapper error. If triggered, *it does not crash*. It elegantly halts the insertion loop, saves your loaded playlist precisely to the failure point, informs you of the quota wall, and encourages you to safely resume exactly where you left off at Midnight.
