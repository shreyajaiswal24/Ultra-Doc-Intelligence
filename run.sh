#!/bin/bash

# Ultra Doc-Intelligence Launcher
# This script starts both the backend API and frontend UI

set -e

echo "🚀 Ultra Doc-Intelligence Launcher"
echo "=================================="

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Check if dependencies are installed
if ! python -c "import fastapi" 2>/dev/null; then
    echo "📥 Installing dependencies..."
    pip install -r requirements.txt
fi

# Check for .env file
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found. Creating from template..."
    cp .env.example .env
    echo "❗ Please edit .env and add your ANTHROPIC_API_KEY"
    echo "   Then run this script again."
    exit 1
fi

# Check if API key is set
if ! grep -q "^GEMINI_API_KEY=" .env 2>/dev/null; then
    echo "⚠️  GEMINI_API_KEY not set in .env file"
    echo "   Please add your API key and run again."
    exit 1
fi

echo ""
echo "Starting services..."
echo ""

# Start backend in background
echo "🔧 Starting Backend API on http://localhost:8000"
uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Start frontend
echo "🎨 Starting Frontend UI on http://localhost:8501"
echo ""
echo "=================================="
echo "✅ Services started!"
echo "   Backend API: http://localhost:8000"
echo "   Frontend UI: http://localhost:8501"
echo "   API Docs:    http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all services"
echo "=================================="

streamlit run frontend/app.py --server.port 8501

# Cleanup on exit
trap "kill $BACKEND_PID 2>/dev/null" EXIT
