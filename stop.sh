#!/bin/bash
echo "🛑 Stopping Research Assistant..."
# Kill backend (Python)
pkill -f "python main.py" 2>/dev/null || echo "Backend not running"
# Kill frontend (Vite)
pkill -f "vite" 2>/dev/null || echo "Frontend not running"
echo "✓ Project stopped"
