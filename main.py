import sys
import os
import subprocess
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QLabel, QComboBox, QSlider, QMessageBox, QFileDialog
)
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent


# ===================================================================
# RUTAS FUNCIONALES PARA .PY Y .EXE
# ===================================================================
def resource_path(relative_path: str) -> str:
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


VOICES_PATH = resource_path("app/voices")
CLONED_PATH = resource_path("app/cloned_voices")

PIPER_PATH = resource_path("app/engines/piper/piper.exe")

RVC_MAIN = resource_path("rvc/infer-web.py")
RVC_LOGS = resource_path("rvc/logs")

TEMP_DIR = resource_path("resources/temp")
ICON_PATH = resource_path("resources/icon/app.ico")


# ===================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Marshall TTS Pro")
        self.setGeometry(100, 100, 900, 650)

        if os.path.exists(ICON_PATH):
            self.setWindowIcon(QIcon(ICON_PATH))

        self.player = QMediaPlayer()
        self.last_output_path = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Texto
        self.text_box = QTextEdit()
        self.text_box.setPlaceholderText("Escribe aquí el texto...")
        self.text_box.setMinimumHeight(200)
        layout.addWidget(self.text_box)

        # Controles de voz y formato
        hl = QHBoxLayout()
        hl.addWidget(QLabel("Voz:"))
        self.voice_list = QComboBox()
        hl.addWidget(self.voice_list)

        hl.addWidget(QLabel("Formato:"))
        self.format_list = QComboBox()
        self.format_list.addItems(["WAV"])
        hl.addWidget(self.format_list)
        layout.addLayout(hl)

        # Velocidad
        sp_layout = QHBoxLayout()
        sp_layout.addWidget(QLabel("Velocidad:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setMinimum(50)
        self.speed_slider.setMaximum(200)
        self.speed_slider.setValue(100)
        sp_layout.addWidget(self.speed_slider)
        layout.addLayout(sp_layout)

        # Tono
        pt_layout = QHBoxLayout()
        pt_layout.addWidget(QLabel("Tono:"))
        self.pitch_slider = QSlider(Qt.Horizontal)
        self.pitch_slider.setMinimum(50)
        self.pitch_slider.setMaximum(200)
        self.pitch_slider.setValue(100)
        pt_layout.addWidget(self.pitch_slider)
        layout.addLayout(pt_layout)

        # Botones
        bl = QHBoxLayout()
        self.btn_generate = QPushButton("Generar Audio")
        self.btn_generate.clicked.connect(self.generate_audio)
        bl.addWidget(self.btn_generate)

        self.btn_play = QPushButton("Reproducir")
        self.btn_play.clicked.connect(self.play_audio)
        bl.addWidget(self.btn_play)

        self.btn_clone = QPushButton("Clonar Voz")
        self.btn_clone.clicked.connect(self.clone_voice)
        bl.addWidget(self.btn_clone)

        layout.addLayout(bl)

        # Cargar voces
        os.makedirs(CLONED_PATH, exist_ok=True)
        self.load_available_voices()

    # ===================================================================
    # CARGAR VOCES DISPONIBLES
    # ===================================================================
    def load_available_voices(self):
        self.voice_list.clear()

        # Voces Piper
        if os.path.exists(VOICES_PATH):
            for file in os.listdir(VOICES_PATH):
                if file.endswith(".onnx"):
                    self.voice_list.addItem(file[:-5])

        # Voces RVC clonadas
        if os.path.exists(CLONED_PATH):
            for folder in os.listdir(CLONED_PATH):
                model_path = os.path.join(CLONED_PATH, folder, "model.pth")
                if os.path.exists(model_path):
                    self.voice_list.addItem(f"clone::{folder}")

    # ===================================================================
    # GENERAR AUDIO (PIPER)
    # ===================================================================
    def generate_audio(self):
        text = self.text_box.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Error", "Escribe un texto.")
            return

        selected = self.voice_list.currentText()
        if not selected:
            QMessageBox.warning(self, "Error", "No hay voces.")
            return

        # FUTURO: si es voz RVC clonada, aquí haremos el pipeline completo
        if selected.startswith("clone::"):
            QMessageBox.information(self, "Clonada",
                                    "La lectura con voz clonada la activamos luego.")
            return

        self.player = QMediaPlayer()

        os.makedirs(TEMP_DIR, exist_ok=True)
        filename = "output_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".wav"
        output_path = os.path.join(TEMP_DIR, filename)

        voice_model = resource_path(os.path.join("app/voices", selected + ".onnx"))
        voice_config = resource_path(os.path.join("app/voices", selected + ".onnx.json"))

        length_scale = 1 / (self.speed_slider.value() / 100)
        noise_scale = (self.pitch_slider.value() / 100) * 0.8
        noise_w = (self.pitch_slider.value() / 100) * 0.6

        command = [
            PIPER_PATH,
            "--model", voice_model,
            "--config", voice_config,
            "--output_file", output_path,
            "--length_scale", str(length_scale),
            "--noise_scale", str(noise_scale),
            "--noise_w", str(noise_w)
        ]

        try:
            subprocess.run(
                command,
                input=text.encode("utf-8"),
                capture_output=True
            )
        except Exception as e:
            QMessageBox.critical(self, "Piper error", str(e))
            return

        if not os.path.exists(output_path):
            QMessageBox.critical(self, "Error", "No se creó el audio.")
            return

        self.last_output_path = output_path
        QMessageBox.information(self, "Listo", f"Audio generado:\n{output_path}")

    # ===================================================================
    # REPRODUCIR
    # ===================================================================
    def play_audio(self):
        if not self.last_output_path or not os.path.exists(self.last_output_path):
            QMessageBox.warning(self, "Error", "No hay audio.")
            return

        self.player = QMediaPlayer()
        url = QUrl.fromLocalFile(self.last_output_path)
        self.player.setMedia(QMediaContent(url))
        self.player.setVolume(100)
        self.player.play()

    # ===================================================================
    # CLONACIÓN REAL RVC (COMPATIBLE CON TU VERSIÓN 1006 AMD/INTEL)
    # ===================================================================
    def clone_voice(self):
        audio_path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar audio base", "", "Audio (*.wav *.mp3)"
        )
        if not audio_path:
            return

        model_name, ok = QFileDialog.getSaveFileName(
            self,
            "Nombre del modelo clonado",
            "",
            "Modelo (*.pth)"
        )
        if not ok or not model_name:
            return

        model_name = os.path.splitext(os.path.basename(model_name))[0]

        out_dir = os.path.join(CLONED_PATH, model_name)
        os.makedirs(out_dir, exist_ok=True)

        model_output = os.path.join(out_dir, "model.pth")
        config_output = os.path.join(out_dir, "config.json")

        # COMANDO CORRECTO PARA RVC v1006 AMD/Intel
        command = [
            sys.executable,
            RVC_MAIN,
            "--extract",
            "--input", audio_path,
            "--output", model_output,
            "--name", model_name,
            "--device", "cpu"
        ]

        try:
            proc = subprocess.run(command, capture_output=True, text=True)
        except Exception as e:
            QMessageBox.critical(self, "Error RVC", str(e))
            return

        if proc.returncode != 0:
            QMessageBox.critical(self, "Error RVC", proc.stderr)
            return

        # GENERAR CONFIG MÍNIMA PARA TU PIPELINE
        try:
            with open(config_output, "w", encoding="utf-8") as f:
                f.write('{"type": "rvc", "model": "model.pth"}')
        except Exception as e:
            QMessageBox.critical(self, "Error creando config", str(e))
            return

        QMessageBox.information(self, "Clonación lista", f"Modelo: {model_name}")
        self.load_available_voices()


# ===================================================================
def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
