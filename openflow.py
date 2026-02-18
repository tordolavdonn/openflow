#!/usr/bin/env python3
"""
OpenFlow — Local voice-to-text transcription for macOS
Hold Right Option (⌥) to record, release to transcribe & paste.
"""

import os
import sys
import json
import time
import wave
import tempfile
import threading
import subprocess
from datetime import datetime
from pathlib import Path

# ─── Config ───────────────────────────────────────────────────────────
CONFIG_PATH = Path.home() / ".openflow" / "config.json"
LOG_PATH = Path.home() / ".openflow" / "transcriptions.log"
DEFAULT_CONFIG = {
    "hotkey": "right_option",  # right_option or right_command
    "model": "base",           # tiny, base, small, medium, large
    "language": "en",          # Whisper language code or "auto"
    "engine": "local",         # local or openai
    "openai_api_key": "",
    "show_dot": True,          # floating recording dot
    "sample_rate": 16000,
    "channels": 1,
}

def load_config():
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            cfg = json.load(f)
            return {**DEFAULT_CONFIG, **cfg}
    else:
        with open(CONFIG_PATH, "w") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)
        return DEFAULT_CONFIG.copy()

def save_config(cfg):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)


# ─── Transcription Engine ────────────────────────────────────────────

class LocalWhisperEngine:
    """Uses faster-whisper for local transcription."""
    
    def __init__(self, model_size="base", language="en"):
        from faster_whisper import WhisperModel
        print(f"⏳ Loading Whisper model '{model_size}'...")
        self.model = WhisperModel(model_size, device="cpu", compute_type="int8")
        self.language = None if language == "auto" else language
        print(f"✅ Model loaded.")

    def transcribe(self, audio_path):
        segments, info = self.model.transcribe(
            audio_path,
            language=self.language,
            beam_size=5,
            vad_filter=True,
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return text


class OpenAIWhisperEngine:
    """Uses OpenAI Whisper API."""
    
    def __init__(self, api_key, language="en"):
        import openai
        self.client = openai.OpenAI(api_key=api_key)
        self.language = None if language == "auto" else language

    def transcribe(self, audio_path):
        with open(audio_path, "rb") as f:
            kwargs = {"model": "whisper-1", "file": f, "response_format": "text"}
            if self.language:
                kwargs["language"] = self.language
            result = self.client.audio.transcriptions.create(**kwargs)
        return result.strip()


# ─── Audio Recorder ──────────────────────────────────────────────────

class AudioRecorder:
    """Records audio from default mic using sounddevice."""
    
    def __init__(self, sample_rate=16000, channels=1):
        import sounddevice as sd
        self.sd = sd
        self.sample_rate = sample_rate
        self.channels = channels
        self.frames = []
        self.recording = False
        self.stream = None

    def start(self):
        import numpy as np
        self.frames = []
        self.recording = True
        self.stream = self.sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="int16",
            callback=self._callback,
        )
        self.stream.start()

    def _callback(self, indata, frame_count, time_info, status):
        if self.recording:
            self.frames.append(indata.copy())

    def stop(self):
        import numpy as np
        self.recording = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        if not self.frames:
            return None

        audio = np.concatenate(self.frames, axis=0)
        
        # Save to temp WAV
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        with wave.open(tmp.name, "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)  # int16
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio.tobytes())
        
        return tmp.name


# ─── Paste to Active App ─────────────────────────────────────────────

def paste_text(text):
    """Copy text to clipboard and simulate Cmd+V paste."""
    # Copy to clipboard
    process = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
    process.communicate(text.encode("utf-8"))
    
    # Simulate Cmd+V via AppleScript (works system-wide)
    subprocess.run([
        "osascript", "-e",
        'tell application "System Events" to keystroke "v" using command down'
    ], capture_output=True)


# ─── Transcription Log ───────────────────────────────────────────────

def log_transcription(text):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_PATH, "a") as f:
        f.write(f"[{timestamp}] {text}\n")


# ─── Recording Dot Overlay ───────────────────────────────────────────

RECORDING_DOT_SCRIPT = '''
tell application "System Events"
    do shell script "cat > /tmp/openflow_dot.py << 'PYEOF'
import objc
from AppKit import *
from PyObjCTools import AppHelper

class DotWindow(NSObject):
    def init(self):
        self = objc.super(DotWindow, self).init()
        screen = NSScreen.mainScreen().frame()
        w, h = 16, 16
        x = screen.size.width - w - 20
        y = screen.size.height - h - 8
        rect = NSMakeRect(x, y, w, h)
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            rect, NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
        )
        self.window.setLevel_(NSStatusWindowLevel + 1)
        self.window.setOpaque_(False)
        self.window.setBackgroundColor_(NSColor.clearColor())
        self.window.setIgnoresMouseEvents_(True)
        self.window.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces)
        
        view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))
        self.window.setContentView_(view)
        self.window.makeKeyAndOrderFront_(None)
        
        # Draw red dot
        self.timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.05, self, 'drawDot:', None, False
        )
        return self

    def drawDot_(self, timer):
        view = self.window.contentView()
        img = NSImage.alloc().initWithSize_(view.frame().size)
        img.lockFocus()
        NSColor.redColor().setFill()
        path = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(0, 0, 16, 16))
        path.fill()
        img.unlockFocus()
        view.setWantsLayer_(True)
        view.layer().setContents_(img)

app = NSApplication.sharedApplication()
delegate = DotWindow.alloc().init()
app.setDelegate_(delegate)
# Run for up to 120 seconds
NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
    120.0, app, 'terminate:', None, False
)
AppHelper.runEventLoop()
PYEOF"
end tell
'''

def show_recording_dot():
    """Show a red dot overlay — runs in background process."""
    proc = subprocess.Popen(
        [sys.executable, "/tmp/openflow_dot.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc

def hide_recording_dot(proc):
    """Kill the dot overlay."""
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()


# ─── Menu Bar App ─────────────────────────────────────────────────────

def run_menubar(config, engine, recorder):
    """Run as a macOS menu bar app using rumps."""
    import rumps

    class OpenFlowApp(rumps.App):
        def __init__(self):
            super().__init__("OpenFlow", title="🎤")
            self.recording = False
            self.dot_proc = None
            self.config = config
            self.engine = engine
            self.recorder = recorder
            
            self.menu = [
                rumps.MenuItem("Status: Ready", callback=None),
                None,  # separator
                rumps.MenuItem(f"Model: {config['model']}", callback=None),
                rumps.MenuItem(f"Hotkey: Right ⌥", callback=None),
                rumps.MenuItem(f"Language: {config['language']}", callback=None),
                None,
                rumps.MenuItem("View Transcription Log", callback=self.open_log),
                rumps.MenuItem("Open Config", callback=self.open_config),
                None,
            ]

        def open_log(self, _):
            if LOG_PATH.exists():
                subprocess.Popen(["open", str(LOG_PATH)])
            else:
                rumps.alert("No transcriptions yet.")

        def open_config(self, _):
            subprocess.Popen(["open", str(CONFIG_PATH)])

        def start_recording(self):
            if self.recording:
                return
            self.recording = True
            self.title = "🔴"
            self.menu["Status: Ready"].title = "Status: Recording..."
            self.recorder.start()
            if self.config.get("show_dot"):
                self.dot_proc = show_recording_dot()

        def stop_recording(self):
            if not self.recording:
                return
            self.recording = False
            self.title = "⏳"
            self.menu["Status: Recording..."].title = "Status: Transcribing..."
            
            audio_path = self.recorder.stop()
            hide_recording_dot(self.dot_proc)
            self.dot_proc = None
            
            if audio_path:
                # Transcribe in background thread
                threading.Thread(target=self._transcribe, args=(audio_path,), daemon=True).start()
            else:
                self.title = "🎤"
                self.menu["Status: Transcribing..."].title = "Status: Ready"

        def _transcribe(self, audio_path):
            try:
                start = time.time()
                text = self.engine.transcribe(audio_path)
                elapsed = time.time() - start
                
                if text:
                    paste_text(text)
                    log_transcription(text)
                    print(f"✅ [{elapsed:.1f}s] {text}")
                else:
                    print("⚠️  No speech detected.")
            except Exception as e:
                print(f"❌ Transcription error: {e}")
            finally:
                # Clean up temp file
                try:
                    os.unlink(audio_path)
                except:
                    pass
                self.title = "🎤"
                try:
                    self.menu["Status: Transcribing..."].title = "Status: Ready"
                except:
                    pass

    return OpenFlowApp


# ─── Global Hotkey Listener ──────────────────────────────────────────

def start_hotkey_listener(app_instance, hotkey="right_option"):
    """Listen for Right Option key press/release globally."""
    from pynput import keyboard
    
    # Map config hotkey to pynput key
    key_map = {
        "right_option": keyboard.Key.alt_r,
        "right_command": keyboard.Key.cmd_r,
        "right_shift": keyboard.Key.shift_r,
    }
    target_key = key_map.get(hotkey, keyboard.Key.alt_r)

    def on_press(key):
        if key == target_key:
            app_instance.start_recording()

    def on_release(key):
        if key == target_key:
            app_instance.stop_recording()

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.daemon = True
    listener.start()
    return listener


# ─── CLI Mode (no menu bar) ──────────────────────────────────────────

def run_cli(config, engine, recorder):
    """Simple CLI mode — hold Right Option to record."""
    from pynput import keyboard
    
    key_map = {
        "right_option": keyboard.Key.alt_r,
        "right_command": keyboard.Key.cmd_r,
    }
    target_key = key_map.get(config["hotkey"], keyboard.Key.alt_r)
    
    recording = False
    dot_proc = None

    print("=" * 50)
    print("  OpenFlow — Voice to Text")
    print(f"  Hold Right ⌥ to record, release to transcribe")
    print(f"  Model: {config['model']} | Language: {config['language']}")
    print("  Press Ctrl+C to quit")
    print("=" * 50)

    def on_press(key):
        nonlocal recording, dot_proc
        if key == target_key and not recording:
            recording = True
            print("\n🔴 Recording...")
            recorder.start()
            if config.get("show_dot"):
                dot_proc = show_recording_dot()

    def on_release(key):
        nonlocal recording, dot_proc
        if key == target_key and recording:
            recording = False
            print("⏳ Transcribing...")
            audio_path = recorder.stop()
            hide_recording_dot(dot_proc)
            dot_proc = None
            
            if audio_path:
                try:
                    start = time.time()
                    text = engine.transcribe(audio_path)
                    elapsed = time.time() - start
                    if text:
                        paste_text(text)
                        log_transcription(text)
                        print(f"✅ [{elapsed:.1f}s] Pasted: {text}")
                    else:
                        print("⚠️  No speech detected.")
                except Exception as e:
                    print(f"❌ Error: {e}")
                finally:
                    try:
                        os.unlink(audio_path)
                    except:
                        pass
            print("\n🎤 Ready — hold Right ⌥ to record")

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")


# ─── Entry Point ─────────────────────────────────────────────────────

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="OpenFlow — Voice to Text for macOS")
    parser.add_argument("--cli", action="store_true", help="Run in CLI mode (no menu bar)")
    parser.add_argument("--model", type=str, help="Whisper model: tiny, base, small, medium, large")
    parser.add_argument("--language", type=str, help="Language code (e.g. en, es, auto)")
    parser.add_argument("--hotkey", type=str, help="Hotkey: right_option or right_command")
    parser.add_argument("--openai", action="store_true", help="Use OpenAI Whisper API instead of local")
    args = parser.parse_args()
    
    config = load_config()
    
    # Override config with CLI args
    if args.model:
        config["model"] = args.model
    if args.language:
        config["language"] = args.language
    if args.hotkey:
        config["hotkey"] = args.hotkey
    if args.openai:
        config["engine"] = "openai"
    
    # Initialize engine
    if config["engine"] == "openai" and config.get("openai_api_key"):
        engine = OpenAIWhisperEngine(config["openai_api_key"], config["language"])
    else:
        engine = LocalWhisperEngine(config["model"], config["language"])
    
    # Initialize recorder
    recorder = AudioRecorder(config["sample_rate"], config["channels"])
    
    if args.cli:
        run_cli(config, engine, recorder)
    else:
        try:
            import rumps
            AppClass = run_menubar(config, engine, recorder)
            app = AppClass()
            
            # Start hotkey listener in background
            start_hotkey_listener(app, config["hotkey"])
            
            app.run()
        except ImportError:
            print("⚠️  rumps not installed — falling back to CLI mode")
            print("   Install with: pip install rumps")
            run_cli(config, engine, recorder)


if __name__ == "__main__":
    main()
