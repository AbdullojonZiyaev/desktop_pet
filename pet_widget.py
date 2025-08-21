import os, random
from typing import Dict, List
from PySide6 import QtCore, QtGui, QtWidgets
from config import (
    FPS,
    PET_SIZE,
    DEBUG,
    ENABLE_RANDOM_BEHAVIOR,
    RANDOM_BEHAVIOR_MIN_MS,
    RANDOM_BEHAVIOR_MAX_MS,
    RANDOM_BEHAVIOR_WEIGHTS,
    ENABLE_VOICE,
    VOICE_PHRASES,
    VOICE_ENERGY_THRESHOLD,
    ENABLE_TALKING,
    TALK_MIN_MS,
    TALK_MAX_MS,
    TALK_PHRASES,
    TALK_ENGINE,
    TALK_RATE,
    TALK_VOLUME,
)
import threading
import time
from assets_loader import load_all_states

DEFAULT_STATES = ["idle", "walk", "run", "jump"]

class PetWidget(QtWidgets.QWidget):
    state_changed = QtCore.Signal(str)
    voice_text = QtCore.Signal(str)  # emitted from voice thread -> main thread

    def __init__(self):
        super().__init__(None, QtCore.Qt.Tool)
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
            | QtCore.Qt.Tool
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)

        self._drag_active = False
        self._drag_offset = QtCore.QPoint()

        base_dir = os.path.dirname(os.path.abspath(__file__))
        assets_root_candidates = [
            os.path.join(base_dir, 'assets'),
            os.path.join(base_dir, 'assests'),
            'assets',
            'assests'
        ]
        assets_root = None
        for c in assets_root_candidates:
            if os.path.isdir(c):
                assets_root = c
                break
        if assets_root is None:
            assets_root = assets_root_candidates[0]

        if DEBUG:
            print(f"[PET] Using assets root: {assets_root}")

        self.states: Dict[str, List[QtGui.QPixmap]] = load_all_states(assets_root, DEFAULT_STATES, debug=DEBUG or bool(os.getenv('PET_DEBUG')))
        self.current_state = 'idle' if 'idle' in self.states else next(iter(self.states.keys()), 'idle')
        self.frames = self.states.get(self.current_state, [])
        self.frame_index = 0

        # Movement / physics
        self.direction = random.choice([-1, 1])  # 1 = right, -1 = left
        self.dx = 0  # horizontal velocity (pixels/frame tick)
        self.vy = 0  # vertical velocity for jump
        self.gravity = 1.2  # gravity acceleration per frame
        self.state_speeds = {  # base horizontal speeds
            'walk': 3,
            'run': 7,
            'jump': 4,  # horizontal drift during jump
        }

        self.label = QtWidgets.QLabel(self)
        self.label.setAlignment(QtCore.Qt.AlignCenter)

        # Cache for processed frames: {(state, idx, direction, scale_key): (QPixmap, QRegion or None)}
        self._frame_cache = {}
        # Precompute scale key (env override considered once at startup)
        self._scale_key = PET_SIZE if PET_SIZE and PET_SIZE > 0 else 1.0
        if self._scale_key == 1.0:
            env_scale = os.getenv('PET_SCALE')
            if env_scale:
                try:
                    v = float(env_scale)
                    if v > 0:
                        self._scale_key = v
                except ValueError:
                    pass

        if self.frames:
            self._set_frame(self.frames[0])
        else:
            self.label.setText('No frames loaded')
            self.label.setStyleSheet('color:white; background:rgba(40,40,40,180); padding:6px; border-radius:6px;')
            self.resize(160, 80)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.next_frame)
        if self.frames:
            self.timer.start(int(1000 / FPS))

        # Random behavior timer
        self.behavior_timer = QtCore.QTimer(self)
        self.behavior_timer.setSingleShot(True)
        self.behavior_timer.timeout.connect(self._choose_random_behavior)
        self.random_behavior_enabled = ENABLE_RANDOM_BEHAVIOR
        if self.random_behavior_enabled:
            self._schedule_next_behavior()

        # Voice control thread (optional)
        self.voice_thread = None
        if ENABLE_VOICE:
            # Connect signal before starting thread
            self.voice_text.connect(self._process_voice_command)
            self._start_voice_thread()
        self._voice_running = True
        self._last_voice_command_ts = 0.0

        # Talking (phrase narration)
        self.talking_enabled = ENABLE_TALKING
        self.talk_timer = QtCore.QTimer(self)
        self.talk_timer.setSingleShot(True)
        self.talk_timer.timeout.connect(self._speak_random_phrase)
        if self.talking_enabled and TALK_PHRASES:
            self._schedule_next_talk()

        screen = QtWidgets.QApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else QtCore.QRect(0, 0, 800, 600)
        start_x = geo.right() - self.width() - 80
        start_y = geo.bottom() - self.height() - 120
        self.move(max(geo.left(), start_x), max(geo.top(), start_y))

    # ---------------- Animation ----------------
    def set_state(self, state: str, restart: bool = True):
        if state not in self.states:
            return
        if state == self.current_state and state != 'jump':  # allow re-triggering jump
            return

        self.current_state = state
        self.frames = self.states[state]
        if restart:
            self.frame_index = 0

        # Configure movement
        if state in ('walk', 'run'):
            speed = self.state_speeds.get(state, 0)
            self.dx = speed * self.direction
            self.vy = 0
        elif state == 'jump':
            # initiate jump only when on ground (approx)
            if self.vy == 0:
                speed = self.state_speeds.get('jump', 0)
                self.dx = speed * self.direction
                self.vy = -18  # initial upward impulse
        else:  # idle / other
            self.dx = 0
            self.vy = 0

        if self.frames:
            self._set_frame(self.frames[self.frame_index])
        if DEBUG:
            print(f"[PET] State changed to {state} (dx={self.dx}, vy={self.vy})")
        self.state_changed.emit(state)

    def next_frame(self):
        try:
            if not self.frames:
                return
            self.frame_index = (self.frame_index + 1) % len(self.frames)
            self._apply_motion()
            self._set_frame(self.frames[self.frame_index])
            if self.current_state == 'jump' and self.frame_index == len(self.frames) - 1 and self._on_ground():
                self.set_state('idle')
        except Exception as e:
            if DEBUG:
                print(f"[PET] next_frame error: {e}")
            # Prevent timer crash by swallowing the exception
            pass

    # ---------------- Scaling & Mask ----------------
    def _apply_scale(self, pm: QtGui.QPixmap) -> QtGui.QPixmap:
        scale = self._scale_key
        if scale != 1.0:
            new_w = max(1, int(pm.width() * scale))
            new_h = max(1, int(pm.height() * scale))
            pm = pm.scaled(new_w, new_h, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
        if self.direction == -1:
            pm = pm.transformed(QtGui.QTransform().scale(-1, 1))
        return pm

    def _set_frame(self, pm: QtGui.QPixmap):
        if pm.isNull():
            return
        key = (self.current_state, self.frame_index, self.direction, self._scale_key)
        cached = self._frame_cache.get(key)
        if cached:
            pm_proc, region = cached
        else:
            pm_proc = self._apply_scale(pm)
            region = None
            try:
                img = pm_proc.toImage()
                if img.hasAlphaChannel():
                    mask_img = img.createAlphaMask()
                    region = QtGui.QRegion(QtGui.QBitmap.fromImage(mask_img))
                else:
                    mask = pm_proc.createMaskFromColor(QtGui.QColor(0, 0, 0, 0), QtCore.Qt.MaskOutColor)
                    if not mask.isNull():
                        region = QtGui.QRegion(mask)
            except Exception as e:
                if DEBUG:
                    print(f"[PET] Mask error: {e}")
            self._frame_cache[key] = (pm_proc, region)
        self.label.setPixmap(pm_proc)
        self.label.resize(pm_proc.size())
        self.resize(pm_proc.size())
        if cached and cached[1] is not None:
            self.setMask(cached[1])
        elif not cached and region:
            self.setMask(region)

    # ---------------- Dragging ----------------
    def mousePressEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_active = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent):
        if self._drag_active and event.buttons() & QtCore.Qt.LeftButton:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self.move(self._clamp_to_screen(new_pos))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent):
        self._drag_active = False
        super().mouseReleaseEvent(event)

    # ---------------- Menu ----------------
    def _show_menu(self, pos: QtCore.QPoint):
        menu = QtWidgets.QMenu(self)
        act_idle = menu.addAction('Idle')
        act_walk = menu.addAction('Walk')
        act_run = menu.addAction('Run')
        act_jump = menu.addAction('Jump')
        if self.random_behavior_enabled:
            act_force_rand = menu.addAction('Random Now')
        menu.addSeparator()
        if self.talking_enabled:
            act_talk_now = menu.addAction('Speak Now')
        act_toggle_talk = menu.addAction('Toggle Talking')
        act_hop = menu.addAction('Random Hop')
        act_top = menu.addAction('Toggle Always On Top')
        act_quit = menu.addAction('Quit')
        chosen = menu.exec(QtGui.QCursor.pos())
        if chosen == act_idle:
            self.set_state('idle')
        elif chosen == act_walk:
            self.set_state('walk')
        elif chosen == act_run:
            self.set_state('run')
        elif chosen == act_jump:
            self.set_state('jump')
        elif self.random_behavior_enabled and chosen == act_force_rand:
            self._choose_random_behavior(reschedule=True, forced=True)
        elif self.talking_enabled and 'act_talk_now' in locals() and chosen == act_talk_now:
            self._speak_random_phrase(force=True)
        elif chosen == act_toggle_talk:
            self.talking_enabled = not self.talking_enabled
            if DEBUG:
                print(f"[PET] Talking {'ENABLED' if self.talking_enabled else 'DISABLED'}")
            if self.talking_enabled and TALK_PHRASES:
                self._schedule_next_talk()
            else:
                self.talk_timer.stop()
        elif chosen == act_hop:
            self._random_hop()
        elif chosen == act_top:
            flags = self.windowFlags()
            if flags & QtCore.Qt.WindowStaysOnTopHint:
                flags &= ~QtCore.Qt.WindowStaysOnTopHint
            else:
                flags |= QtCore.Qt.WindowStaysOnTopHint
            self.setWindowFlags(flags)
            self.show()
        elif chosen == act_quit:
            QtWidgets.QApplication.quit()

    # ---------------- Screen helpers ----------------
    def _screen_geometry(self) -> QtCore.QRect:
        screen = QtWidgets.QApplication.primaryScreen()
        return screen.availableGeometry() if screen else QtCore.QRect(0, 0, 1920, 1080)

    def _clamp_to_screen(self, top_left: QtCore.QPoint) -> QtCore.QPoint:
        geo = self._screen_geometry()
        x = min(max(geo.left(), top_left.x()), geo.right() - self.width())
        y = min(max(geo.top(), top_left.y()), geo.bottom() - self.height())
        return QtCore.QPoint(x, y)

    def _random_hop(self):
        geo = self._screen_geometry()
        nx = random.randint(geo.left(), max(geo.left(), geo.right() - self.width()))
        ny = random.randint(geo.top(), max(geo.top(), geo.bottom() - self.height()))
        self.move(nx, ny)
        # Slight random direction change after hop
        self.direction = random.choice([-1, 1])

    # ---------------- Motion helpers ----------------
    def _floor_y(self) -> int:
        geo = self._screen_geometry()
        return geo.bottom() - self.height() - 40  # padding from bottom

    def _on_ground(self) -> bool:
        return self.y() >= self._floor_y() - 2

    def _apply_motion(self):
        if self.current_state in ('walk', 'run', 'jump'):
            # Horizontal movement
            if self.dx != 0:
                new_x = self.x() + self.dx
                geo = self._screen_geometry()
                # Bounce at edges
                if new_x <= geo.left():
                    new_x = geo.left()
                    self.direction = 1
                    self.dx = abs(self.dx)
                    if self.current_state == 'idle':
                        self.set_state('walk')
                elif new_x + self.width() >= geo.right():
                    new_x = geo.right() - self.width()
                    self.direction = -1
                    self.dx = -abs(self.dx)
                    if self.current_state == 'idle':
                        self.set_state('walk')
                self.move(new_x, self.y())

            # Jump physics
            if self.current_state == 'jump':
                # Apply vertical velocity
                new_y = self.y() + self.vy
                self.vy += self.gravity
                floor_y = self._floor_y()
                if new_y >= floor_y:
                    new_y = floor_y
                    self.vy = 0
                self.move(self.x(), new_y)
        # End of motion updates

    # ---------------- Random Behavior ----------------
    def _schedule_next_behavior(self):
        if not self.random_behavior_enabled:
            return
        delay = random.randint(RANDOM_BEHAVIOR_MIN_MS, RANDOM_BEHAVIOR_MAX_MS)
        self.behavior_timer.start(delay)
        if DEBUG:
            print(f"[PET] Next behavior in {delay} ms")

    def _choose_random_behavior(self, reschedule: bool = True, forced: bool = False):
        # Avoid interrupting jump mid-air unless forced
        if (not self.random_behavior_enabled) or (self.current_state == 'jump' and self.vy != 0 and not forced):
            self._schedule_next_behavior()
            return
        states = list(RANDOM_BEHAVIOR_WEIGHTS.keys())
        weights = [RANDOM_BEHAVIOR_WEIGHTS[s] for s in states]
        choice = random.choices(states, weights=weights, k=1)[0]
        if choice in ('walk', 'run'):
            self.direction = random.choice([-1, 1])
        if choice == 'jump':
            self.set_state('jump')
        else:
            self.set_state(choice)
        if reschedule:
            self._schedule_next_behavior()

    # ---------------- Voice Control ----------------
    def _start_voice_thread(self):
        try:
            import speech_recognition as sr  # type: ignore
        except ImportError:
            if DEBUG:
                print('[PET] speech_recognition not installed; voice disabled.')
            return

        def voice_loop():
            r = sr.Recognizer()
            r.energy_threshold = VOICE_ENERGY_THRESHOLD
            mic = None
            try:
                mic = sr.Microphone()
            except Exception as e:
                if DEBUG:
                    print(f'[PET] Microphone init failed: {e}')
                return
            if DEBUG:
                print('[PET] Voice thread started.')
            # Optional ambient noise calibration
            try:
                if DEBUG:
                    print('[PET][VOICE] Calibrating ambient noise (0.8s)...')
                with mic as source:
                    r.adjust_for_ambient_noise(source, duration=0.8)
                if DEBUG:
                    print(f'[PET][VOICE] Calibration done. Energy threshold={r.energy_threshold}')
            except Exception as e:
                if DEBUG:
                    print(f'[PET][VOICE] Calibration failed: {e}')
            while self._voice_running:
                try:
                    if DEBUG:
                        print('[PET][VOICE] Listening...')
                    with mic as source:
                        audio = r.listen(source, phrase_time_limit=3, timeout=5)
                    if DEBUG:
                        # Provide simple metrics about captured audio
                        try:
                            raw = audio.get_raw_data()
                            dur = len(raw) / (audio.sample_rate * audio.sample_width) if audio.sample_rate and audio.sample_width else 0
                            print(f'[PET][VOICE] Captured audio: {len(raw)} bytes ~{dur:.2f}s')
                        except Exception:
                            print('[PET][VOICE] Captured audio (size unknown)')
                    try:
                        text = r.recognize_google(audio).lower()
                        if DEBUG:
                            print(f'[PET][VOICE] Heard: {text}')
                        # Emit to main thread (thread-safe)
                        self.voice_text.emit(text)
                    except sr.UnknownValueError:
                        if DEBUG:
                            print('[PET][VOICE] Unrecognized speech')
                        continue
                    except sr.RequestError as e:
                        if DEBUG:
                            print(f'[PET][VOICE] API error: {e}')
                        time.sleep(2)
                except Exception as e:
                    if DEBUG:
                        print(f'[PET][VOICE] Loop error: {e}')
                    time.sleep(1)
            if DEBUG:
                print('[PET][VOICE] Thread exiting.')

        self.voice_thread = threading.Thread(target=voice_loop, daemon=True)
        self.voice_thread.start()

    def _process_voice_command(self, text: str):
        now = time.time()
        # Rate limit (ignore commands if last accepted < 0.8s ago)
        if now - self._last_voice_command_ts < 0.8:
            if DEBUG:
                print('[PET][VOICE] Ignored (rate limit).')
            return
        matched = False
        try:
            for phrase, action in VOICE_PHRASES.items():
                if phrase in text:
                    matched = True
                    if action == 'idle':
                        self.set_state('idle')
                    elif action == 'jump':
                        self.set_state('jump')
                    elif action == 'walk_left':
                        self.direction = -1
                        self.set_state('walk')
                    elif action == 'walk_right':
                        self.direction = 1
                        self.set_state('walk')
                    elif action == 'run_left':
                        self.direction = -1
                        self.set_state('run')
                    elif action == 'run_right':
                        self.direction = 1
                        self.set_state('run')
                    elif action == 'quit_app':
                        if DEBUG:
                            print('[PET][VOICE] Quitting application via voice command.')
                        QtWidgets.QApplication.quit()
                    elif action == 'random_on':
                        if not self.random_behavior_enabled:
                            self.random_behavior_enabled = True
                            if DEBUG:
                                print('[PET][VOICE] Random behavior ENABLED')
                            self._schedule_next_behavior()
                    elif action == 'random_off':
                        if self.random_behavior_enabled:
                            self.random_behavior_enabled = False
                            if hasattr(self, 'behavior_timer'):
                                self.behavior_timer.stop()
                            if DEBUG:
                                print('[PET][VOICE] Random behavior DISABLED')
                    break
        finally:
            if matched:
                self._last_voice_command_ts = now
            elif DEBUG:
                print(f"[PET][VOICE] No command match: '{text}'")

    def closeEvent(self, event):  # Ensure voice thread stops
        self._voice_running = False
        # Stop talk timer
        if hasattr(self, 'talk_timer'):
            self.talk_timer.stop()
        return super().closeEvent(event)

    # ---------------- Talking / Speech Output ----------------
    def _schedule_next_talk(self):
        if not self.talking_enabled or not TALK_PHRASES:
            return
        delay = random.randint(TALK_MIN_MS, TALK_MAX_MS)
        self.talk_timer.start(delay)
        if DEBUG:
            print(f"[PET] Next phrase in {delay} ms")

    def _speak_random_phrase(self, force: bool = False):
        if not TALK_PHRASES:
            return
        if not force and (not self.talking_enabled):
            return
        # Avoid speaking immediately after a voice command (feedback loop) unless forced
        if not force and (time.time() - self._last_voice_command_ts < 2.5):
            if DEBUG:
                print('[PET][TALK] Delaying due to recent voice command')
            self._schedule_next_talk()
            return
        phrase = random.choice(TALK_PHRASES)
        if DEBUG:
            print(f"[PET][TALK] Speaking: {phrase}")
        threading.Thread(target=self._speak_phrase_engine, args=(phrase,), daemon=True).start()
        # Schedule the next phrase
        self._schedule_next_talk()

    def _speak_phrase_engine(self, phrase: str):
        if TALK_ENGINE == 'pyttsx3':
            try:
                import pyttsx3  # type: ignore
                engine = pyttsx3.init()
                try:
                    engine.setProperty('rate', TALK_RATE)
                    engine.setProperty('volume', TALK_VOLUME)
                except Exception:
                    pass
                engine.say(phrase)
                engine.runAndWait()
                engine.stop()
            except Exception as e:
                if DEBUG:
                    print(f"[PET][TALK] Error: {e}")
        else:
            if DEBUG:
                print(f"[PET][TALK] Unknown engine '{TALK_ENGINE}'")

