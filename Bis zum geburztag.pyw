import sys
import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from PyQt5.QtCore import QTimer, QDateTime, Qt, QDate, QPoint
from PyQt5.QtGui import QFont, QColor, QIntValidator
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QPushButton,
    QColorDialog, QDialog, QHBoxLayout, QLineEdit,
    QMessageBox, QCheckBox, QSizePolicy
)

# Constants
CONFIG_FILE = "countdown.json"
DEFAULT_CONFIG = {
    "birth_date": "1990-01-01",
    "color": "#000000",
    "dark_mode": False,
    "hide_age": False,
    "hide_target_date": False,
}

# Theme styles
THEME_STYLES = {
    "light": {
        "window": "background-color: #ffffff; color: #000000; QLabel { color: #000000; }",
        "button": """
            QPushButton {
                background-color: #f0f0f0;
                border: 1px solid #cccccc;
                padding: 5px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
        """,
        "dialog": "background-color: #ffffff; border: 1px solid #cccccc; color: #000000;",
        "input": """
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #cccccc;
                padding: 5px;
                border-radius: 3px;
            }
        """,
    },
    "dark": {
        "window": "background-color: #2b2b2b; color: #ffffff; QLabel { color: #ffffff; }",
        "button": """
            QPushButton {
                background-color: #3b3b3b;
                border: 1px solid #505050;
                padding: 5px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #454545;
            }
        """,
        "dialog": "background-color: #2b2b2b; border: 1px solid #505050; color: #ffffff;",
        "input": """
            QLineEdit {
                background-color: #3b3b3b;
                border: 1px solid #505050;
                padding: 5px;
                border-radius: 3px;
            }
        """,
    }
}

def next_birthday_and_age(birth_date: QDate, now_dt: Optional[QDateTime] = None) -> tuple[QDateTime, int]:
    """Berechnet nächsten Geburtstag und Alter. Stellt sicher, dass now_dt gültig ist."""
    if now_dt is None or not now_dt.isValid():
        now_dt = QDateTime.currentDateTime()
    
    today = now_dt.date()
    year = today.year()
    
    # Versuche dieses Jahr
    try_date = QDate(year, birth_date.month(), birth_date.day())
    if not try_date.isValid():
        try_date = QDate(year, 2, 28)  # Feb 29 -> Feb 28
        
    # Falls schon vorbei, versuche nächstes Jahr
    if try_date < today:
        year += 1
        try_date = QDate(year, birth_date.month(), birth_date.day())
        if not try_date.isValid():
            try_date = QDate(year, 2, 28)
            
    target_dt = QDateTime(try_date)
    age = year - birth_date.year()
    return target_dt, age

class SmartDateEdit(QLineEdit):
    """Intelligentes Datums-Eingabefeld mit automatischer Formatierung und Backspace-Handling"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("TT.MM.JJJJ")
        self.setMaxLength(10)
        self.setValidator(QIntValidator(0, 99999999))
        self.textChanged.connect(self.on_text_changed)
        self.installEventFilter(self)
        self.ignore_text_change = False
        self.last_valid_text = ""

    def eventFilter(self, obj, event):
        """Behandelt Backspace-Taste um Punkte zu überspringen"""
        if event.type() == event.KeyPress and event.key() == Qt.Key_Backspace:
            cursor_pos = self.cursorPosition()
            text = self.text()
            
            # Wenn Cursor nach einem Punkt ist, springe vor den Punkt
            if cursor_pos > 0 and text[cursor_pos-1] == '.':
                self.setCursorPosition(cursor_pos - 1)
                return True  # Unterdrücke das normale Backspace-Verhalten
                
            # Wenn Cursor vor einem Punkt ist, springe über den Punkt
            if cursor_pos > 1 and text[cursor_pos-2] == '.' and cursor_pos < len(text):
                self.setCursorPosition(cursor_pos - 2)
                return True
                
        return super().eventFilter(obj, event)

    def on_text_changed(self, text):
        """Formatiert die Eingabe automatisch während der Eingabe"""
        if self.ignore_text_change:
            return
            
        self.ignore_text_change = True
        
        # Entferne alle Nicht-Zahlen
        digits = ''.join(c for c in text if c.isdigit())
        
        # Formatierung aufbauen
        formatted = ""
        if len(digits) > 0:
            # Tag (max 31)
            if len(digits) >= 2:
                day = min(int(digits[:2]), 31)
                formatted = f"{day:02d}"
                if len(digits) > 2:
                    formatted += "."
            else:
                formatted = digits
            
            # Monat (max 12)
            if len(digits) >= 3:
                month = min(max(1, int(digits[2:4])), 12)
                formatted += f"{month:02d}"
                if len(digits) > 4:
                    formatted += "."
            
            # Jahr (1900-2100)
            if len(digits) >= 5:
                year = int(digits[4:8])
                if year < 100:
                    year += 2000  # Annahme für zweistellige Jahre
                elif year < 1900:
                    year = 1900
                elif year > 2100:
                    year = 2100
                formatted += f"{year:04d}"
        
        # Cursor-Position speichern
        cursor_pos = self.cursorPosition()
        
        # Setze formatierten Text
        self.setText(formatted)
        
        # Neue Cursor-Position berechnen
        new_pos = cursor_pos
        if cursor_pos == 2 and len(formatted) > 2:  # Nach Tag
            new_pos += 1
        elif cursor_pos == 5 and len(formatted) > 5:  # Nach Monat
            new_pos += 1
        self.setCursorPosition(min(new_pos, len(formatted)))
        
        self.ignore_text_change = False

    def get_date(self) -> QDate:
        """Konvertiert den Text in ein QDate-Objekt"""
        text = self.text()
        if len(text) < 10:
            return QDate()
        try:
            day = int(text[0:2])
            month = int(text[3:5])
            year = int(text[6:10])
            return QDate(year, month, day)
        except Exception:
            return QDate()

    def set_date(self, date: QDate):
        """Setzt das Datum im Feld"""
        if date.isValid():
            self.setText(date.toString("dd.MM.yyyy"))

class ModernDialog(QDialog):
    """Rahmenloser Dialog ohne Titelleiste für eine moderne, nahtlose UI"""
    def __init__(self, parent=None):
        super().__init__(parent)
        # Rahmenlos und ohne Fenstersteuerelemente
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.drag_position = QPoint()
        
        # Für Fensterbewegung
        self.setMouseTracking(True)
        
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
            
    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.drag_position is not None:
            self.move(event.globalPos() - self.drag_position)
            event.accept()

class SettingsDialog(ModernDialog):
    def __init__(self, parent: Optional[QWidget], config: Dict[str, Any]):
        super().__init__(parent)
        self.setWindowTitle("Einstellungen")
        self.config = config.copy()
        self.dark_mode = self.config["dark_mode"]
        self.color = self.config["color"]
        self.base_input_style = ""
        
        # Haupt-Layout
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(20, 20, 20, 20)
        self.layout().setSpacing(15)
        
        # Titel
        self.title_label = QLabel("Einstellungen")
        self.title_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.layout().addWidget(self.title_label)
        
        # Datumseingabe mit SmartDateEdit
        self.layout().addWidget(QLabel("Geburtsdatum:"))
        self.date_edit = SmartDateEdit()
        self.date_edit.set_date(QDate.fromString(config["birth_date"], Qt.ISODate))
        self.layout().addWidget(self.date_edit)
        
        # Anzeige-Optionen
        self.hide_age_cb = QCheckBox("Alter ausblenden")
        self.hide_age_cb.setChecked(config.get('hide_age', False))
        self.layout().addWidget(self.hide_age_cb)
        
        self.hide_target_cb = QCheckBox("Zieldatum ausblenden")
        self.hide_target_cb.setChecked(config.get('hide_target_date', False))
        self.layout().addWidget(self.hide_target_cb)
        
        # Farbauswahl
        self.color_btn = QPushButton("Textfarbe wählen")
        self.color_btn.clicked.connect(self.choose_color)
        self.layout().addWidget(self.color_btn)
        
        # Theme-Schalter
        self.theme_btn = QPushButton("Dark Mode" if not self.dark_mode else "Light Mode")
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.layout().addWidget(self.theme_btn)
        
        # Buttons
        btns = QHBoxLayout()
        self.ok_btn = QPushButton("OK")
        self.cancel_btn = QPushButton("Abbrechen")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        btns.addStretch()
        btns.addWidget(self.ok_btn)
        btns.addWidget(self.cancel_btn)
        self.layout().addLayout(btns)
        
        # Initialen Zustand setzen
        self.ok_btn.setEnabled(False)
        self.date_edit.textChanged.connect(self.validate_date)
        self.validate_date(self.date_edit.text())
        
        # Verbinde alle relevanten Signale für Live-Vorschau
        self.hide_age_cb.stateChanged.connect(self.update_preview)
        self.hide_target_cb.stateChanged.connect(self.update_preview)
        self.color_btn.clicked.connect(self.update_preview)
        self.theme_btn.clicked.connect(self.update_preview)
        self.apply_theme()

    def choose_color(self):
        # Rahmenloser Color Picker
        dialog = QColorDialog(QColor(self.color), self)
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setOption(QColorDialog.DontUseNativeDialog, True)
        self.apply_color_dialog_style(dialog)
        
        if dialog.exec_():
            self.color = dialog.selectedColor().name()
            self.update_preview()

    def apply_color_dialog_style(self, dialog):
        """Wendet das aktuelle Theme auf den Color Picker an"""
        theme = THEME_STYLES["dark" if self.dark_mode else "light"]
        dialog.setStyleSheet(f"""
            QColorDialog {{
                background-color: {theme['dialog'].split('background-color: ')[1].split(';')[0]};
                border: 1px solid {theme['dialog'].split('border: 1px solid ')[1].split(';')[0]};
            }}
            QColorDialog QLabel {{
                color: {theme['dialog'].split('color: ')[1].split(';')[0]};
            }}
            QColorDialog QAbstractButton {{
                background-color: {theme['button'].split('background-color: ')[1].split(';')[0]};
                color: {theme['button'].split('color: ')[1].split(';')[0]};
                border: 1px solid {theme['button'].split('border: 1px solid ')[1].split(';')[0]};
                padding: 5px;
                border-radius: 3px;
            }}
            QColorDialog QAbstractButton:hover {{
                background-color: {theme['button'].split('background-color: ')[2].split(';')[0].strip()};
            }}
            QColorDialog QLineEdit, QColorDialog QSpinBox {{
                background-color: {theme['input'].split('background-color: ')[1].split(';')[0]};
                color: {theme['input'].split('color: ')[1].split(';')[0]};
                border: 1px solid {theme['input'].split('border: 1px solid ')[1].split(';')[0]};
                padding: 5px;
                border-radius: 3px;
            }}
        """)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.theme_btn.setText("Light Mode" if self.dark_mode else "Dark Mode")
        self.apply_theme()
        self.update_preview()

    def apply_theme(self):
        theme = THEME_STYLES["dark" if self.dark_mode else "light"]
        self.setStyleSheet(theme["dialog"])
        self.base_input_style = theme["input"]
        
        # Buttons separat stylen (da nicht von dialog geerbt)
        for btn in [self.color_btn, self.ok_btn, self.cancel_btn, self.theme_btn]:
            btn.setStyleSheet(theme["button"])
        
        self.date_edit.setStyleSheet(self.base_input_style)

    def validate_date(self, text=""):
        """Prüft Datum direkt bei Eingabe - kein Fehler mehr möglich"""
        date = self.date_edit.get_date()
        is_valid = date.isValid() and date < QDate.currentDate()
        self.ok_btn.setEnabled(is_valid)
        self.update_preview()

    def update_preview(self):
        """Aktualisiert die Haupt-App mit temporären Einstellungen"""
        if self.parent() is not None:
            self.parent().set_temp_settings(self.get_temp_settings())

    def get_temp_settings(self):
        """Holt temporäre Einstellungen für die Live-Vorschau"""
        date = self.date_edit.get_date()
        return {
            "birth_date": date.toString(Qt.ISODate) if date.isValid() else DEFAULT_CONFIG["birth_date"],
            "color": self.color,
            "dark_mode": self.dark_mode,
            "hide_age": self.hide_age_cb.isChecked(),
            "hide_target_date": self.hide_target_cb.isChecked(),
        }

    def get_config(self) -> Dict[str, Any]:
        """Holt finale Einstellungen nach Bestätigung"""
        date = self.date_edit.get_date()
        return {
            "birth_date": date.toString(Qt.ISODate) if date.isValid() else DEFAULT_CONFIG["birth_date"],
            "color": self.color,
            "dark_mode": self.dark_mode,
            "hide_age": self.hide_age_cb.isChecked(),
            "hide_target_date": self.hide_target_cb.isChecked(),
        }

class CountdownApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Geburtstags-Countdown")
        self.resize(400, 200)
        
        # Logging direkt einrichten
        log_path = Path.home() / ".config" / "birthday_countdown" / "app.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger = logging.getLogger()
        logger.setLevel(logging.INFO)
        
        file_handler = logging.FileHandler(str(log_path))
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(console_handler)
        
        # Konfigurationspfad
        self.config_file = Path.home() / ".config" / "birthday_countdown" / "config.json"
        self.config_file.parent.mkdir(parents=True, exist_ok=True)

        self.config = self.load_config()
        self.init_ui()
        self.update_countdown()
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_countdown)
        self.timer.start(1000)

    def load_config(self) -> Dict[str, Any]:
        """Lädt Konfiguration mit präventiver Validierung"""
        config = DEFAULT_CONFIG.copy()
        paths = [self.config_file, self.config_file.with_suffix('.json.bak')]
        
        for path in paths:
            if path.exists():
                try:
                    loaded = json.loads(path.read_text())
                    config.update(loaded)
                    logging.info(f"Konfiguration geladen von {path}")
                    break
                except Exception as e:
                    logging.error(f"Fehler beim Laden von {path}: {e}")
        
        # Präventive Validierung mit Nutzerkommunikation
        birth_date = QDate.fromString(config["birth_date"], Qt.ISODate)
        if not birth_date.isValid() or birth_date >= QDate.currentDate():
            logging.warning("Ungültiges Geburtsdatum in Konfiguration")
            QMessageBox.warning(
                self,
                "Ungültiges Datum",
                "Das gespeicherte Geburtsdatum war ungültig.\n"
                "Es wurde auf das Standarddatum zurückgesetzt.",
                QMessageBox.Ok
            )
            config["birth_date"] = DEFAULT_CONFIG["birth_date"]
            
        return config

    def save_config(self):
        """Sichert Konfiguration atomar mit Temp-Datei und Cleanup"""
        tmp = self.config_file.with_suffix('.json.tmp')
        backup = self.config_file.with_suffix('.json.bak')
        
        try:
            with open(tmp, 'w') as f:
                json.dump(self.config, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            
            if self.config_file.exists():
                if backup.exists():
                    backup.unlink()
                self.config_file.rename(backup)
            
            tmp.rename(self.config_file)
            logging.info("Konfiguration gespeichert")
        except Exception as e:
            logging.error(f"Konfigurationsfehler: {e}")
            QMessageBox.critical(self, "Fehler", f"Konfiguration konnte nicht gespeichert werden:\n{e}")
        finally:
            # 100% sicheres Cleanup der Temp-Datei
            if tmp.exists():
                try:
                    tmp.unlink()
                except Exception:
                    pass

    def set_temp_settings(self, settings):
        """Aktualisiert UI mit temporären Einstellungen während der Vorschau"""
        self.temp_settings = settings
        self.update_countdown()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        self.countdown_label = QLabel()
        self.countdown_label.setAlignment(Qt.AlignCenter)
        self.countdown_label.setFont(QFont("Arial", 36, QFont.Bold))
        self.countdown_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.countdown_label)

        self.subtitle = QLabel()
        self.subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.subtitle)

        self.settings_btn = QPushButton("Einstellungen")
        self.settings_btn.clicked.connect(self.open_settings)
        layout.addWidget(self.settings_btn)

        self.apply_theme()

    def update_countdown(self):
        # Bestimme aktuelle Konfiguration (temporär oder permanent)
        current_config = getattr(self, 'temp_settings', self.config)
        
        birth_date = QDate.fromString(current_config["birth_date"], Qt.ISODate)
        target_dt, age = next_birthday_and_age(birth_date)
        
        # Behandle Zieldatum-Anzeige
        if current_config.get("hide_target_date", False):
            self.subtitle.setText("")
        else:
            self.subtitle.setText(f"Ziel: {target_dt.toString('dd.MM.yyyy')}")
        
        now = QDateTime.currentDateTime()
        remaining = now.secsTo(target_dt)
        
        if remaining <= 0:
            self.countdown_label.setText(f"{age}. Geburtstag!")
        else:
            days = remaining // (24 * 3600)
            remaining %= (24 * 3600)
            hours = remaining // 3600
            remaining %= 3600
            minutes = remaining // 60
            seconds = remaining % 60
            
            # Baue Text basierend auf Alter-Anzeige
            text = f"{days} Tage, {hours:02}:{minutes:02}:{seconds:02}"
            if not current_config.get("hide_age", False):
                text += f"\nwird {age} Jahre alt"
            self.countdown_label.setText(text)
            
        self.apply_countdown_color()

    def apply_countdown_color(self):
        # Benutzerfarbe hat Vorrang, sonst Theme-Farbe (schwarz/weiß je nach Modus)
        current_config = getattr(self, 'temp_settings', self.config)
        if current_config.get("color"):
            self.countdown_label.setStyleSheet(f"color: {current_config['color']};")
        else:
            theme = THEME_STYLES["dark" if current_config["dark_mode"] else "light"]
            self.countdown_label.setStyleSheet(theme["window"])

    def open_settings(self):
        dialog = SettingsDialog(self, self.config)
        if dialog.exec_() == QDialog.Accepted:
            self.config = dialog.get_config()
            self.save_config()
        
        # Entferne temporäre Einstellungen nach Dialogschließung
        if hasattr(self, 'temp_settings'):
            del self.temp_settings
            
        self.update_countdown()
        self.apply_theme()

    def apply_theme(self):
        current_config = getattr(self, 'temp_settings', self.config)
        theme = THEME_STYLES["dark" if current_config["dark_mode"] else "light"]
        self.setStyleSheet(theme["window"])
        self.settings_btn.setStyleSheet(theme["button"])
        self.apply_countdown_color()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if hasattr(self, 'drag_pos') and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_pos)
            event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        font_size = max(24, min(60, self.width() // 10))
        self.countdown_label.setFont(QFont("Arial", font_size, QFont.Bold))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CountdownApp()
    window.show()
    sys.exit(app.exec_())