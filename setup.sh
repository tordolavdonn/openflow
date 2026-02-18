#!/bin/bash
# OpenFlow Setup Script for macOS
set -e

echo "🎤 OpenFlow — Setup"
echo "==================="

# Check macOS
if [[ "$(uname)" != "Darwin" ]]; then
    echo "❌ OpenFlow requires macOS."
    exit 1
fi

# Check Python 3.9+
PYTHON=$(command -v python3 || true)
if [[ -z "$PYTHON" ]]; then
    echo "❌ Python 3 not found. Install via: brew install python@3.11"
    exit 1
fi

PY_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "✅ Python $PY_VERSION found"

# Create venv
echo "📦 Creating virtual environment..."
$PYTHON -m venv .venv
source .venv/bin/activate

# Install deps
echo "📦 Installing dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo ""
echo "✅ Setup complete!"
echo ""
echo "📋 Before first run, grant these macOS permissions:"
echo "   System Settings → Privacy & Security → Accessibility → Terminal (or iTerm)"
echo "   System Settings → Privacy & Security → Microphone → Terminal (or iTerm)"
echo "   System Settings → Privacy & Security → Input Monitoring → Terminal (or iTerm)"
echo ""
echo "🚀 To run:"
echo "   source .venv/bin/activate"
echo "   python openflow.py"
echo ""
echo "   Or in CLI mode (no menu bar):"
echo "   python openflow.py --cli"
echo ""
echo "⚙️  Config: ~/.openflow/config.json"
echo "📝 Logs:   ~/.openflow/transcriptions.log"
