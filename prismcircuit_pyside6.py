import sys
import os
import json
import time
import random
import threading
from pathlib import Path

# Force Qt to use FFmpeg backend for VP9 alpha channel support
os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QPushButton, QFrame, QGridLayout, QCheckBox, QRadioButton,
                             QSpinBox, QLineEdit, QFileDialog, QMessageBox, QScrollArea, QButtonGroup,
                             QListWidget, QListWidgetItem, QDialog, QGroupBox, QComboBox, QAbstractItemView)
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QUrl, QPropertyAnimation, QRect, QEasingCurve, QThread
from PySide6.QtGui import (QPalette, QColor, QFont, QPainter, QBrush, QImage, QPixmap, 
                           QFontDatabase, QLinearGradient, QPen, QPainterPath, QActionGroup)
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
import vlc
import glob

class PNGSequenceWidget(QWidget):
    """PNG sequence transition with alpha channel"""
    finished = Signal()
    
    def __init__(self, sequence_folder, parent=None, loop=False):
        super().__init__(parent)
        self.frames = []
        self.current_frame_idx = 0
        self.loop = loop
        self.timer = QTimer()
        self.timer.timeout.connect(self.next_frame)
        self.fps = 30  # 30 fps
        
        # Load PNG sequence
        self.load_frames(sequence_folder)
    
    def load_frames(self, folder_path):
        """Load PNG sequence from folder"""
        try:
            folder = Path(folder_path)
            if not folder.exists():
                print(f"Transition folder not found: {folder_path}")
                self.finished.emit()
                return
            
            # Find all PNG files matching the pattern
            png_files = sorted(folder.glob("*.png"))
            
            if not png_files:
                print(f"No PNG files found in {folder_path}")
                self.finished.emit()
                return
            
            print(f"Loading {len(png_files)} transition frames...")
            
            # Load each PNG with alpha channel
            for png_file in png_files:
                pixmap = QPixmap(str(png_file))
                if not pixmap.isNull():
                    self.frames.append(pixmap)
            
            print(f"Loaded {len(self.frames)} frames")
            
            if self.frames:
                self.timer.start(int(1000 / self.fps))
            else:
                self.finished.emit()
                
        except Exception as e:
            print(f"Error loading PNG sequence: {e}")
            self.finished.emit()
    
    def next_frame(self):
        """Display next frame"""
        self.current_frame_idx += 1
        
        if self.current_frame_idx >= len(self.frames):
            if self.loop:
                self.current_frame_idx = 0
            else:
                self.timer.stop()
                self.finished.emit()
                return
        
        self.update()
    
    def paintEvent(self, event):
        """Paint current frame"""
        if not self.frames or self.current_frame_idx >= len(self.frames):
            return
        
        painter = QPainter(self)
        # Draw the PNG with alpha channel preserved
        painter.drawPixmap(0, 0, self.width(), self.height(), self.frames[self.current_frame_idx])
    
    def stop(self):
        """Stop animation"""
        self.timer.stop()

class LoopingBorderWidget(QWidget):
    """Looping PNG sequence for placement borders"""
    
    def __init__(self, frames=None, sequence_folder=None, parent=None):
        super().__init__(parent)
        self.frames = frames if frames else []
        self.current_frame_idx = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.next_frame)
        self.fps = 30
        
        # Enable transparency
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        
        # Load frames from folder if not provided preloaded
        if not self.frames and sequence_folder:
            self.load_frames(sequence_folder)
        elif self.frames:
            # Start animation immediately if frames were preloaded
            self.timer.start(int(1000 / self.fps))
    
    def load_frames(self, folder_path):
        """Load PNG sequence from folder"""
        try:
            folder = Path(folder_path)
            if not folder.exists():
                return
            
            # Find all PNG files
            png_files = sorted(folder.glob("*.png"))
            
            if not png_files:
                return
            
            print(f"Loading {len(png_files)} border frames from {folder.name}...")
            
            # Load each PNG with alpha channel
            for png_file in png_files:
                pixmap = QPixmap(str(png_file))
                if not pixmap.isNull():
                    self.frames.append(pixmap)
            
            if self.frames:
                self.timer.start(int(1000 / self.fps))
                
        except Exception as e:
            print(f"Error loading border sequence: {e}")
    
    @staticmethod
    def preload_frames(folder_path):
        """Preload frames from folder and return list of pixmaps"""
        frames = []
        try:
            folder = Path(folder_path)
            if not folder.exists():
                return frames
            
            png_files = sorted(folder.glob("*.png"))
            if not png_files:
                return frames
            
            print(f"Preloading {len(png_files)} border frames from {folder.name}...")
            
            for png_file in png_files:
                pixmap = QPixmap(str(png_file))
                if not pixmap.isNull():
                    frames.append(pixmap)
                    
        except Exception as e:
            print(f"Error preloading border sequence: {e}")
        
        return frames
    
    def next_frame(self):
        """Display next frame and loop"""
        if self.frames:
            self.current_frame_idx = (self.current_frame_idx + 1) % len(self.frames)
            self.update()
    
    def paintEvent(self, event):
        """Paint current frame with transparency"""
        if not self.frames:
            return
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        # Set composition mode to ensure transparency works
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        # Draw the border PNG scaled to widget size
        painter.drawPixmap(0, 0, self.width(), self.height(), self.frames[self.current_frame_idx])
    
    def stop(self):
        """Stop animation"""
        self.timer.stop()

class WinnerOverlay(QWidget):
    """Looping PNG sequence overlay for winner - matches PNGSequenceWidget structure"""
    
    def __init__(self, frames, parent=None):
        super().__init__(parent)
        # Make copies of frames to avoid sharing pixmaps
        self.frames = [frame.copy() for frame in frames] if frames else []
        self.current_frame_idx = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.next_frame)
        self.fps = 30
        # Don't start timer here - wait until start() is called
    
    def start(self):
        """Start the animation"""
        if self.frames:
            self.timer.start(int(1000 / self.fps))
    
    def next_frame(self):
        """Display next frame and loop"""
        if self.frames:
            self.current_frame_idx = (self.current_frame_idx + 1) % len(self.frames)
            self.update()
    
    def paintEvent(self, event):
        """Paint current frame - matches PNGSequenceWidget"""
        if not self.frames:
            return
        
        painter = QPainter(self)
        # Draw the PNG with alpha channel preserved, scaled to widget size
        painter.drawPixmap(0, 0, self.width(), self.height(), self.frames[self.current_frame_idx])
    
    def stop(self):
        """Stop animation"""
        self.timer.stop()

class PlaylistManager(QDialog):
    """Playlist management window"""
    playlist_updated = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("Playlist Manager")
        self.setGeometry(200, 200, 700, 600)
        self.setModal(False)  # Allow interaction with main window
        
        self.playlist = []  # List of dicts: {game_num, game_name, players, match_type}
        self.current_index = 0
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the playlist manager UI"""
        layout = QVBoxLayout(self)
        
        # Top info bar
        info_layout = QHBoxLayout()
        self.match_count_label = QLabel("Matches: 0")
        self.match_count_label.setStyleSheet("font-weight: bold;")
        info_layout.addWidget(self.match_count_label)
        
        info_layout.addStretch()
        
        self.runtime_label = QLabel("Est. Runtime: 00:00:00")
        self.runtime_label.setStyleSheet("font-weight: bold;")
        info_layout.addWidget(self.runtime_label)
        layout.addLayout(info_layout)
        
        # Playlist display
        self.playlist_widget = QListWidget()
        self.playlist_widget.setDragDropMode(QAbstractItemView.InternalMove)
        self.playlist_widget.setDefaultDropAction(Qt.MoveAction)
        self.playlist_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.playlist_widget.model().rowsMoved.connect(self.on_rows_moved)
        self.playlist_widget.setStyleSheet("""
            QListWidget {
                font-size: 14px;
                background-color: #2b2b2b;
                border: 1px solid #555;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #444;
            }
            QListWidget::item:selected {
                background-color: #4a6da7;
            }
            QListWidget::item[current="true"] {
                background-color: #2d5a2d;
            }
        """)
        layout.addWidget(self.playlist_widget)
        
        # Reorder buttons
        reorder_layout = QHBoxLayout()
        
        move_up_btn = QPushButton("▲ Move Up")
        move_up_btn.clicked.connect(self.move_item_up)
        reorder_layout.addWidget(move_up_btn)
        
        move_down_btn = QPushButton("▼ Move Down")
        move_down_btn.clicked.connect(self.move_item_down)
        reorder_layout.addWidget(move_down_btn)
        
        reorder_layout.addStretch()
        
        remove_btn = QPushButton("Remove Selected")
        remove_btn.setStyleSheet("background-color: #c44;")
        remove_btn.clicked.connect(self.remove_selected)
        reorder_layout.addWidget(remove_btn)
        
        clear_btn = QPushButton("Clear All")
        clear_btn.setStyleSheet("background-color: #844;")
        clear_btn.clicked.connect(self.clear_playlist)
        reorder_layout.addWidget(clear_btn)
        
        layout.addLayout(reorder_layout)
        
        # Generation section
        gen_group = QGroupBox("Generate Playlist")
        gen_layout = QVBoxLayout(gen_group)
        
        # Match type for generation
        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("Match Type:"))
        self.gen_match_type = QComboBox()
        self.gen_match_type.addItems(["1v1", "4-Player FFA"])
        type_layout.addWidget(self.gen_match_type)
        type_layout.addStretch()
        gen_layout.addLayout(type_layout)
        
        # Number of matches
        count_layout = QHBoxLayout()
        count_layout.addWidget(QLabel("Number of Matches:"))
        self.gen_count_spin = QSpinBox()
        self.gen_count_spin.setRange(1, 500)
        self.gen_count_spin.setValue(10)
        count_layout.addWidget(self.gen_count_spin)
        
        self.gen_all_check = QCheckBox("All Combinations")
        self.gen_all_check.toggled.connect(lambda c: self.gen_count_spin.setEnabled(not c))
        count_layout.addWidget(self.gen_all_check)
        count_layout.addStretch()
        gen_layout.addLayout(count_layout)
        
        # Generate button
        generate_btn = QPushButton("Generate Playlist")
        generate_btn.setStyleSheet("background-color: #4CAF50; font-weight: bold; padding: 10px;")
        generate_btn.clicked.connect(self.generate_playlist)
        gen_layout.addWidget(generate_btn)
        
        layout.addWidget(gen_group)
        
        # Save/Load buttons
        file_layout = QHBoxLayout()
        
        save_btn = QPushButton("Save Playlist...")
        save_btn.setStyleSheet("background-color: #2196F3;")
        save_btn.clicked.connect(self.save_playlist)
        file_layout.addWidget(save_btn)
        
        load_btn = QPushButton("Load Playlist...")
        load_btn.setStyleSheet("background-color: #FF9800;")
        load_btn.clicked.connect(self.load_playlist)
        file_layout.addWidget(load_btn)
        
        file_layout.addStretch()
        
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        file_layout.addWidget(close_btn)
        
        layout.addLayout(file_layout)
    
    def on_rows_moved(self):
        """Handle drag and drop reordering"""
        self.sync_playlist_from_widget()
        self.update_display()
    
    def sync_playlist_from_widget(self):
        """Sync internal playlist with widget order after drag/drop"""
        new_playlist = []
        for i in range(self.playlist_widget.count()):
            item = self.playlist_widget.item(i)
            data = item.data(Qt.UserRole)
            if data:
                new_playlist.append(data)
        self.playlist = new_playlist
    
    def move_item_up(self):
        """Move selected item up"""
        row = self.playlist_widget.currentRow()
        if row > 0:
            self.playlist[row], self.playlist[row-1] = self.playlist[row-1], self.playlist[row]
            self.refresh_list()
            self.playlist_widget.setCurrentRow(row - 1)
    
    def move_item_down(self):
        """Move selected item down"""
        row = self.playlist_widget.currentRow()
        if row < len(self.playlist) - 1:
            self.playlist[row], self.playlist[row+1] = self.playlist[row+1], self.playlist[row]
            self.refresh_list()
            self.playlist_widget.setCurrentRow(row + 1)
    
    def remove_selected(self):
        """Remove selected item from playlist"""
        row = self.playlist_widget.currentRow()
        if row >= 0:
            del self.playlist[row]
            if self.current_index >= len(self.playlist):
                self.current_index = max(0, len(self.playlist) - 1)
            elif row < self.current_index:
                self.current_index -= 1
            self.refresh_list()
            self.update_display()
    
    def clear_playlist(self):
        """Clear entire playlist"""
        reply = QMessageBox.question(self, "Clear Playlist",
                                     "Are you sure you want to clear the entire playlist?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.playlist = []
            self.current_index = 0
            self.refresh_list()
            self.update_display()
    
    def generate_playlist(self):
        """Generate playlist based on settings"""
        if not self.parent_window:
            return
        
        match_type = '1v1' if self.gen_match_type.currentIndex() == 0 else '4player'
        player_count = 2 if match_type == '1v1' else 4
        
        # Get available players and games from parent
        available_players = self.parent_window.available_players
        available_games = self.parent_window.available_games
        match_history = self.parent_window.match_history
        
        if len(available_players) < player_count:
            QMessageBox.warning(self, "Not Enough Players",
                              f"Need at least {player_count} players for {match_type} matches.")
            return
        
        if not available_games:
            QMessageBox.warning(self, "No Games", "No games found in gamedata folder.")
            return
        
        # Generate all possible valid combinations
        from itertools import combinations
        
        all_combos = []  # List of (game_num, game_name, players_tuple)
        
        players_path = Path(self.parent_window.settings['players_path'])
        
        for game_num in available_games:
            # Get players who have this game (check ALL available players, not selected_players)
            players_with_game = []
            for player in available_players:
                player_folder = players_path / player
                video_files = list(player_folder.glob(f'{game_num}.*'))
                if video_files:
                    players_with_game.append(player)
            
            if len(players_with_game) < player_count:
                continue
            
            # Get game name
            game_name = self.get_game_name(game_num)
            
            # Get all player combinations for this game
            for combo in combinations(players_with_game, player_count):
                combo_sorted = tuple(sorted(combo))
                
                # Skip if already in match history
                if game_num in match_history and combo_sorted in match_history[game_num]:
                    continue
                
                all_combos.append({
                    'game_num': game_num,
                    'game_name': game_name,
                    'players': list(combo),
                    'match_type': match_type
                })
        
        if not all_combos:
            QMessageBox.warning(self, "No Valid Matchups",
                              "No valid matchups found. All combinations may already be in match history.")
            return
        
        # Shuffle for randomness
        random.shuffle(all_combos)
        
        # Determine how many to use
        if self.gen_all_check.isChecked():
            selected_combos = all_combos
        else:
            count = min(self.gen_count_spin.value(), len(all_combos))
            selected_combos = all_combos[:count]
        
        # Add to playlist (append to existing)
        self.playlist.extend(selected_combos)
        
        self.refresh_list()
        self.update_display()
        
        QMessageBox.information(self, "Playlist Generated",
                              f"Added {len(selected_combos)} matches to playlist.")
    
    def get_game_name(self, game_num):
        """Get game name from game data file"""
        if not self.parent_window:
            return f"Game {game_num}"
        
        gamedata_path = Path(self.parent_window.settings['gamedata_path'])
        game_file = gamedata_path / f'Game_{game_num}.txt'
        
        try:
            with open(game_file, 'r') as f:
                for line in f:
                    if line.startswith('GAME_NAME:'):
                        return line.split(':', 1)[1].strip()
        except:
            pass
        
        return f"Game {game_num}"
    
    def get_match_duration(self, match_data):
        """Get estimated duration for a match (longest player time)"""
        if not self.parent_window:
            return 0
        
        gamedata_path = Path(self.parent_window.settings['gamedata_path'])
        game_file = gamedata_path / f"Game_{match_data['game_num']}.txt"
        
        max_time = 0
        try:
            with open(game_file, 'r') as f:
                for line in f:
                    if ' - ' in line and 'Time:' in line:
                        # Extract player name and check if in this match
                        player_name = line.split(' - ')[0].strip()
                        if player_name in match_data['players']:
                            time_parts = line.split('Time:')[1].split('Score:')[0].split('Place:')[0].strip()
                            time_seconds = self.parent_window.parse_timeline_time(time_parts)
                            if time_seconds and time_seconds > max_time:
                                max_time = time_seconds
        except:
            pass
        
        return max_time
    
    def refresh_list(self):
        """Refresh the playlist widget"""
        self.playlist_widget.clear()
        
        for i, match in enumerate(self.playlist):
            players_str = ', '.join(match['players'])
            match_type_str = "(4P)" if match['match_type'] == '4player' else ""
            display_text = f"Game_{match['game_num']} | {match['game_name']} | {players_str} {match_type_str}"
            
            item = QListWidgetItem(display_text)
            item.setData(Qt.UserRole, match)
            
            # Highlight current match
            if i == self.current_index:
                item.setText(f"▶ {display_text}")
                item.setBackground(QColor(45, 90, 45))
            
            self.playlist_widget.addItem(item)
    
    def update_display(self):
        """Update match count and runtime labels"""
        self.match_count_label.setText(f"Matches: {len(self.playlist)}")
        
        # Calculate total runtime from current position
        total_seconds = 0
        for i, match in enumerate(self.playlist):
            if i >= self.current_index:
                total_seconds += self.get_match_duration(match)
        
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = int(total_seconds % 60)
        self.runtime_label.setText(f"Est. Remaining: {hours:02d}:{minutes:02d}:{seconds:02d}")
        
        self.playlist_updated.emit()
    
    def advance_to_next(self):
        """Advance to next match in playlist"""
        if self.current_index < len(self.playlist) - 1:
            self.current_index += 1
            self.refresh_list()
            self.update_display()
            return True
        return False
    
    def get_current_match(self):
        """Get current match data"""
        if 0 <= self.current_index < len(self.playlist):
            return self.playlist[self.current_index]
        return None
    
    def has_more_matches(self):
        """Check if there are more matches"""
        return self.current_index < len(self.playlist)
    
    def save_playlist(self):
        """Save playlist to file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Playlist",
            "",
            "Playlist files (*.txt);;All files (*.*)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w') as f:
                    f.write("# PrismCircuit Playlist\n")
                    f.write(f"# Current Position: {self.current_index}\n")
                    f.write("#\n")
                    for match in self.playlist:
                        players_str = ', '.join(match['players'])
                        f.write(f"Game_{match['game_num']} | {match['game_name']} | {players_str} | {match['match_type']}\n")
                
                QMessageBox.information(self, "Saved", f"Playlist saved to {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not save playlist: {e}")
    
    def load_playlist(self):
        """Load playlist from file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Load Playlist",
            "",
            "Playlist files (*.txt);;All files (*.*)"
        )
        
        if file_path:
            try:
                new_playlist = []
                new_position = 0
                
                with open(file_path, 'r') as f:
                    for line in f:
                        line = line.strip()
                        
                        # Parse position from header
                        if line.startswith('# Current Position:'):
                            try:
                                new_position = int(line.split(':')[1].strip())
                            except:
                                pass
                            continue
                        
                        # Skip comments and empty lines
                        if line.startswith('#') or not line:
                            continue
                        
                        # Parse match line: Game_XXX | Game Name | Player1, Player2 | match_type
                        parts = [p.strip() for p in line.split('|')]
                        if len(parts) >= 3:
                            game_num = parts[0].replace('Game_', '')
                            game_name = parts[1]
                            players = [p.strip() for p in parts[2].split(',')]
                            match_type = parts[3] if len(parts) > 3 else '1v1'
                            
                            new_playlist.append({
                                'game_num': game_num,
                                'game_name': game_name,
                                'players': players,
                                'match_type': match_type
                            })
                
                self.playlist = new_playlist
                self.current_index = min(new_position, len(new_playlist) - 1) if new_playlist else 0
                self.refresh_list()
                self.update_display()
                
                QMessageBox.information(self, "Loaded", f"Loaded {len(new_playlist)} matches from playlist.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not load playlist: {e}")


class PlaybackSignals(QObject):
    """Signals for thread-safe communication"""
    show_dnf = Signal(int)
    apply_border = Signal(int, int)
    start_transition = Signal(int)
    update_audio = Signal()

class PrismCircuit(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PrismCircuit v3.0 - PySide6 Edition")
        self.setGeometry(100, 100, 1920, 1080)
        
        # Get application directory for settings
        self.app_dir = Path(__file__).parent.absolute()
        
        # Load custom font (PowerlLordHalftoneItalic) - for game titles
        self.custom_font_family = None
        font_path = self.app_dir / "PowerLordHalftoneItalic-KmwA.otf"  # Game title font
        if font_path.exists():
            font_id = QFontDatabase.addApplicationFont(str(font_path))
            if font_id != -1:
                font_families = QFontDatabase.applicationFontFamilies(font_id)
                if font_families:
                    self.custom_font_family = font_families[0]
                    print(f"Loaded game title font: {self.custom_font_family}")
            else:
                print(f"Failed to load font from {font_path}")
        else:
            print(f"Font file not found: {font_path}")
        
        # Load general text font (Signwood) - for everything except game titles
        self.general_font_family = None
        general_font_path = self.app_dir / "Signwood-vnvD7.ttf"
        if general_font_path.exists():
            font_id = QFontDatabase.addApplicationFont(str(general_font_path))
            if font_id != -1:
                font_families = QFontDatabase.applicationFontFamilies(font_id)
                if font_families:
                    self.general_font_family = font_families[0]
                    print(f"Loaded general text font: {self.general_font_family}")
            else:
                print(f"Failed to load font from {general_font_path}")
        else:
            print(f"General font file not found: {general_font_path}")
        
        # Settings
        self.settings = {
            'players_path': '',
            'gamedata_path': '',
            'transition_midpoint': 1.1,  # Seconds until results screen shows during transition
            'auto_countdown': False,
            'countdown_duration': 5,
            'post_finish_delay': 4,
            'results_auto_advance': False,
            'results_auto_duration': 10,
            'show_rankings': True,
            'show_times': False,
            'show_time_diff': False,
            'ffa_wait_all': True,
            'auto_audio_switch': False,
            'auto_audio_min': 25,
            'auto_audio_max': 55,
            'betting_period_enabled': False,
            'betting_period_duration': 30
        }
        
        self.load_settings()
        
        # Match history
        self.match_history = {}
        self.load_match_history()
        
        # State
        self.exhibition_active = False
        self.current_state = 'welcome'
        self.match_type = '1v1'
        self.selected_players = []
        self.available_players = []
        self.available_games = []
        
        # Match state
        self.current_game_num = None
        self.current_game_name = None
        self.current_challenge = None
        self.current_match_players = []
        self.player_finish_times = {}
        self.player_dnf = {}
        self.finished_players = []
        
        # VLC state
        time.sleep(0.3)
        self.vlc_instance = vlc.Instance('--no-xlib --quiet')
        self.media_players = []
        self.video_widgets = []
        self.video_labels = []
        self.current_time = 0
        self.is_playing = False
        self.playback_thread = None
        self.stop_flag = False
        
        # Audio tracking
        self.active_audio_idx = 0
        self.last_audio_switch_time = 0
        self.next_auto_switch_delay = 0
        
        # Playlist mode
        self.playlist_manager = None
        self.use_playlist_mode = False
        
        # Playback signals for thread-safe communication
        self.signals = PlaybackSignals()
        self.signals.show_dnf.connect(self.show_dnf_overlay)
        self.signals.apply_border.connect(self.apply_placement_border)
        self.signals.start_transition.connect(lambda delay: QTimer.singleShot(delay, self.start_transition))
        self.signals.update_audio.connect(self.update_audio_indicators)
        
        # Setup UI
        self.setup_menu()
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        self.show_welcome_screen()
        
        # Set dark theme
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #1a1a1a;
                color: white;
            }
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QLabel {
                color: white;
            }
        """)
    
    def setup_menu(self):
        """Create menu bar"""
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("File")
        
        # Start Exhibition submenu
        start_menu = file_menu.addMenu("Start Exhibition")
        
        self.exhibition_mode_group = QActionGroup(self)
        self.exhibition_mode_group.setExclusive(True)
        
        self.mode_1v1_action = start_menu.addAction("1v1")
        self.mode_1v1_action.setCheckable(True)
        self.mode_1v1_action.setChecked(True)
        self.mode_1v1_action.triggered.connect(lambda: self.start_exhibition_mode('1v1'))
        self.exhibition_mode_group.addAction(self.mode_1v1_action)
        
        self.mode_2v2_action = start_menu.addAction("2v2")
        self.mode_2v2_action.setCheckable(True)
        self.mode_2v2_action.setEnabled(False)  # Future feature
        self.exhibition_mode_group.addAction(self.mode_2v2_action)
        
        self.mode_4p_action = start_menu.addAction("4 Player FFA")
        self.mode_4p_action.setCheckable(True)
        self.mode_4p_action.triggered.connect(lambda: self.start_exhibition_mode('4player'))
        self.exhibition_mode_group.addAction(self.mode_4p_action)
        
        start_menu.addSeparator()
        
        self.mode_playlist_action = start_menu.addAction("Use Playlist")
        self.mode_playlist_action.setCheckable(True)
        self.mode_playlist_action.triggered.connect(lambda: self.start_exhibition_mode('playlist'))
        self.exhibition_mode_group.addAction(self.mode_playlist_action)
        
        file_menu.addAction("Playlist Manager...", self.open_playlist_manager)
        file_menu.addSeparator()
        
        self.end_exhibition_action = file_menu.addAction("End Exhibition", self.end_exhibition)
        self.end_exhibition_action.setEnabled(False)
        self.return_menu_action = file_menu.addAction("Return to Menu", self.return_to_menu)
        self.return_menu_action.setEnabled(False)
        file_menu.addSeparator()
        file_menu.addAction("Preferences...", self.show_preferences)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)
        
        # Controls menu
        self.controls_menu = menubar.addMenu("Controls")
        self.controls_menu.setEnabled(False)
        self.start_match_action = self.controls_menu.addAction("Start Match", self.start_match_from_menu)
        self.start_match_action.setEnabled(False)
        self.pause_match_action = self.controls_menu.addAction("Pause Match", self.pause_match)
        self.pause_match_action.setEnabled(False)
        self.resume_match_action = self.controls_menu.addAction("Resume Match", self.resume_match)
        self.resume_match_action.setEnabled(False)
        self.controls_menu.addSeparator()
        self.end_match_action = self.controls_menu.addAction("End Match (No Winner)", self.end_match_no_winner)
        self.end_match_action.setEnabled(False)
        
        # Help menu
        help_menu = menubar.addMenu("Help")
        help_menu.addAction("About PrismCircuit", self.show_about)
    
    def clear_layout(self, layout):
        """Clear all widgets from layout"""
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                self.clear_layout(item.layout())
    
    def show_welcome_screen(self):
        """Show welcome screen"""
        self.clear_layout(self.main_layout)
        self.current_state = 'welcome'
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignCenter)
        
        title = QLabel("PrismCircuit")
        title.setStyleSheet("font-size: 48px; font-weight: bold; color: #FFD700;")
        layout.addWidget(title, alignment=Qt.AlignCenter)
        
        subtitle = QLabel("Multi-Player Game Replay System v3.0 - PySide6 Edition")
        subtitle.setStyleSheet("font-size: 18px; color: #CCCCCC;")
        layout.addWidget(subtitle, alignment=Qt.AlignCenter)
        
        powered = QLabel("Hardware Accelerated with True Transparency Support")
        powered.setStyleSheet("font-size: 12px; color: #888888; margin-top: 10px;")
        layout.addWidget(powered, alignment=Qt.AlignCenter)
        
        start_btn = QPushButton("Start Exhibition")
        start_btn.setStyleSheet("font-size: 16px; padding: 15px 40px; margin-top: 40px;")
        start_btn.clicked.connect(self.new_exhibition)
        layout.addWidget(start_btn, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
    
    def open_playlist_manager(self):
        """Open the playlist manager window"""
        # Ensure content is scanned first
        if not self.settings['players_path'] or not self.settings['gamedata_path']:
            QMessageBox.warning(self, "Setup Required",
                              "Please set players and gamedata folders in Preferences first.")
            self.show_preferences()
            return
        
        # Scan content if not already done
        if not self.available_players or not self.available_games:
            self.scan_available_content()
        
        if self.playlist_manager is None:
            self.playlist_manager = PlaylistManager(self)
        
        self.playlist_manager.show()
        self.playlist_manager.raise_()
        self.playlist_manager.activateWindow()
    
    def start_exhibition_mode(self, mode):
        """Start exhibition with specified mode"""
        if not self.settings['players_path'] or not self.settings['gamedata_path']:
            QMessageBox.warning(self, "Setup Required",
                              "Please set players and gamedata folders in Preferences first.")
            self.show_preferences()
            return
        
        # Handle playlist mode
        if mode == 'playlist':
            self.use_playlist_mode = True
            # Ensure playlist manager exists and has matches
            if self.playlist_manager is None:
                self.playlist_manager = PlaylistManager(self)
            
            if not self.playlist_manager.has_more_matches():
                QMessageBox.warning(self, "Empty Playlist",
                                  "No matches in playlist. Please open Playlist Manager and generate or load a playlist.")
                self.open_playlist_manager()
                return
        else:
            self.use_playlist_mode = False
            self.match_type = mode
        
        # Recreate VLC instance for clean audio
        try:
            if hasattr(self, 'vlc_instance') and self.vlc_instance:
                self.vlc_instance.release()
        except:
            pass
        
        time.sleep(0.3)
        self.vlc_instance = vlc.Instance('--no-xlib --quiet')
        
        # Scan for players and games
        self.scan_available_content()
        
        if not self.available_players:
            QMessageBox.critical(self, "Error", "No player folders found!")
            return
        
        if not self.available_games:
            QMessageBox.critical(self, "Error", "No game data files found!")
            return
        
        # Preload border sequences
        self.preload_border_sequences()
        
        self.exhibition_active = True
        self.end_exhibition_action.setEnabled(True)
        self.return_menu_action.setEnabled(True)
        
        if self.use_playlist_mode:
            # Skip setup screen, go directly to first match
            self.selected_players = self.available_players.copy()
            self.setup_next_match()
        else:
            self.show_setup_screen()
    
    def new_exhibition(self):
        """Start new exhibition (legacy method, opens setup screen)"""
        self.start_exhibition_mode('1v1')
    
    def preload_border_sequences(self):
        """Preload winner overlay PNG sequence for instant display"""
        self.preloaded_winner_overlay = None
        
        if self.settings.get('gamedata_path'):
            base_path = Path(self.settings['gamedata_path']).parent
        elif self.settings.get('players_path'):
            base_path = Path(self.settings['players_path']).parent
        else:
            return
        
        winner_folder = base_path / 'WinnerOverlay'
        if winner_folder.exists():
            frames = LoopingBorderWidget.preload_frames(str(winner_folder))
            if frames:
                self.preloaded_winner_overlay = frames
                print(f"Preloaded {len(frames)} frames for WinnerOverlay")
    
    def scan_available_content(self):
        """Scan for available players and games"""
        self.available_players = []
        players_path = Path(self.settings['players_path'])
        if players_path.exists():
            self.available_players = [f.name for f in players_path.iterdir() if f.is_dir()]
        
        self.available_games = []
        gamedata_path = Path(self.settings['gamedata_path'])
        if gamedata_path.exists():
            game_files = list(gamedata_path.glob('Game_*.txt'))
            for game_file in game_files:
                game_num = game_file.stem.split('_')[1]
                self.available_games.append(game_num)
    
    def show_setup_screen(self):
        """Show setup screen"""
        self.clear_layout(self.main_layout)
        self.current_state = 'setup'
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignCenter)
        
        title = QLabel("Start Exhibition")
        title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 30px;")
        layout.addWidget(title, alignment=Qt.AlignCenter)
        
        # Match type selection
        type_label = QLabel("Match Type:")
        type_label.setStyleSheet("font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(type_label)
        
        type_layout = QHBoxLayout()
        self.match_type_group = QButtonGroup()
        
        v1_radio = QRadioButton("1v1")
        v1_radio.setChecked(True)
        self.match_type_group.addButton(v1_radio, 0)
        type_layout.addWidget(v1_radio)
        
        v2_radio = QRadioButton("2v2")
        v2_radio.setEnabled(False)
        self.match_type_group.addButton(v2_radio, 1)
        type_layout.addWidget(v2_radio)
        
        ffa_radio = QRadioButton("4-Player FFA")
        self.match_type_group.addButton(ffa_radio, 2)
        type_layout.addWidget(ffa_radio)
        
        layout.addLayout(type_layout)
        
        # Advanced player selection
        self.advanced_check = QCheckBox("Advanced: Select Player Pool")
        self.advanced_check.toggled.connect(self.toggle_advanced_selection)
        layout.addWidget(self.advanced_check)
        
        self.player_select_widget = QWidget()
        player_layout = QGridLayout(self.player_select_widget)
        self.player_checkboxes = {}
        
        for i, player in enumerate(self.available_players):
            cb = QCheckBox(player)
            cb.setChecked(True)
            player_layout.addWidget(cb, i // 2, i % 2)
            self.player_checkboxes[player] = cb
        
        self.player_select_widget.setVisible(False)
        layout.addWidget(self.player_select_widget)
        
        # Start button
        start_btn = QPushButton("Start Exhibition")
        start_btn.setStyleSheet("font-size: 14px; padding: 10px 30px; margin-top: 30px;")
        start_btn.clicked.connect(self.start_first_match)
        layout.addWidget(start_btn, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
    
    def toggle_advanced_selection(self, checked):
        """Toggle advanced player selection"""
        self.player_select_widget.setVisible(checked)
    
    def start_first_match(self):
        """Start first match"""
        selected_id = self.match_type_group.checkedId()
        if selected_id == 0:
            self.match_type = '1v1'
            required = 2
        elif selected_id == 1:
            self.match_type = '2v2'
            required = 4
        else:
            self.match_type = '4player'
            required = 4
        
        if self.advanced_check.isChecked():
            self.selected_players = [p for p, cb in self.player_checkboxes.items() if cb.isChecked()]
        else:
            self.selected_players = self.available_players.copy()
        
        if len(self.selected_players) < required:
            QMessageBox.critical(self, "Error", f"Need at least {required} players for {self.match_type}!")
            return
        
        self.setup_next_match()
    
    def setup_next_match(self):
        """Setup next match with smart matchmaking or from playlist"""
        # Check if using playlist mode
        if self.use_playlist_mode and self.playlist_manager:
            match_data = self.playlist_manager.get_current_match()
            
            if match_data:
                self.current_game_num = match_data['game_num']
                self.current_match_players = match_data['players']
                self.match_type = match_data['match_type']
                self.load_game_data(match_data['game_num'])
                self.show_prematch_screen()
                return
            else:
                # Playlist exhausted
                QMessageBox.information(self, "Playlist Complete",
                                      "All matches in the playlist have been played.")
                self.end_exhibition()
                return
        
        # Random matchmaking mode (original behavior)
        attempts = 0
        max_attempts = 5
        
        while attempts < max_attempts:
            game_num = random.choice(self.available_games)
            
            if self.match_type == '1v1':
                player_count = 2
            else:
                player_count = 4
            
            players_with_game = self.get_players_with_game(game_num)
            
            if len(players_with_game) < player_count:
                attempts += 1
                continue
            
            valid_combo = self.find_valid_player_combo(game_num, players_with_game, player_count)
            
            if valid_combo:
                self.current_game_num = game_num
                self.current_match_players = valid_combo
                self.load_game_data(game_num)
                self.show_prematch_screen()
                return
            
            attempts += 1
        
        QMessageBox.information(self, "Match History Reset",
                              "All possible matchups exhausted. Resetting match history.")
        self.match_history = {}
        self.save_match_history()
        self.setup_next_match()
    
    def get_players_with_game(self, game_num):
        """Get players who have videos for this game"""
        players_with_game = []
        players_path = Path(self.settings['players_path'])
        
        for player in self.selected_players:
            player_folder = players_path / player
            video_files = list(player_folder.glob(f'{game_num}.*'))
            if video_files:
                players_with_game.append(player)
        
        return players_with_game
    
    def find_valid_player_combo(self, game_num, available_players, count):
        """Find valid player combination"""
        if game_num not in self.match_history:
            self.match_history[game_num] = []
        
        for _ in range(20):
            combo = random.sample(available_players, count)
            combo_sorted = tuple(sorted(combo))
            
            if combo_sorted not in self.match_history[game_num]:
                self.match_history[game_num].append(combo_sorted)
                self.save_match_history()
                return combo
        
        return None
    
    def load_game_data(self, game_num):
        """Load game data from timeline file"""
        gamedata_path = Path(self.settings['gamedata_path'])
        game_file = gamedata_path / f'Game_{game_num}.txt'
        
        self.current_game_name = "Unknown Game"
        self.current_challenge = "Complete the challenge!"
        self.current_challenge_type = "Race"  # Default to Race
        self.player_finish_times = {}
        self.player_scores = {}  # Store scores for Score-type challenges
        self.player_places = {}  # Store places for Distance-type challenges
        self.player_dnf = {}
        
        try:
            with open(game_file, 'r') as f:
                lines = f.readlines()
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                if line.startswith('GAME_NAME:'):
                    self.current_game_name = line.split(':', 1)[1].strip()
                elif line.startswith('CHALLENGE:'):
                    self.current_challenge = line.split(':', 1)[1].strip()
                elif line.startswith('CHALLENGE_TYPE:'):
                    challenge_type = line.split(':', 1)[1].strip()
                    self.current_challenge_type = challenge_type if challenge_type in ['Race', 'Score', 'Distance'] else 'Race'
                elif ' - ' in line:
                    # Parse player line: "Cyan - Time: 00:09:17:17 Score: 415,000" or "Cyan - Time: 00:09:17:17 Place: 3"
                    parts = line.split(' - ', 1)
                    player_name = parts[0].strip()
                    data = parts[1].strip()
                    
                    # Check for DNF
                    if 'DNF' in data:
                        self.player_dnf[player_name] = True
                        # Try to extract time after DNF
                        time_parts = data.split('Time:')
                        if len(time_parts) > 1:
                            time_str = time_parts[1].split('Score:')[0].split('Place:')[0].strip()
                            time_seconds = self.parse_timeline_time(time_str)
                            if time_seconds is not None:
                                self.player_finish_times[player_name] = time_seconds
                    else:
                        self.player_dnf[player_name] = False
                        
                        # Parse Time
                        if 'Time:' in data:
                            time_parts = data.split('Time:')[1].split('Score:')[0].split('Place:')[0]
                            time_str = time_parts.strip()
                        else:
                            # Old format compatibility: just time
                            time_str = data.split('Score:')[0].split('Place:')[0].strip()
                        
                        time_seconds = self.parse_timeline_time(time_str)
                        if time_seconds is not None:
                            self.player_finish_times[player_name] = time_seconds
                        
                        # Parse Score if present
                        if 'Score:' in data:
                            score_str = data.split('Score:')[1].split('Place:')[0].strip()
                            # Remove commas and convert to int
                            try:
                                score = int(score_str.replace(',', ''))
                                self.player_scores[player_name] = score
                            except:
                                pass
                        
                        # Parse Place if present
                        if 'Place:' in data:
                            place_str = data.split('Place:')[1].strip()
                            try:
                                place = int(place_str)
                                self.player_places[player_name] = place
                            except:
                                pass
        
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not load game data: {str(e)}")
    
    def parse_timeline_time(self, time_str):
        """Parse timeline time format"""
        try:
            parts = time_str.split(':')
            if len(parts) == 4:
                hours = int(parts[0])
                minutes = int(parts[1])
                seconds = int(parts[2])
                milliseconds = int(parts[3])
                total_seconds = hours * 3600 + minutes * 60 + seconds + milliseconds / 100.0
                return total_seconds
            return None
        except:
            return None
    
    def show_prematch_screen(self):
        """Show prematch screen"""
        # Cleanup any leftover border widgets from previous match
        self.cleanup_border_widgets()
        
        self.clear_layout(self.main_layout)
        self.current_state = 'prematch'
        
        # Enable start match in controls
        self.controls_menu.setEnabled(True)
        self.start_match_action.setEnabled(True)
        self.pause_match_action.setEnabled(False)
        self.resume_match_action.setEnabled(False)
        self.end_match_action.setEnabled(False)
        
        # Container with gradient background
        container = QWidget()
        container.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                      stop:0.09 rgba(158, 247, 114, 0.3),
                                      stop:0.30 rgba(109, 237, 237, 0.3),
                                      stop:0.67 rgba(238, 238, 136, 0.3),
                                      stop:0.91 rgba(236, 127, 127, 0.3));
        """)
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignCenter)
        
        # Game label - simple styling, no individual gradient
        game_label = QLabel(self.current_game_name)
        
        # Build stylesheet with custom font if available
        # FONT SIZE IS HERE: Change "72px" to adjust size
        font_family = f"font-family: '{self.custom_font_family}';" if self.custom_font_family else ""
        game_label.setStyleSheet(f"""
            {font_family}
            font-size: 72px;
            font-weight: bold;
            color: white;
            padding: 20px;
            margin-bottom: 20px;
            background-color: transparent;
        """)
        layout.addWidget(game_label, alignment=Qt.AlignCenter)
        
        # Challenge label - NOW CENTERED with transparent background and general font
        challenge_label = QLabel(self.current_challenge)
        font_family_challenge = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
        challenge_label.setStyleSheet(f"""
            {font_family_challenge}
            font-size: 50px; 
            color: #FFFFFF; 
            margin-bottom: 30px; 
            padding: 15px;
            background-color: transparent;
        """)
        challenge_label.setWordWrap(True)
        challenge_label.setMaximumWidth(1600)
        challenge_label.setMinimumHeight(80)
        challenge_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(challenge_label, alignment=Qt.AlignCenter)
        
        # Show matchup with PNG images from PlayerMatchScreen
        matchup_widget = QWidget()
        matchup_widget.setStyleSheet("background-color: transparent;")
        matchup_layout = QHBoxLayout(matchup_widget)
        matchup_layout.setAlignment(Qt.AlignCenter)
        matchup_layout.setSpacing(20)
        matchup_layout.setContentsMargins(20, 20, 20, 20)  # Add margins for breathing room
        
        base_path = Path(self.settings['gamedata_path']).parent if self.settings.get('gamedata_path') else None
        matchscreen_folder = base_path / "PlayerMatchScreen" if base_path else None
        
        for idx, player in enumerate(self.current_match_players):
            # Try to load PNG from PlayerMatchScreen
            nameplate_loaded = False
            if matchscreen_folder and matchscreen_folder.exists():
                nameplate_file = matchscreen_folder / f"{player}.png"
                if nameplate_file.exists():
                    nameplate_label = QLabel()
                    pixmap = QPixmap(str(nameplate_file))
                    if not pixmap.isNull():
                        # SIZE: Change 140 to adjust player image height on pre-match screen
                        scaled_pixmap = pixmap.scaledToHeight(140, Qt.SmoothTransformation)
                        nameplate_label.setPixmap(scaled_pixmap)
                        nameplate_label.setStyleSheet("background-color: transparent;")
                        nameplate_label.setMinimumSize(scaled_pixmap.size())  # Ensure minimum size
                        matchup_layout.addWidget(nameplate_label)
                        nameplate_loaded = True
            
            # Fallback to text if PNG not found
            if not nameplate_loaded:
                player_label = QLabel(player)
                font_family_player = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
                player_label.setStyleSheet(f"""
                    {font_family_player}
                    font-size: 28px; 
                    font-weight: bold; 
                    color: #FFFFFF;
                    background-color: transparent;
                """)
                matchup_layout.addWidget(player_label)
            
            # Add "vs" between players (but not after the last one)
            if idx < len(self.current_match_players) - 1:
                vs_label = QLabel("vs")
                font_family_vs = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
                vs_label.setStyleSheet(f"""
                    {font_family_vs}
                    font-size: 24px;
                    color: #FFFFFF;
                    background-color: transparent;
                    margin: 0 10px;
                """)
                matchup_layout.addWidget(vs_label)
        
        # Add stretch to center the matchup properly
        matchup_layout.addStretch()
        matchup_layout.insertStretch(0)
        
        layout.addWidget(matchup_widget, alignment=Qt.AlignCenter)
        
        if self.settings['auto_countdown']:
            self.countdown_label = QLabel("")
            self.countdown_label.setStyleSheet("font-size: 48px; font-weight: bold; margin-top: 40px; color: white; background-color: transparent;")
            layout.addWidget(self.countdown_label, alignment=Qt.AlignCenter)
            self.start_countdown()
        else:
            start_btn = QPushButton("Start Match")
            start_btn.setStyleSheet("""
                font-size: 20px; 
                padding: 15px 40px; 
                margin-top: 40px;
                background-color: transparent;
                color: white;
                border: 3px solid #4CAF50;
                border-radius: 15px;
                font-weight: bold;
            """)
            start_btn.clicked.connect(self.start_match)
            layout.addWidget(start_btn, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
    
    def get_player_color(self, player_name):
        """Get color for player"""
        colors = {
            'cyan': '#00FFFF',
            'grey': '#808080',
            'gray': '#808080',
            'canary': '#FFFF99',
            'lavender': '#E6E6FA',
            'rose': '#FF007F',
            'crimson': '#DC143C',
            'coral': '#FF7F50',
            'sage': '#9DC183'
        }
        return colors.get(player_name.lower(), '#FFFFFF')
    
    def start_countdown(self):
        """Start countdown"""
        self.countdown_value = self.settings['countdown_duration']
        self.countdown_timer = QTimer()
        self.countdown_timer.timeout.connect(self.countdown_tick)
        self.countdown_timer.start(1000)
        self.countdown_tick()
    
    def countdown_tick(self):
        """Countdown tick"""
        if self.countdown_value > 0:
            self.countdown_label.setText(str(self.countdown_value))
            self.countdown_value -= 1
        else:
            self.countdown_label.setText("GO!")
            self.countdown_label.setStyleSheet("font-size: 48px; font-weight: bold; color: #4CAF50;")
            self.countdown_timer.stop()
            QTimer.singleShot(500, self.start_match)
    
    def start_match(self):
        """Start match"""
        self.load_match_videos()
        self.show_playback_screen()
        self.finished_players = []
        QTimer.singleShot(500, self.start_playback)
    
    def start_match_from_menu(self):
        """Start match from menu"""
        if self.current_state == 'prematch':
            self.start_match()
    
    def load_match_videos(self):
        """Load match videos"""
        self.cleanup_videos()
        time.sleep(0.5)
        
        # Reset audio to player 1 for new match
        self.active_audio_idx = 0
        
        players_path = Path(self.settings['players_path'])
        
        for player in self.current_match_players:
            player_folder = players_path / player
            video_files = list(player_folder.glob(f'{self.current_game_num}.*'))
            
            if video_files:
                video_path = str(video_files[0])
                media_player = self.vlc_instance.media_player_new()
                media = self.vlc_instance.media_new(video_path)
                media_player.set_media(media)
                
                if len(self.media_players) == 0:
                    media_player.audio_set_volume(100)
                    self.fps = 30  # Default FPS
                else:
                    media_player.audio_set_volume(0)
                
                self.media_players.append(media_player)
            else:
                self.media_players.append(None)
        
        self.current_time = 0
    
    def show_playback_screen(self):
        """Show playback screen"""
        self.clear_layout(self.main_layout)
        self.current_state = 'playing'
        
        # Update controls menu
        self.controls_menu.setEnabled(True)
        self.start_match_action.setEnabled(False)
        self.pause_match_action.setEnabled(True)
        self.resume_match_action.setEnabled(False)
        self.end_match_action.setEnabled(True)
        
        # Create grid layout
        num_videos = len(self.current_match_players)
        if num_videos <= 2:
            rows, cols = 1, 2
        else:
            rows, cols = 2, 2
        
        grid_widget = QWidget()
        grid_layout = QGridLayout(grid_widget)
        grid_layout.setSpacing(10)
        
        self.video_labels = []
        self.video_widgets = []
        
        for i in range(num_videos):
            # Container frame
            container = QFrame()
            container.setStyleSheet("background-color: #000000; border: 3px solid #000000;")
            container_layout = QVBoxLayout(container)
            container_layout.setContentsMargins(0, 0, 0, 0)
            container_layout.setSpacing(0)
            
            # Video widget (VLC will render here)
            video_widget = QFrame()
            video_widget.setStyleSheet("background-color: #000000;")
            container_layout.addWidget(video_widget)
            
            # DNF label (hidden initially)
            dnf_label = QLabel("DNF")
            dnf_label.setStyleSheet("font-size: 48px; font-weight: bold; color: #FF0000; background-color: transparent;")
            dnf_label.setAlignment(Qt.AlignCenter)
            dnf_label.setVisible(False)
            
            # Store references (nameplate will be added later)
            self.video_labels.append({
                'container': container,
                'name_label': None,  # Will be set after positioning
                'video_widget': video_widget,
                'dnf_label': dnf_label,
                'frozen': False,
                'dnf_shown': False
            })
            self.video_widgets.append(video_widget)
            
            grid_layout.addWidget(container, i // cols, i % cols)
        
        # Set grid stretch
        for i in range(rows):
            grid_layout.setRowStretch(i, 1)
        for i in range(cols):
            grid_layout.setColumnStretch(i, 1)
        
        self.main_layout.addWidget(grid_widget)
        
        # Now create floating nameplates positioned over each container
        QTimer.singleShot(50, self.create_nameplates)
        
        # Wait for widgets to be shown, then embed VLC
        QTimer.singleShot(100, self.embed_vlc_players)
    
    def create_nameplates(self):
        """Create floating nameplate overlays positioned over video containers"""
        audio_indicator = "🔊" if self.active_audio_idx == 0 else "🔇"
        
        for i, label_dict in enumerate(self.video_labels):
            container = label_dict['container']
            
            # Create nameplate widget as child of container (floats on top)
            nameplate_widget = QWidget(container)
            nameplate_widget.setStyleSheet("background-color: transparent;")
            nameplate_widget.setAttribute(Qt.WA_TranslucentBackground, True)
            
            nameplate_layout = QHBoxLayout(nameplate_widget)
            nameplate_layout.setContentsMargins(10, 5, 10, 5)
            nameplate_layout.addStretch()
            
            audio_indicator = "🔊" if i == self.active_audio_idx else "🔇"
            
            # Try to load PNG nameplate
            nameplate_loaded = False
            if self.settings.get('gamedata_path'):
                base_path = Path(self.settings['gamedata_path']).parent
                nameplate_folder = base_path / "PlayerNameplates"
                nameplate_file = nameplate_folder / f"{self.current_match_players[i]}.png"
                
                if nameplate_file.exists():
                    # Audio indicator
                    audio_label = QLabel(audio_indicator)
                    audio_label.setStyleSheet("font-size: 24px; background-color: transparent;")
                    nameplate_layout.addWidget(audio_label)
                    
                    # PNG nameplate
                    name_label = QLabel()
                    pixmap = QPixmap(str(nameplate_file))
                    if not pixmap.isNull():
                        scaled_pixmap = pixmap.scaledToHeight(100, Qt.SmoothTransformation)
                        name_label.setPixmap(scaled_pixmap)
                        name_label.setStyleSheet("background-color: transparent;")
                        nameplate_loaded = True
                        name_label.audio_label = audio_label
            
            # Fallback to text
            if not nameplate_loaded:
                name_label = QLabel(f"{audio_indicator} {self.current_match_players[i]}")
                name_label.setStyleSheet(f"color: {self.get_player_color(self.current_match_players[i])}; font-size: 18px; font-weight: bold; background-color: rgba(0,0,0,128); padding: 5px;")
            
            name_label.mousePressEvent = lambda e, idx=i: self.manual_switch_audio(idx)
            name_label.setCursor(Qt.PointingHandCursor)
            nameplate_layout.addWidget(name_label)
            nameplate_layout.addStretch()
            
            # Position at top center of container
            nameplate_widget.setGeometry(0, 0, container.width(), 110)
            nameplate_widget.show()
            nameplate_widget.raise_()
            
            # Store reference
            label_dict['name_label'] = name_label
    
    def embed_vlc_players(self):
        """Embed VLC players in video widgets"""
        for i, (player, widget) in enumerate(zip(self.media_players, self.video_widgets)):
            if player is None:
                continue
            
            win_id = int(widget.winId())
            
            if os.name == 'nt':
                player.set_hwnd(win_id)
            elif os.name == 'darwin':
                player.set_nsobject(win_id)
            else:
                player.set_xwindow(win_id)
    
    def start_playback(self):
        """Start playback"""
        self.is_playing = True
        self.stop_flag = False
        
        # Initialize auto-switch timer
        if self.settings['auto_audio_switch']:
            self.next_auto_switch_delay = random.randint(
                self.settings['auto_audio_min'],
                self.settings['auto_audio_max']
            )
            self.last_audio_switch_time = time.time()
        
        # Start all VLC players
        for player in self.media_players:
            if player:
                player.play()
        
        # Start monitoring thread
        self.playback_thread = threading.Thread(target=self.playback_loop, daemon=True)
        self.playback_thread.start()
    
    def playback_loop(self):
        """Monitor playback"""
        match_ended = False
        while self.is_playing and not self.stop_flag:
            time.sleep(0.1)
            
            if self.media_players and self.media_players[0]:
                self.current_time = self.media_players[0].get_time() / 1000.0
            
            if not match_ended:
                self.check_player_status(self.current_time)
                self.check_auto_audio_switch(self.current_time)
                self.update_audio_priority(self.current_time)
                
                if self.check_match_end():
                    delay_ms = int(self.settings['post_finish_delay'] * 1000)
                    self.signals.start_transition.emit(delay_ms)
                    match_ended = True
                    # Don't break - keep loop running so videos stay visible
    
    def check_player_status(self, current_time):
        """Check player status"""
        for i, player in enumerate(self.current_match_players):
            if player in self.finished_players:
                continue
            
            player_lower = player.lower()
            finish_time = None
            is_dnf = False
            
            for p_name, f_time in self.player_finish_times.items():
                if p_name.lower() == player_lower:
                    finish_time = f_time
                    is_dnf = self.player_dnf.get(p_name, False)
                    break
            
            if finish_time and current_time >= finish_time:
                self.finished_players.append(player)
                self.video_labels[i]['frozen'] = True
                
                if self.media_players[i]:
                    self.media_players[i].set_pause(1)
                
                if is_dnf:
                    self.signals.show_dnf.emit(i)
                else:
                    placement = len([p for p in self.finished_players 
                                   if not self.is_player_dnf(p)])
                    self.signals.apply_border.emit(i, placement)
    
    def is_player_dnf(self, player):
        """Check if player is DNF"""
        player_lower = player.lower()
        for p_name, is_dnf in self.player_dnf.items():
            if p_name.lower() == player_lower:
                return is_dnf
        return False
    
    def show_dnf_overlay(self, player_idx):
        """Show DNF overlay"""
        if not self.video_labels[player_idx]['dnf_shown']:
            # Position DNF label over video
            dnf_label = self.video_labels[player_idx]['dnf_label']
            video_widget = self.video_labels[player_idx]['video_widget']
            dnf_label.setParent(video_widget)
            dnf_label.setGeometry(video_widget.rect())
            dnf_label.setVisible(True)
            self.video_labels[player_idx]['dnf_shown'] = True
    
    def apply_placement_border(self, player_idx, placement):
        """Apply winner overlay after a delay to ensure VLC has stopped rendering"""
        # Only show winner overlay for 1st place
        if placement != 1:
            return
        
        # Delay to ensure VLC has fully stopped rendering after pause
        QTimer.singleShot(200, lambda: self.show_winner_overlay(player_idx))
    
    def show_winner_overlay(self, player_idx):
        """Display the winner overlay using PNGSequenceWidget with looping"""
        # Get path to WinnerOverlay folder
        if self.settings.get('gamedata_path'):
            base_path = Path(self.settings['gamedata_path']).parent
        elif self.settings.get('players_path'):
            base_path = Path(self.settings['players_path']).parent
        else:
            return
        
        winner_folder = base_path / 'WinnerOverlay'
        if not winner_folder.exists():
            print(f"WinnerOverlay folder not found: {winner_folder}")
            return
        
        # Use the exact same class as transition, but with loop=True
        winner_widget = PNGSequenceWidget(str(winner_folder), self.central_widget, loop=True)
        
        # Enable transparency (set after creation like transition widget)
        winner_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        
        # Cover entire central widget like transition does
        winner_widget.setGeometry(self.central_widget.rect())
        
        winner_widget.show()
        winner_widget.raise_()
        
        # Store reference for cleanup (reuse border_widget key)
        self.video_labels[player_idx]['border_widget'] = winner_widget
    
    def manual_switch_audio(self, player_idx):
        """Manually switch audio"""
        if self.current_state == 'playing' and player_idx < len(self.media_players):
            self.active_audio_idx = player_idx
            self.switch_audio_to_player(player_idx)
            self.update_audio_indicators()
            self.last_audio_switch_time = time.time()
            if self.settings['auto_audio_switch']:
                self.next_auto_switch_delay = random.randint(
                    self.settings['auto_audio_min'],
                    self.settings['auto_audio_max']
                )
    
    def switch_audio_to_player(self, player_idx):
        """Switch audio to player"""
        for i, player in enumerate(self.media_players):
            if player:
                if i == player_idx:
                    player.audio_set_volume(100)
                else:
                    player.audio_set_volume(0)
    
    def update_audio_indicators(self):
        """Update audio indicators"""
        for i, label_dict in enumerate(self.video_labels):
            audio_indicator = "🔊" if i == self.active_audio_idx else "🔇"
            
            # Check if using PNG nameplate (has pixmap) or text
            if label_dict['name_label'].pixmap() is not None:
                # Using PNG nameplate - update the separate audio indicator label
                if hasattr(label_dict['name_label'], 'audio_label'):
                    label_dict['name_label'].audio_label.setText(audio_indicator)
            else:
                # Using text label - update text
                player_color = self.get_player_color(self.current_match_players[i])
                label_dict['name_label'].setText(f"{audio_indicator} {self.current_match_players[i]}")
                label_dict['name_label'].setStyleSheet(f"color: {player_color}; font-size: 18px; font-weight: bold;")
    
    def check_auto_audio_switch(self, current_time):
        """Check auto audio switching"""
        if not self.settings['auto_audio_switch']:
            return
        
        # Check if someone is close to finishing (priority)
        for i, player in enumerate(self.current_match_players):
            if player in self.finished_players:
                continue
            player_lower = player.lower()
            for p_name, f_time in self.player_finish_times.items():
                if p_name.lower() == player_lower:
                    time_to_finish = f_time - current_time
                    if 0 <= time_to_finish <= 5:
                        return
                    break
        
        # Check if time to switch
        time_since_switch = time.time() - self.last_audio_switch_time
        if time_since_switch >= self.next_auto_switch_delay:
            next_idx = (self.active_audio_idx + 1) % len(self.current_match_players)
            attempts = 0
            while self.current_match_players[next_idx] in self.finished_players and attempts < len(self.current_match_players):
                next_idx = (next_idx + 1) % len(self.current_match_players)
                attempts += 1
            
            if self.current_match_players[next_idx] not in self.finished_players:
                self.active_audio_idx = next_idx
                self.switch_audio_to_player(next_idx)
                self.signals.update_audio.emit()
                self.last_audio_switch_time = time.time()
                self.next_auto_switch_delay = random.randint(
                    self.settings['auto_audio_min'],
                    self.settings['auto_audio_max']
                )
    
    def update_audio_priority(self, current_time):
        """Update audio priority"""
        candidates = []
        
        for i, player in enumerate(self.current_match_players):
            if player in self.finished_players:
                continue
            
            player_lower = player.lower()
            for p_name, f_time in self.player_finish_times.items():
                if p_name.lower() == player_lower:
                    time_to_finish = f_time - current_time
                    if 0 <= time_to_finish <= 5:
                        candidates.append((i, time_to_finish))
                    break
        
        if candidates:
            candidates.sort(key=lambda x: x[1])
            new_audio_idx = candidates[0][0]
            
            if new_audio_idx != self.active_audio_idx:
                self.active_audio_idx = new_audio_idx
                self.switch_audio_to_player(new_audio_idx)
                self.signals.update_audio.emit()
    
    def check_match_end(self):
        """Check if match should end"""
        total_players = len(self.current_match_players)
        finished_count = len(self.finished_players)
        
        # For Score and Distance challenges, always wait for all players to reach their pause times
        if self.current_challenge_type in ['Score', 'Distance']:
            return finished_count >= total_players
        
        # For Race challenges, count successful finishes vs DNFs separately
        successful_finishes = len([p for p in self.finished_players if not self.is_player_dnf(p)])
        dnf_count = len([p for p in self.finished_players if self.is_player_dnf(p)])
        
        if self.match_type == '1v1':
            # Match ends when:
            # 1. Someone finishes successfully (they win), OR
            # 2. All players have DNF'd (everyone failed)
            if successful_finishes >= 1:
                return True
            if dnf_count >= total_players:
                return True
            return False
        elif self.match_type == '4player':
            if self.settings['ffa_wait_all']:
                # Wait for all players to finish (successfully or DNF)
                return finished_count >= total_players
            else:
                # "End at 3rd place" mode:
                # Need 3 successful finishes to determine podium, OR
                # All players have finished/DNF'd (everyone accounted for)
                if successful_finishes >= 3:
                    return True
                if finished_count >= total_players:
                    # Everyone has either finished or DNF'd
                    return True
                return False
        
        return False
    
    def start_transition(self):
        """Start PNG sequence transition"""
        # DON'T pause videos or clear screen yet - transition plays over match view
        
        # Get path to TransitionSequence folder (same location as gamedata/players)
        if self.settings.get('gamedata_path'):
            base_path = Path(self.settings['gamedata_path']).parent
        elif self.settings.get('players_path'):
            base_path = Path(self.settings['players_path']).parent
        else:
            print("No base path configured, showing results immediately")
            self.is_playing = False
            self.stop_flag = True
            for player in self.media_players:
                if player:
                    player.set_pause(1)
            self.cleanup_border_widgets()
            self.clear_layout(self.main_layout)
            self.show_results_screen()
            return
        
        transition_folder = base_path / "TransitionSequence"
        
        if not transition_folder.exists():
            print(f"TransitionSequence folder not found at {transition_folder}, showing results immediately")
            self.is_playing = False
            self.stop_flag = True
            for player in self.media_players:
                if player:
                    player.set_pause(1)
            self.cleanup_border_widgets()
            self.clear_layout(self.main_layout)
            self.show_results_screen()
            return
        
        print(f"Playing PNG sequence from: {transition_folder}")
        
        # Create PNG sequence as child of central widget (in-window overlay)
        self.transition_widget = PNGSequenceWidget(str(transition_folder), self.central_widget)
        
        # Enable transparency
        self.transition_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        
        # Cover the entire central widget
        self.transition_widget.setGeometry(self.central_widget.rect())
        
        self.transition_widget.finished.connect(self.cleanup_transition)
        self.transition_widget.show()
        self.transition_widget.raise_()  # Ensure it's on top of other widgets
        
        # Schedule switch from match view to results screen at configured midpoint
        midpoint_ms = int(self.settings.get('transition_midpoint', 1.1) * 1000)
        QTimer.singleShot(midpoint_ms, self.switch_to_results_behind_transition)
    
    def switch_to_results_behind_transition(self):
        """Switch from match screen to results screen (behind transition)"""
        # Stop playback and clear videos now
        self.is_playing = False
        self.stop_flag = True
        
        # Pause all videos
        for player in self.media_players:
            if player:
                player.set_pause(1)
        
        # Cleanup border widgets before clearing layout
        self.cleanup_border_widgets()
        
        # NOW clear the match screen and show results
        self.clear_layout(self.main_layout)
        self.show_results_screen()
        
        # Re-raise transition widget to stay on top of new content
        if hasattr(self, 'transition_widget') and self.transition_widget:
            self.transition_widget.raise_()
    
    def cleanup_border_widgets(self):
        """Cleanup any active border overlay widgets"""
        for label_dict in self.video_labels:
            if 'border_widget' in label_dict and label_dict['border_widget']:
                try:
                    label_dict['border_widget'].stop()
                    label_dict['border_widget'].deleteLater()
                    label_dict['border_widget'] = None
                except:
                    pass
    
    def cleanup_transition(self):
        """Cleanup transition - called when animation completes"""
        if hasattr(self, 'transition_widget'):
            self.transition_widget.deleteLater()
            delattr(self, 'transition_widget')
    
    def pause_match(self):
        """Pause match"""
        if self.current_state == 'playing' and self.is_playing:
            self.is_playing = False
            for player in self.media_players:
                if player:
                    try:
                        player.pause()
                    except:
                        pass
            self.pause_match_action.setEnabled(False)
            self.resume_match_action.setEnabled(True)
    
    def resume_match(self):
        """Resume match"""
        if self.current_state == 'playing' and not self.is_playing:
            self.is_playing = True
            for player in self.media_players:
                if player:
                    player.play()
            self.pause_match_action.setEnabled(True)
            self.resume_match_action.setEnabled(False)
            if not self.playback_thread or not self.playback_thread.is_alive():
                self.playback_thread = threading.Thread(target=self.playback_loop, daemon=True)
                self.playback_thread.start()
    
    def end_match_no_winner(self):
        """End match with no winner - trigger transition"""
        if self.current_state == 'playing':
            self.is_playing = False
            self.stop_flag = True
            
            if self.playback_thread and self.playback_thread.is_alive():
                self.playback_thread.join(timeout=0.5)
            
            for player in self.media_players:
                if player:
                    try:
                        player.audio_set_volume(0)
                        player.set_pause(1)
                    except:
                        pass
            
            # Use transition to no-winner screen
            self.start_transition_to_no_winner()
    
    def start_transition_to_no_winner(self):
        """Start transition from match to no-winner screen"""
        if self.settings.get('gamedata_path'):
            base_path = Path(self.settings['gamedata_path']).parent
        elif self.settings.get('players_path'):
            base_path = Path(self.settings['players_path']).parent
        else:
            self.clear_layout(self.main_layout)
            self.show_no_winner_results()
            return
        
        transition_folder = base_path / "TransitionSequence"
        
        if not transition_folder.exists():
            self.clear_layout(self.main_layout)
            self.show_no_winner_results()
            return
        
        print(f"Playing transition to no-winner screen")
        
        self.transition_widget = PNGSequenceWidget(str(transition_folder), None)
        self.transition_widget.setWindowFlags(
            Qt.Window | 
            Qt.FramelessWindowHint | 
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.transition_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        self.transition_widget.setGeometry(self.geometry())
        self.transition_widget.finished.connect(self.cleanup_transition_to_no_winner)
        self.transition_widget.show()
        
        # Switch to no-winner screen at midpoint
        midpoint_ms = int(self.settings.get('transition_midpoint', 1.1) * 1000)
        QTimer.singleShot(midpoint_ms, self.switch_to_no_winner_behind_transition)
    
    def switch_to_no_winner_behind_transition(self):
        """Switch to no-winner screen behind transition"""
        self.clear_layout(self.main_layout)
        self.show_no_winner_results()
    
    def cleanup_transition_to_no_winner(self):
        """Cleanup transition to no-winner"""
        if hasattr(self, 'transition_widget'):
            self.transition_widget.deleteLater()
            delattr(self, 'transition_widget')
    
    def show_no_winner_results(self):
        """Show no winner results"""
        self.clear_layout(self.main_layout)
        self.current_state = 'results'
        self.controls_menu.setEnabled(False)
        
        # Container with gradient background matching pre-match style
        container = QWidget()
        container.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                      stop:0.09 rgba(158, 247, 114, 0.3),
                                      stop:0.30 rgba(109, 237, 237, 0.3),
                                      stop:0.67 rgba(238, 238, 136, 0.3),
                                      stop:0.91 rgba(236, 127, 127, 0.3));
        """)
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignCenter)
        
        # Title with general font
        title = QLabel("Match Ended")
        font_family = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
        title.setStyleSheet(f"""
            {font_family}
            font-size: 32px; 
            font-weight: bold; 
            color: #FF9800; 
            margin-bottom: 20px;
            background-color: transparent;
        """)
        layout.addWidget(title, alignment=Qt.AlignCenter)
        
        # Game label with game title font (keep PowerLord for game names)
        game_label = QLabel(self.current_game_name)
        font_family_game = f"font-family: '{self.custom_font_family}';" if self.custom_font_family else ""
        game_label.setStyleSheet(f"""
            {font_family_game}
            font-size: 20px; 
            color: #CCCCCC; 
            margin-bottom: 20px;
            background-color: transparent;
        """)
        layout.addWidget(game_label, alignment=Qt.AlignCenter)
        
        # No winner message with general font
        no_winner = QLabel("No Winner")
        no_winner.setStyleSheet(f"""
            {font_family}
            font-size: 24px; 
            font-weight: bold; 
            color: #FF0000; 
            margin-bottom: 30px;
            background-color: transparent;
        """)
        layout.addWidget(no_winner, alignment=Qt.AlignCenter)
        
        # Ended early message with general font
        ended_label = QLabel("Match was ended early")
        ended_label.setStyleSheet(f"""
            {font_family}
            font-size: 14px; 
            color: #AAAAAA; 
            margin-bottom: 30px;
            background-color: transparent;
        """)
        layout.addWidget(ended_label, alignment=Qt.AlignCenter)
        
        # Next Round button matching other screens
        next_btn = QPushButton("Next Round")
        next_btn.setStyleSheet("""
            font-size: 20px; 
            padding: 15px 40px; 
            margin-top: 40px;
            background-color: rgba(76, 175, 80, 0.8);
            color: white;
            border: 3px solid #4CAF50;
            border-radius: 15px;
            font-weight: bold;
        """)
        next_btn.clicked.connect(self.next_round)
        layout.addWidget(next_btn, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
    
    def show_results_screen(self):
        """Show results screen"""
        self.controls_menu.setEnabled(False)
        
        # Cleanup any leftover border widgets (safety net)
        self.cleanup_border_widgets()
        
        # Layout already cleared by caller
        self.current_state = 'results'
        
        # Container with gradient background
        container = QWidget()
        container.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                      stop:0.09 rgba(158, 247, 114, 0.3),
                                      stop:0.30 rgba(109, 237, 237, 0.3),
                                      stop:0.67 rgba(238, 238, 136, 0.3),
                                      stop:0.91 rgba(236, 127, 127, 0.3));
        """)
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignCenter)
        
        # Match Results title with general font
        title = QLabel("Match Results")
        font_family = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
        title.setStyleSheet(f"""
            {font_family}
            font-size: 32px; 
            font-weight: bold; 
            color: #FFD700; 
            margin-bottom: 30px;
            background-color: transparent;
        """)
        layout.addWidget(title, alignment=Qt.AlignCenter)
        
        # Game name with game title font (keep PowerLord for game names)
        game_label = QLabel(self.current_game_name)
        font_family_game = f"font-family: '{self.custom_font_family}';" if self.custom_font_family else ""
        game_label.setStyleSheet(f"""
            {font_family_game}
            font-size: 20px; 
            color: #CCCCCC; 
            margin-bottom: 30px;
            background-color: transparent;
        """)
        layout.addWidget(game_label, alignment=Qt.AlignCenter)
        
        rankings = self.calculate_rankings()
        
        all_dnf = all(self.is_player_dnf(player) for player in rankings)
        
        if all_dnf and len(rankings) > 1:
            no_winner = QLabel("No Winners")
            no_winner.setStyleSheet(f"""
                {font_family}
                font-size: 24px; 
                font-weight: bold; 
                color: #FF0000; 
                margin-bottom: 20px;
                background-color: transparent;
            """)
            layout.addWidget(no_winner, alignment=Qt.AlignCenter)
        
        medals = ['🥇', '🥈', '🥉']
        
        base_path = Path(self.settings['gamedata_path']).parent if self.settings.get('gamedata_path') else None
        matchscreen_folder = base_path / "PlayerMatchScreen" if base_path else None
        
        for idx, player in enumerate(rankings):
            rank_widget = QWidget()
            rank_widget.setStyleSheet("background-color: transparent;")
            rank_layout = QHBoxLayout(rank_widget)
            rank_layout.setContentsMargins(10, 10, 10, 10)  # Increased margins for larger images
            rank_layout.setSpacing(15)  # Add spacing between elements
            
            is_dnf = self.is_player_dnf(player)
            player_color = self.get_player_color(player)
            
            if not is_dnf and idx < 3:
                rank_text = f"{medals[idx]} {self.get_ordinal(idx + 1)}"
            else:
                rank_text = f"    {self.get_ordinal(idx + 1)}" if not is_dnf else "    "
            
            rank_label = QLabel(rank_text)
            rank_label.setStyleSheet("font-size: 18px; font-weight: bold; color: white; background-color: transparent;")
            rank_label.setMinimumWidth(120)  # Fixed width for alignment
            rank_layout.addWidget(rank_label)
            
            # Try to load PNG from PlayerMatchScreen
            nameplate_loaded = False
            if matchscreen_folder and matchscreen_folder.exists():
                nameplate_file = matchscreen_folder / f"{player}.png"
                if nameplate_file.exists():
                    player_nameplate = QLabel()
                    pixmap = QPixmap(str(nameplate_file))
                    if not pixmap.isNull():
                        # SIZE: Change 140 to adjust player image height on results screen
                        scaled_pixmap = pixmap.scaledToHeight(60, Qt.SmoothTransformation)
                        player_nameplate.setPixmap(scaled_pixmap)
                        player_nameplate.setStyleSheet("background-color: transparent;")
                        player_nameplate.setMinimumSize(scaled_pixmap.size())  # Ensure minimum size
                        rank_layout.addWidget(player_nameplate)
                        nameplate_loaded = True
            
            # Fallback to text if PNG not found
            if not nameplate_loaded:
                player_label = QLabel(f"- {player}")
                player_label.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {player_color}; background-color: transparent;")
                rank_layout.addWidget(player_label)
            
            # Show score for Score challenges, place for Distance, time for Race challenges
            if self.current_challenge_type == 'Score':
                # Show score
                player_score = self.get_player_score(player)
                if player_score is not None:
                    score_text = f"Score: {player_score:,}"
                    if is_dnf:
                        score_text += " (DNF)"
                    score_label = QLabel(score_text)
                    score_label.setStyleSheet("font-size: 16px; color: #AAAAAA; background-color: transparent;")
                    rank_layout.addWidget(score_label)
            elif self.current_challenge_type == 'Distance':
                # Show place
                player_place = self.get_player_place(player)
                if player_place is not None:
                    place_text = f"Place: {player_place}"
                    if is_dnf:
                        place_text += " (DNF)"
                    place_label = QLabel(place_text)
                    place_label.setStyleSheet("font-size: 16px; color: #AAAAAA; background-color: transparent;")
                    rank_layout.addWidget(place_label)
            else:
                # Show times for Race challenges (original behavior)
                if self.settings['show_times'] or self.settings['show_time_diff']:
                    time_text = ""
                    
                    if self.settings['show_times']:
                        finish_time = self.get_player_finish_time(player)
                        if finish_time:
                            time_text = f"- {self.format_time(finish_time)}"
                            if is_dnf:
                                time_text += " (DNF)"
                    
                    if self.settings['show_time_diff'] and idx > 0 and not all_dnf:
                        first_finisher_time = self.get_player_finish_time(rankings[0])
                        current_time = self.get_player_finish_time(player)
                        if first_finisher_time and current_time and not self.is_player_dnf(rankings[0]):
                            diff = current_time - first_finisher_time
                            time_text += f" (+{diff:.2f}s)"
                    
                    if time_text:
                        time_label = QLabel(time_text)
                        time_label.setStyleSheet("font-size: 16px; color: #AAAAAA; background-color: transparent;")
                        rank_layout.addWidget(time_label)
            
            rank_layout.addStretch()
            layout.addWidget(rank_widget, alignment=Qt.AlignCenter)
        
        # Next Round button matching Start Match style
        next_btn = QPushButton("Next Round")
        next_btn.setStyleSheet("""
            font-size: 20px; 
            padding: 15px 40px; 
            margin-top: 40px;
            background-color: rgba(76, 175, 80, 0.8);
            color: white;
            border: 3px solid #4CAF50;
            border-radius: 15px;
            font-weight: bold;
        """)
        next_btn.clicked.connect(self.next_round)
        layout.addWidget(next_btn, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
        
        if self.settings['results_auto_advance']:
            QTimer.singleShot(self.settings['results_auto_duration'] * 1000, self.next_round)
    
    def calculate_rankings(self):
        """Calculate rankings - by score for Score, by place for Distance, by time for Race"""
        finishers = []
        dnfs = []
        
        for player in self.finished_players:
            if self.is_player_dnf(player):
                dnfs.append(player)
            else:
                finishers.append(player)
        
        # Sort based on challenge type
        if self.current_challenge_type == 'Score':
            # Sort by score (highest first)
            finishers.sort(key=lambda p: self.get_player_score(p) or 0, reverse=True)
            dnfs.sort(key=lambda p: self.get_player_score(p) or 0, reverse=True)
        elif self.current_challenge_type == 'Distance':
            # Sort by place (lowest first - 1st place is furthest)
            finishers.sort(key=lambda p: self.get_player_place(p) or 999)
            dnfs.sort(key=lambda p: self.get_player_place(p) or 999)
        else:
            # Sort by time (lowest first) for Race challenges
            finishers.sort(key=lambda p: self.get_player_finish_time(p))
            dnfs.sort(key=lambda p: self.get_player_finish_time(p))
        
        return finishers + dnfs
    
    def get_player_score(self, player):
        """Get player score"""
        player_lower = player.lower()
        for p_name, score in self.player_scores.items():
            if p_name.lower() == player_lower:
                return score
        return None
    
    def get_player_place(self, player):
        """Get player place"""
        player_lower = player.lower()
        for p_name, place in self.player_places.items():
            if p_name.lower() == player_lower:
                return place
        return None
    
    def get_player_finish_time(self, player):
        """Get player finish time"""
        player_lower = player.lower()
        for p_name, f_time in self.player_finish_times.items():
            if p_name.lower() == player_lower:
                return f_time
        return None
    
    def get_ordinal(self, n):
        """Get ordinal string"""
        suffix = ['th', 'st', 'nd', 'rd', 'th'][min(n % 10, 4)]
        if 11 <= (n % 100) <= 13:
            suffix = 'th'
        return f"{n}{suffix}"
    
    def format_time(self, seconds):
        """Format time"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        ms = int((seconds % 1) * 100)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:02d}"
    
    def show_betting_period(self):
        """Show betting/waiting period with video loop"""
        self.clear_layout(self.main_layout)
        self.current_state = 'betting'
        self.controls_menu.setEnabled(False)
        
        # Container fills entire screen
        container = QWidget()
        container.setStyleSheet("background-color: black;")  # Black background
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Try to load and play random video from BettingTimeVideos folder
        base_path = Path(self.settings['gamedata_path']).parent if self.settings.get('gamedata_path') else self.app_dir
        betting_videos_folder = base_path / "BettingTimeVideos"
        
        video_widget = None
        betting_player = None
        
        if betting_videos_folder.exists():
            # Find all video files
            video_files = []
            for ext in ['*.mp4', '*.avi', '*.mov', '*.mkv', '*.webm']:
                video_files.extend(list(betting_videos_folder.glob(ext)))
            
            if video_files:
                # Select random video
                selected_video = random.choice(video_files)
                print(f"Playing betting period video: {selected_video.name}")
                
                # Create VLC player for betting video
                betting_player = self.vlc_instance.media_player_new()
                media = self.vlc_instance.media_new(str(selected_video))
                betting_player.set_media(media)
                
                # Create video widget that fills the screen
                video_widget = QWidget()
                video_widget.setStyleSheet("background-color: black;")
                
                # Embed VLC player
                win_id = int(video_widget.winId())
                if os.name == 'nt':
                    betting_player.set_hwnd(win_id)
                elif os.name == 'darwin':
                    betting_player.set_nsobject(win_id)
                else:
                    betting_player.set_xwindow(win_id)
                
                # Set to loop
                media.add_option('input-repeat=65535')
                
                # Video fills entire layout
                layout.addWidget(video_widget)
                
                # Start playing
                betting_player.play()
                
                # Store reference to clean up later
                self.betting_player = betting_player
            else:
                print("No videos found in BettingTimeVideos folder")
        else:
            print(f"BettingTimeVideos folder not found: {betting_videos_folder}")
        
        # If no video, show a message
        if not video_widget:
            message_label = QLabel("Betting Period")
            font_family = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
            message_label.setStyleSheet(f"""
                {font_family}
                font-size: 48px;
                font-weight: bold;
                color: white;
                background-color: transparent;
            """)
            layout.addWidget(message_label, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
        
        # Countdown timer overlay - positioned on top of video
        self.betting_countdown_label = QLabel(f"{self.settings['betting_period_duration']}s", self)
        font_family = f"font-family: '{self.general_font_family}';" if self.general_font_family else ""
        self.betting_countdown_label.setStyleSheet(f"""
            {font_family}
            font-size: 36px;
            font-weight: bold;
            color: #FFD700;
            background-color: rgba(0, 0, 0, 0.7);
            padding: 20px;
            border-radius: 10px;
        """)
        self.betting_countdown_label.setAlignment(Qt.AlignCenter)
        self.betting_countdown_label.setFixedSize(200, 100)
        # Position in bottom-right corner
        self.betting_countdown_label.move(self.width() - 220, self.height() - 120)
        self.betting_countdown_label.show()
        self.betting_countdown_label.raise_()
        
        # Start countdown timer
        self.betting_time_remaining = self.settings['betting_period_duration']
        self.betting_timer = QTimer()
        self.betting_timer.timeout.connect(self.betting_countdown_tick)
        self.betting_timer.start(1000)  # Update every second
    
    def betting_countdown_tick(self):
        """Update betting period countdown"""
        self.betting_time_remaining -= 1
        
        if self.betting_time_remaining > 0:
            self.betting_countdown_label.setText(f"{self.betting_time_remaining}s")
        else:
            # Time's up - stop timer
            self.betting_timer.stop()
            
            # Clean up betting video player
            if hasattr(self, 'betting_player') and self.betting_player:
                try:
                    self.betting_player.stop()
                    self.betting_player.release()
                except:
                    pass
                self.betting_player = None
            
            # Hide countdown label
            if hasattr(self, 'betting_countdown_label'):
                self.betting_countdown_label.hide()
            
            # Start transition to next match
            self.start_transition_to_next_match()
    
    def start_transition_to_next_match(self):
        """Start transition from betting period or results to next match"""
        base_path = Path(self.settings['gamedata_path']).parent if self.settings.get('gamedata_path') else None
        if not base_path:
            # No transition folder, go straight to next match
            self.setup_next_match()
            return
        
        transition_folder = base_path / "TransitionSequence"
        
        if not transition_folder.exists():
            print(f"TransitionSequence folder not found, proceeding to next match immediately")
            self.setup_next_match()
            return
        
        print(f"Playing transition to next match from: {transition_folder}")
        
        # Create PNG sequence transition
        self.transition_widget = PNGSequenceWidget(str(transition_folder), None)
        self.transition_widget.setWindowFlags(
            Qt.Window | 
            Qt.FramelessWindowHint | 
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.transition_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        self.transition_widget.setGeometry(self.geometry())
        self.transition_widget.finished.connect(self.cleanup_transition_to_next_match)
        self.transition_widget.show()
        
        # Schedule showing next match at midpoint (while transition is still playing)
        midpoint_ms = int(self.settings.get('transition_midpoint', 1.1) * 1000)
        QTimer.singleShot(midpoint_ms, self.switch_to_next_match_behind_transition)
    
    def switch_to_next_match_behind_transition(self):
        """Switch to next match behind transition (at midpoint)"""
        self.clear_layout(self.main_layout)
        self.setup_next_match()
    
    def cleanup_transition_to_next_match(self):
        """Cleanup transition widget after it finishes"""
        if hasattr(self, 'transition_widget') and self.transition_widget:
            self.transition_widget.close()
            self.transition_widget.deleteLater()
            self.transition_widget = None
    
    def next_round(self):
        """Next round - show transition, then betting period or next match"""
        if self.exhibition_active:
            # Advance playlist if in playlist mode
            if self.use_playlist_mode and self.playlist_manager:
                if not self.playlist_manager.advance_to_next():
                    # Playlist exhausted
                    QMessageBox.information(self, "Playlist Complete",
                                          "All matches in the playlist have been played.")
                    self.end_exhibition()
                    return
            
            if self.settings['betting_period_enabled']:
                # Transition from results to betting period
                self.start_transition_to_betting()
            else:
                # Transition from results directly to next match
                self.start_transition_to_next_match()
    
    def start_transition_to_betting(self):
        """Start transition from results to betting period"""
        base_path = Path(self.settings['gamedata_path']).parent if self.settings.get('gamedata_path') else None
        if not base_path:
            # No transition folder, go straight to betting
            self.show_betting_period()
            return
        
        transition_folder = base_path / "TransitionSequence"
        
        if not transition_folder.exists():
            print(f"TransitionSequence folder not found, showing betting period immediately")
            self.show_betting_period()
            return
        
        print(f"Playing transition to betting period from: {transition_folder}")
        
        # Create PNG sequence transition
        self.transition_widget = PNGSequenceWidget(str(transition_folder), None)
        self.transition_widget.setWindowFlags(
            Qt.Window | 
            Qt.FramelessWindowHint | 
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.transition_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        self.transition_widget.setGeometry(self.geometry())
        self.transition_widget.finished.connect(self.cleanup_transition_to_betting)
        self.transition_widget.show()
        
        # Schedule showing betting period at midpoint (while transition is still playing)
        midpoint_ms = int(self.settings.get('transition_midpoint', 1.1) * 1000)
        QTimer.singleShot(midpoint_ms, self.switch_to_betting_behind_transition)
    
    def switch_to_betting_behind_transition(self):
        """Switch to betting period behind transition (at midpoint)"""
        self.clear_layout(self.main_layout)
        self.show_betting_period()
    
    def cleanup_transition_to_betting(self):
        """Cleanup transition widget after it finishes"""
        if hasattr(self, 'transition_widget') and self.transition_widget:
            self.transition_widget.close()
            self.transition_widget.deleteLater()
            self.transition_widget = None
    
    def end_exhibition(self):
        """End exhibition"""
        if not self.exhibition_active:
            return
        
        if self.current_state == 'playing':
            QMessageBox.information(self, "Ending Exhibition",
                                  "Exhibition will end after current match completes.")
            self.exhibition_active = False
        else:
            self.exhibition_active = False
            self.show_thanks_screen()
    
    def show_thanks_screen(self):
        """Show thanks screen"""
        self.clear_layout(self.main_layout)
        self.current_state = 'welcome'
        self.end_exhibition_action.setEnabled(False)
        self.return_menu_action.setEnabled(False)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignCenter)
        
        thanks = QLabel("Thanks for Watching!")
        thanks.setStyleSheet("font-size: 48px; font-weight: bold; color: #FFD700; margin: 40px;")
        layout.addWidget(thanks, alignment=Qt.AlignCenter)
        
        start_btn = QPushButton("Start New Exhibition")
        start_btn.clicked.connect(self.new_exhibition)
        layout.addWidget(start_btn, alignment=Qt.AlignCenter)
        
        self.main_layout.addWidget(container)
    
    def return_to_menu(self):
        """Return to menu"""
        if self.current_state == 'playing':
            self.is_playing = False
            self.stop_flag = True
            for player in self.media_players:
                if player:
                    player.stop()
        
        self.cleanup_videos()
        self.exhibition_active = False
        self.end_exhibition_action.setEnabled(False)
        self.return_menu_action.setEnabled(False)
        self.controls_menu.setEnabled(False)
        self.show_welcome_screen()
    
    def show_preferences(self):
        """Show preferences dialog"""
        from PySide6.QtWidgets import (QDialog, QScrollArea, QGroupBox, QFormLayout, 
                                     QDialogButtonBox)
        
        dialog = QDialog(self)
        dialog.setWindowTitle("PrismCircuit Preferences")
        dialog.setMinimumSize(700, 600)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #2b2b2b;
            }
            QLabel {
                color: white;
            }
            QLineEdit, QSpinBox {
                background-color: #1a1a1a;
                color: white;
                border: 1px solid #555555;
                padding: 5px;
            }
            QCheckBox, QRadioButton {
                color: white;
            }
            QPushButton {
                background-color: #555555;
                color: white;
                border: none;
                padding: 8px 15px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #666666;
            }
            QGroupBox {
                color: #FFD700;
                font-weight: bold;
                border: 1px solid #555555;
                margin-top: 10px;
                padding-top: 15px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 5px 10px;
            }
        """)
        
        layout = QVBoxLayout(dialog)
        
        # Create scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        
        # Title
        title = QLabel("PrismCircuit Settings")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: white;")
        scroll_layout.addWidget(title)
        
        # Folders section
        folders_group = QGroupBox("Folders")
        folders_layout = QFormLayout()
        
        players_layout = QHBoxLayout()
        self.players_path_edit = QLineEdit(self.settings['players_path'])
        players_browse = QPushButton("Browse...")
        players_browse.clicked.connect(lambda: self.browse_folder_pref('players'))
        players_layout.addWidget(self.players_path_edit)
        players_layout.addWidget(players_browse)
        folders_layout.addRow("Players Folder:", players_layout)
        
        gamedata_layout = QHBoxLayout()
        self.gamedata_path_edit = QLineEdit(self.settings['gamedata_path'])
        gamedata_browse = QPushButton("Browse...")
        gamedata_browse.clicked.connect(lambda: self.browse_folder_pref('gamedata'))
        gamedata_layout.addWidget(self.gamedata_path_edit)
        gamedata_layout.addWidget(gamedata_browse)
        folders_layout.addRow("Gamedata Folder:", gamedata_layout)
        
        folders_group.setLayout(folders_layout)
        scroll_layout.addWidget(folders_group)
        
        # Transition section
        transition_group = QGroupBox("Transition")
        transition_layout = QFormLayout()
        
        transition_note = QLabel("Place PNG sequence in 'TransitionSequence' folder (same location as gamedata/players)")
        transition_note.setStyleSheet("font-size: 10px; color: #888888; font-style: italic;")
        transition_note.setWordWrap(True)
        transition_layout.addRow(transition_note)
        
        self.transition_midpoint_spin = QSpinBox()
        self.transition_midpoint_spin.setRange(0, 10000)
        self.transition_midpoint_spin.setValue(int(self.settings.get('transition_midpoint', 1.1) * 1000))
        self.transition_midpoint_spin.setSuffix(" ms")
        self.transition_midpoint_spin.setSingleStep(100)
        transition_layout.addRow("Results screen appears after:", self.transition_midpoint_spin)
        
        midpoint_help = QLabel("Time from match end until results screen appears behind transition")
        midpoint_help.setStyleSheet("font-size: 10px; color: #888888; font-style: italic;")
        midpoint_help.setWordWrap(True)
        transition_layout.addRow("", midpoint_help)
        
        transition_group.setLayout(transition_layout)
        scroll_layout.addWidget(transition_group)
        
        # Countdown section
        countdown_group = QGroupBox("Countdown")
        countdown_layout = QFormLayout()
        
        self.auto_countdown_check = QCheckBox("Auto-start countdown")
        self.auto_countdown_check.setChecked(self.settings['auto_countdown'])
        countdown_layout.addRow(self.auto_countdown_check)
        
        self.countdown_duration_spin = QSpinBox()
        self.countdown_duration_spin.setRange(1, 10)
        self.countdown_duration_spin.setValue(self.settings['countdown_duration'])
        self.countdown_duration_spin.setSuffix(" seconds")
        countdown_layout.addRow("Duration:", self.countdown_duration_spin)
        
        countdown_group.setLayout(countdown_layout)
        scroll_layout.addWidget(countdown_group)
        
        # Match Timing section
        timing_group = QGroupBox("Match Timing")
        timing_layout = QFormLayout()
        
        self.post_finish_delay_spin = QSpinBox()
        self.post_finish_delay_spin.setRange(1, 10)
        self.post_finish_delay_spin.setValue(self.settings['post_finish_delay'])
        self.post_finish_delay_spin.setSuffix(" seconds")
        timing_layout.addRow("Post-finish delay:", self.post_finish_delay_spin)
        
        timing_group.setLayout(timing_layout)
        scroll_layout.addWidget(timing_group)
        
        # Results Display section
        results_group = QGroupBox("Results Display")
        results_layout = QVBoxLayout()
        
        self.results_auto_check = QCheckBox("Auto-advance results")
        self.results_auto_check.setChecked(self.settings['results_auto_advance'])
        results_layout.addWidget(self.results_auto_check)
        
        auto_duration_layout = QHBoxLayout()
        auto_duration_layout.addWidget(QLabel("After:"))
        self.results_auto_duration_spin = QSpinBox()
        self.results_auto_duration_spin.setRange(3, 30)
        self.results_auto_duration_spin.setValue(self.settings['results_auto_duration'])
        self.results_auto_duration_spin.setSuffix(" seconds")
        auto_duration_layout.addWidget(self.results_auto_duration_spin)
        auto_duration_layout.addStretch()
        results_layout.addLayout(auto_duration_layout)
        
        results_layout.addWidget(QLabel("Show on results:"))
        
        self.show_rankings_check = QCheckBox("Player rankings")
        self.show_rankings_check.setChecked(self.settings['show_rankings'])
        results_layout.addWidget(self.show_rankings_check)
        
        self.show_times_check = QCheckBox("Finish times")
        self.show_times_check.setChecked(self.settings['show_times'])
        results_layout.addWidget(self.show_times_check)
        
        self.show_time_diff_check = QCheckBox("Time differences")
        self.show_time_diff_check.setChecked(self.settings['show_time_diff'])
        results_layout.addWidget(self.show_time_diff_check)
        
        results_group.setLayout(results_layout)
        scroll_layout.addWidget(results_group)
        
        # 4-Player FFA Rules section
        ffa_group = QGroupBox("4-Player FFA Rules")
        ffa_layout = QVBoxLayout()
        
        self.ffa_button_group = QButtonGroup()
        self.ffa_wait_all_radio = QRadioButton("Wait for all players to finish")
        self.ffa_end_3rd_radio = QRadioButton("End when 3rd place finishes")
        self.ffa_button_group.addButton(self.ffa_wait_all_radio)
        self.ffa_button_group.addButton(self.ffa_end_3rd_radio)
        
        if self.settings['ffa_wait_all']:
            self.ffa_wait_all_radio.setChecked(True)
        else:
            self.ffa_end_3rd_radio.setChecked(True)
        
        ffa_layout.addWidget(self.ffa_wait_all_radio)
        ffa_layout.addWidget(self.ffa_end_3rd_radio)
        
        ffa_group.setLayout(ffa_layout)
        scroll_layout.addWidget(ffa_group)
        
        # Audio Switching section
        audio_group = QGroupBox("Audio Switching")
        audio_layout = QVBoxLayout()
        
        self.auto_audio_switch_check = QCheckBox("Automatic audio switching (rotates between players)")
        self.auto_audio_switch_check.setChecked(self.settings['auto_audio_switch'])
        audio_layout.addWidget(self.auto_audio_switch_check)
        
        manual_note = QLabel("Click player names to manually switch audio")
        manual_note.setStyleSheet("font-size: 10px; color: #AAAAAA; font-style: italic;")
        audio_layout.addWidget(manual_note)
        
        interval_layout = QHBoxLayout()
        interval_layout.addWidget(QLabel("Auto-switch interval:"))
        self.auto_audio_min_spin = QSpinBox()
        self.auto_audio_min_spin.setRange(10, 60)
        self.auto_audio_min_spin.setValue(self.settings['auto_audio_min'])
        interval_layout.addWidget(self.auto_audio_min_spin)
        interval_layout.addWidget(QLabel("to"))
        self.auto_audio_max_spin = QSpinBox()
        self.auto_audio_max_spin.setRange(20, 120)
        self.auto_audio_max_spin.setValue(self.settings['auto_audio_max'])
        interval_layout.addWidget(self.auto_audio_max_spin)
        interval_layout.addWidget(QLabel("seconds"))
        interval_layout.addStretch()
        audio_layout.addLayout(interval_layout)
        
        audio_group.setLayout(audio_layout)
        scroll_layout.addWidget(audio_group)
        
        # Betting/Waiting Period section
        betting_group = QGroupBox("Betting / Waiting Period")
        betting_layout = QVBoxLayout()
        
        self.betting_period_check = QCheckBox("Enable betting/waiting period between matches")
        self.betting_period_check.setChecked(self.settings['betting_period_enabled'])
        betting_layout.addWidget(self.betting_period_check)
        
        betting_note = QLabel("Plays random video from BettingTimeVideos folder")
        betting_note.setStyleSheet("font-size: 10px; color: #AAAAAA; font-style: italic;")
        betting_layout.addWidget(betting_note)
        
        duration_layout = QHBoxLayout()
        duration_layout.addWidget(QLabel("Duration:"))
        self.betting_duration_spin = QSpinBox()
        self.betting_duration_spin.setRange(5, 300)
        self.betting_duration_spin.setValue(self.settings['betting_period_duration'])
        self.betting_duration_spin.setSuffix(" seconds")
        duration_layout.addWidget(self.betting_duration_spin)
        duration_layout.addStretch()
        betting_layout.addLayout(duration_layout)
        
        betting_group.setLayout(betting_layout)
        scroll_layout.addWidget(betting_group)
        
        # Match History section
        history_group = QGroupBox("Match History")
        history_layout = QHBoxLayout()
        
        reset_btn = QPushButton("Reset History")
        reset_btn.setStyleSheet("background-color: #FF5722;")
        reset_btn.clicked.connect(self.reset_match_history)
        history_layout.addWidget(reset_btn)
        
        export_btn = QPushButton("Export History")
        export_btn.setStyleSheet("background-color: #2196F3;")
        export_btn.clicked.connect(self.export_match_history)
        history_layout.addWidget(export_btn)
        
        history_layout.addStretch()
        history_group.setLayout(history_layout)
        scroll_layout.addWidget(history_group)
        
        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)
        
        # Dialog buttons
        button_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        button_box.button(QDialogButtonBox.Save).setStyleSheet(
            "background-color: #4CAF50; font-weight: bold; padding: 10px 20px;"
        )
        button_box.button(QDialogButtonBox.Cancel).setStyleSheet(
            "background-color: #757575; padding: 10px 20px;"
        )
        button_box.accepted.connect(lambda: self.save_preferences(dialog))
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        dialog.exec()
    
    def browse_folder_pref(self, folder_type):
        """Browse for folder in preferences"""
        folder = QFileDialog.getExistingDirectory(self, f"Select {folder_type.title()} Folder")
        if folder:
            if folder_type == 'players':
                self.players_path_edit.setText(folder)
            elif folder_type == 'gamedata':
                self.gamedata_path_edit.setText(folder)
    
    def save_preferences(self, dialog):
        """Save preferences from dialog"""
        self.settings['players_path'] = self.players_path_edit.text()
        self.settings['gamedata_path'] = self.gamedata_path_edit.text()
        self.settings['transition_midpoint'] = self.transition_midpoint_spin.value() / 1000.0  # Convert ms to seconds
        self.settings['auto_countdown'] = self.auto_countdown_check.isChecked()
        self.settings['countdown_duration'] = self.countdown_duration_spin.value()
        self.settings['post_finish_delay'] = self.post_finish_delay_spin.value()
        self.settings['results_auto_advance'] = self.results_auto_check.isChecked()
        self.settings['results_auto_duration'] = self.results_auto_duration_spin.value()
        self.settings['show_rankings'] = self.show_rankings_check.isChecked()
        self.settings['show_times'] = self.show_times_check.isChecked()
        self.settings['show_time_diff'] = self.show_time_diff_check.isChecked()
        self.settings['ffa_wait_all'] = self.ffa_wait_all_radio.isChecked()
        self.settings['auto_audio_switch'] = self.auto_audio_switch_check.isChecked()
        self.settings['auto_audio_min'] = self.auto_audio_min_spin.value()
        self.settings['auto_audio_max'] = self.auto_audio_max_spin.value()
        self.settings['betting_period_enabled'] = self.betting_period_check.isChecked()
        self.settings['betting_period_duration'] = self.betting_duration_spin.value()
        
        self.save_settings()
        dialog.accept()
        QMessageBox.information(self, "Settings Saved", "Your preferences have been saved.")
    
    def reset_match_history(self):
        """Reset match history"""
        reply = QMessageBox.question(self, "Reset History",
                                     "Are you sure you want to reset all match history?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.match_history = {}
            self.save_match_history()
            QMessageBox.information(self, "History Reset", "Match history has been reset.")
    
    def export_match_history(self):
        """Export match history"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Match History",
            "",
            "JSON files (*.json);;All files (*.*)"
        )
        if file_path:
            try:
                serializable = {k: [list(c) for c in v] for k, v in self.match_history.items()}
                with open(file_path, 'w') as f:
                    json.dump(serializable, f, indent=2)
                QMessageBox.information(self, "Export Successful", 
                                      f"Match history exported to {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Could not export: {str(e)}")
    
    def show_about(self):
        """Show about dialog"""
        QMessageBox.about(self, "About PrismCircuit",
                         "PrismCircuit v3.0 - PySide6 Edition\n\n" +
                         "Multi-Player Game Replay System\n" +
                         "Hardware-accelerated with Qt 6")
    
    def cleanup_videos(self):
        """Cleanup videos"""
        self.is_playing = False
        self.stop_flag = True
        
        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread.join(timeout=0.5)
        
        # Cleanup border widgets
        for label_dict in self.video_labels:
            if 'border_widget' in label_dict and label_dict['border_widget']:
                try:
                    label_dict['border_widget'].stop()
                    label_dict['border_widget'].deleteLater()
                except:
                    pass
        
        for player in self.media_players:
            if player:
                try:
                    player.audio_set_volume(0)
                    player.pause()
                except:
                    pass
        
        time.sleep(0.1)
        
        for player in self.media_players:
            if player:
                try:
                    player.release()
                except:
                    pass
        
        self.media_players = []
        self.video_widgets = []
        self.video_labels = []
        self.current_time = 0
        
        time.sleep(0.1)
    
    def load_settings(self):
        """Load settings"""
        settings_file = self.app_dir / 'prismcircuit_settings.json'
        if settings_file.exists():
            try:
                with open(settings_file, 'r') as f:
                    loaded = json.load(f)
                    self.settings.update(loaded)
            except:
                pass
    
    def save_settings(self):
        """Save settings"""
        settings_file = self.app_dir / 'prismcircuit_settings.json'
        try:
            with open(settings_file, 'w') as f:
                json.dump(self.settings, f, indent=2)
        except:
            pass
    
    def load_match_history(self):
        """Load match history"""
        history_file = self.app_dir / 'prismcircuit_history.json'
        if history_file.exists():
            try:
                with open(history_file, 'r') as f:
                    self.match_history = json.load(f)
                    for game_num in self.match_history:
                        self.match_history[game_num] = [
                            tuple(combo) for combo in self.match_history[game_num]
                        ]
            except:
                self.match_history = {}
    
    def save_match_history(self):
        """Save match history"""
        history_file = self.app_dir / 'prismcircuit_history.json'
        try:
            serializable = {k: [list(c) for c in v] for k, v in self.match_history.items()}
            with open(history_file, 'w') as f:
                json.dump(serializable, f, indent=2)
        except:
            pass
    
    def closeEvent(self, event):
        """Handle window close"""
        self.is_playing = False
        self.stop_flag = True
        
        if self.playback_thread:
            self.playback_thread.join(timeout=1)
        
        self.cleanup_videos()
        
        try:
            if hasattr(self, 'vlc_instance') and self.vlc_instance:
                self.vlc_instance.release()
        except:
            pass
        
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = PrismCircuit()
    window.show()
    sys.exit(app.exec())
