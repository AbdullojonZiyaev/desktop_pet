# Desktop Pet (PySide6)

An animated, voice-controllable desktop companion with multiple behaviors (idle, walk, run, jump), random autonomous actions, optional speech recognition commands, and spoken phrases (text-to-speech). Built with PySide6.

## Features
- Sprite animation (idle / walk / run / jump) with natural filename sorting
- Drag-and-drop repositioning & screen edge bouncing
- Random behavior cycles (configurable weights & intervals)
- Voice commands (walk left/right, run left/right, jump, idle/stop, enable/disable random, quit)
- Talking mode: pet says random phrases at intervals (pyttsx3 offline TTS)
- Context menu: state switching, random hop, always-on-top toggle, random now, speak now, talking toggle, quit
- Size scaling via config or environment variable
- Frame caching & performance optimizations

## Directory Structure
```
assets/
  idle/  *.png
  walk/  *.png
  run/   *.png
  jump/  *.png
assets_loader.py
config.py
pet_widget.py
idle_loop.py  (entry point)
README.md
```

## Installation
Create & activate a virtual environment (optional but recommended):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Install core dependency:
```powershell
pip install PySide6
```
(Optional) Voice recognition & TTS:
```powershell
pip install speechrecognition pipwin
pipwin install pyaudio   # Windows helper for PyAudio
pip install pyttsx3
```
> If `pipwin install pyaudio` fails, try installing a prebuilt wheel manually or disable voice in `config.py`.

## Running
```powershell
python idle_loop.py
```
If `ENABLE_VOICE=True` and dependencies installed, voice commands are active. If `ENABLE_TALKING=True`, the pet will speak at random intervals.

## Configuration (`config.py`)
Key options:
- `FPS` – animation rate
- `PET_SIZE` – base scale (e.g. 0.5, 1.0, 1.5)
- `ENABLE_RANDOM_BEHAVIOR` + weight & interval constants
- `ENABLE_VOICE` + `VOICE_PHRASES`
- `ENABLE_TALKING` + phrase list & timing
- `DEBUG` – verbose logging

Environment overrides:
- `PET_SCALE` – alternative size if `PET_SIZE` left at 1.0
- `PET_DEBUG=1` – force debug logging

## Voice Commands (default)
| Phrase | Action |
|--------|--------|
| walk left / walk right | Walk + direction |
| run left / run right | Run + direction |
| jump | Jump animation |
| idle / stop | Return to idle |
| enable random / disable random | Toggle autonomous behavior |
| quit / exit / close cat | Quit application |

## Talking (TTS)
Uses `pyttsx3` for offline speech. Phrases listed in `TALK_PHRASES`. Adjustable timing (`TALK_MIN_MS` / `TALK_MAX_MS`), rate, and volume.

## Adding New Animations
1. Create a directory under `assets/` (e.g. `sleep/`).
2. Add numbered PNG frames (e.g. `Sleep (1).png` ... `Sleep (20).png`).
3. Add the state name to `DEFAULT_STATES` in `pet_widget.py` or extend loader logic.
4. Update context menu / random weights if needed.

## Custom Phrases / Localization
Edit `VOICE_PHRASES` and `TALK_PHRASES` in `config.py`. You can map synonyms to the same internal action.

## Performance Notes
- Frame scaling + masking cached by (state, index, direction, scale)
- Timer exceptions guarded to avoid crashes
- Voice recognition & TTS run in background threads; UI updates marshaled via Qt signals

## Troubleshooting
| Issue | Suggestion |
|-------|------------|
| Pet not visible | Check image paths; run with `PET_DEBUG=1` |
| Voice not working | Ensure PyAudio installed; mic permissions; DEBUG logs show energy threshold |
| Crashes after commands | Now mitigated via thread-safe signal; report console logs if persistent |
| TTS silent | Install `pyttsx3`; verify system voices (Windows SAPI) |
| High CPU | Lower FPS or reduce random behavior frequency |

## Roadmap Ideas
- System tray icon & persistent settings
- Multi-monitor boundary awareness
- Speech bubbles instead of TTS (optional)
- State-based phrase pools & emotion system
- Packaging (PyInstaller) for easy distribution

## License
Personal / educational use; ensure you have rights to any sprite art you include.

## Acknowledgments
Built with PySide6. Voice via SpeechRecognition + Google Web Speech API (online) and pyttsx3 for offline TTS.

Enjoy your desktop companion!
