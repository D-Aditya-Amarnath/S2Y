#!/bin/bash
# Simple launcher script for Playlist Sync CLI

echo "🎵 Playlist Sync CLI - Launcher"
echo "================================"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed"
    echo "Please install Python 3.8 or higher"
    exit 1
fi

# Check if running for first time
if [ ! -d "$HOME/S2Y" ]; then
    echo "📦 First time setup required..."
    echo ""
    
    # Install dependencies
    echo "Installing dependencies..."
    pip3 install -r requirements.txt
    
    echo ""
    echo "🚀 Running setup wizard..."
    python3 setup.py
else
    # Run main app
    python3 main.py
fi