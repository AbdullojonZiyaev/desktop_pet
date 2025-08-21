# Global configuration for the desktop pet

# Frames per second for animations (can be overridden per state if needed)
FPS = 16

# Uniform scale multiplier for all sprites (>0)
PET_SIZE = 0.5

# Enable debug logging when True / or set environment variable PET_DEBUG=1
DEBUG = True

# ----- Random behavior configuration -----
ENABLE_RANDOM_BEHAVIOR = True  # master switch
RANDOM_BEHAVIOR_MIN_MS = 4000  # earliest next change
RANDOM_BEHAVIOR_MAX_MS = 9000  # latest next change
RANDOM_BEHAVIOR_WEIGHTS = {
	'idle': 0.45,
	'walk': 0.30,
	'run': 0.15,
	'jump': 0.10,
}

# ----- Voice control configuration -----
ENABLE_VOICE = False          # set True to attempt microphone voice commands
VOICE_PHRASES = {
	'walk left': 'walk_left',
	'walk right': 'walk_right',
	'run left': 'run_left',
	'run right': 'run_right',
	'jump': 'jump',
	'stop': 'idle',
	'idle': 'idle',
	# New control phrases
	'quit': 'quit_app',
	'exit': 'quit_app',
	'close cat': 'quit_app',
	'enable random': 'random_on',
	'start random': 'random_on',
	'random on': 'random_on',
	'disable random': 'random_off',
	'stop random': 'random_off',
	'random off': 'random_off',
}
VOICE_ENERGY_THRESHOLD = 300  # adapt as needed (speech_recognition energy threshold)

# ----- Speech (pet talking) configuration -----
ENABLE_TALKING = False            # master switch for speaking phrases
TALK_MIN_MS = 15000              # earliest time between phrases (15s)
TALK_MAX_MS = 35000              # latest time (35s)
TALK_PHRASES = [
	"Hi there!",
	"I'm wandering around your desktop.",
	"Tell me to walk left or right!",
	"I can jump pretty high!",
	"Running keeps me fit.",
	"You can resize me with PET_SIZE.",
	"Enable or disable random with your voice.",
	"I love being your desktop buddy!",
]
TALK_ENGINE = 'pyttsx3'          # currently only pyttsx3 offline TTS
TALK_RATE = 180                  # words per minute
TALK_VOLUME = 0.9                # 0.0 - 1.0
