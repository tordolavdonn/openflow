# 🎤 OpenFlow

**Local voice-to-text for macOS.** Hold a key, speak, release — text appears wherever your cursor is.

Like [Wispr Flow](https://wispr.com), but open source and runs locally.

## Features

- **Hold Right ⌥ (Option) to record** — release to transcribe & auto-paste
- **Works system-wide** — any app, any text field
- **Local Whisper model** — no internet needed, free, private
- **Menu bar app** with recording indicator (red dot)
- **< 2 second** transcription with `base` model
- **Multi-language** — supports all Whisper languages
- **Transcription log** with timestamps

## Quick Start

```bash
# Clone / download
cd openflow

# Run setup
chmod +x setup.sh
./setup.sh

# Activate & run
source .venv/bin/activate
python openflow.py
```

## macOS Permissions Required

Go to **System Settings → Privacy & Security** and grant your terminal:

| Permission | Why |
|---|---|
| **Accessibility** | To simulate Cmd+V paste |
| **Microphone** | To record audio |
| **Input Monitoring** | To detect hotkey globally |

## Usage

### Menu Bar Mode (default)
```bash
python openflow.py
```
- 🎤 = Ready
- 🔴 = Recording
- ⏳ = Transcribing
- Red dot appears on screen while recording

### CLI Mode
```bash
python openflow.py --cli
```

### Options
```bash
python openflow.py --model small      # Use larger model (more accurate)
python openflow.py --language auto     # Auto-detect language
python openflow.py --hotkey right_command  # Use Right ⌘ instead
python openflow.py --openai            # Use OpenAI Whisper API
```

## Config

Stored at `~/.openflow/config.json`:

```json
{
  "hotkey": "right_option",
  "model": "base",
  "language": "en",
  "engine": "local",
  "openai_api_key": "",
  "show_dot": true,
  "sample_rate": 16000,
  "channels": 1
}
```

### Whisper Models

| Model | Size | Speed | Accuracy |
|---|---|---|---|
| `tiny` | 39 MB | Fastest | Basic |
| `base` | 74 MB | Fast ⭐ | Good |
| `small` | 244 MB | Medium | Better |
| `medium` | 769 MB | Slow | Great |
| `large` | 1.5 GB | Slowest | Best |

## Run on Startup

```bash
# Copy the launch agent
cp com.openflow.agent.plist ~/Library/LaunchAgents/

# Edit the path in the plist to match your install location
# Then load it:
launchctl load ~/Library/LaunchAgents/com.openflow.agent.plist

# To stop:
launchctl unload ~/Library/LaunchAgents/com.openflow.agent.plist
```

## Transcription Log

All transcriptions are saved at `~/.openflow/transcriptions.log`:

```
[2026-02-18 10:30:15] Hey can you send me that report by Friday
[2026-02-18 10:31:02] The meeting is at 3pm in the main conference room
```

## How It Works

1. **Hotkey down** → Start recording from microphone
2. **Hotkey up** → Stop recording, save WAV file
3. **Whisper** → Transcribe WAV to text (faster-whisper, runs locally)
4. **Paste** → Copy text to clipboard, simulate Cmd+V into active app
5. **Log** → Save transcription with timestamp

## Requirements

- macOS Sonoma / Ventura / Sequoia
- Python 3.9+
- ~100 MB disk for `base` model (downloaded automatically on first run)

## License

MIT
