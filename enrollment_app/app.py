"""
Voice Authentication - User Enrollment Application
Issue 02: Desktop GUI Shell and Audio Device Selector
"""

import os
import sys
import threading
import numpy as np
import sounddevice as sd
import customtkinter as ctk

try:
    from enrollment_wizard import EnrollmentWizardView
except ImportError:
    from enrollment_app.enrollment_wizard import EnrollmentWizardView

# Configure CustomTkinter visual appearance
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class EnrollmentApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Window Configuration
        self.title("Windows Voice Authentication - Setup")
        self.geometry("640x620")
        self.resizable(False, False)

        # Audio stream and validation state
        self.is_monitoring = False
        self.audio_stream = None
        self.selected_device_index = None

        # Build UI layout
        self.create_widgets()

    def create_widgets(self):
        # Header title
        self.title_label = ctk.CTkLabel(
            self,
            text="Voice Authentication Setup",
            font=ctk.CTkFont(size=22, weight="bold")
        )
        self.title_label.pack(pady=(20, 5))

        self.subtitle_label = ctk.CTkLabel(
            self,
            text="Step 1: Select microphone and define your unlock passphrase.",
            font=ctk.CTkFont(size=13),
            text_color="gray70"
        )
        self.subtitle_label.pack(pady=(0, 15))

        # Main Card Frame
        self.card_frame = ctk.CTkFrame(self, corner_radius=10)
        self.card_frame.pack(padx=30, pady=10, fill="both", expand=True)

        # -------------------------------------------------------------
        # Section 1: Microphone Selection
        # -------------------------------------------------------------
        self.device_label = ctk.CTkLabel(
            self.card_frame,
            text="Input Microphone Device:",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.device_label.pack(anchor="w", padx=25, pady=(15, 5))

        # Retrieve available input devices
        self.device_names, self.device_indices = self.get_input_devices()

        self.device_dropdown = ctk.CTkOptionMenu(
            self.card_frame,
            values=self.device_names if self.device_names else ["No Microphones Found"],
            command=self.on_device_selected,
            width=500
        )
        self.device_dropdown.pack(padx=25, pady=(0, 12))

        # Set default selection
        if self.device_names:
            self.device_dropdown.set(self.device_names[0])
            self.selected_device_index = self.device_indices[0]

        # -------------------------------------------------------------
        # Section 2: Audio Hardware VU Meter
        # -------------------------------------------------------------
        self.meter_label = ctk.CTkLabel(
            self.card_frame,
            text="Live Microphone Level:",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.meter_label.pack(anchor="w", padx=25, pady=(5, 5))

        self.level_bar = ctk.CTkProgressBar(self.card_frame, width=500, height=16)
        self.level_bar.set(0.0)
        self.level_bar.pack(padx=25, pady=(0, 8))

        self.btn_frame = ctk.CTkFrame(self.card_frame, fg_color="transparent")
        self.btn_frame.pack(padx=25, pady=(0, 15), fill="x")

        self.test_button = ctk.CTkButton(
            self.btn_frame,
            text="Test Microphone",
            command=self.toggle_mic_test,
            width=160
        )
        self.test_button.pack(side="left")

        self.refresh_button = ctk.CTkButton(
            self.btn_frame,
            text="Refresh Devices",
            command=self.refresh_devices,
            fg_color="gray30",
            hover_color="gray40",
            width=130
        )
        self.refresh_button.pack(side="left", padx=10)

        # -------------------------------------------------------------
        # Section 3: Passphrase Configuration
        # -------------------------------------------------------------
        self.phrase_label = ctk.CTkLabel(
            self.card_frame,
            text="Passphrase (Spoken Unlock Key):",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.phrase_label.pack(anchor="w", padx=25, pady=(10, 5))

        self.phrase_entry = ctk.CTkEntry(
            self.card_frame,
            placeholder_text="e.g. open my computer workstation",
            width=500,
            height=36
        )
        self.phrase_entry.pack(padx=25, pady=(0, 5))
        # Listen for keystrokes to trigger real-time validation
        self.phrase_entry.bind("<KeyRelease>", self.validate_inputs)

        self.validation_label = ctk.CTkLabel(
            self.card_frame,
            text="Use at least 3 distinct words for accurate biometric verification.",
            font=ctk.CTkFont(size=12),
            text_color="gray60"
        )
        self.validation_label.pack(anchor="w", padx=25, pady=(0, 15))

        # -------------------------------------------------------------
        # Footer Action Button
        # -------------------------------------------------------------
        self.continue_button = ctk.CTkButton(
            self,
            text="Proceed to Voice Recording (Issue 05)",
            command=self.on_proceed_clicked,
            state="disabled",
            height=42,
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.continue_button.pack(padx=30, pady=(10, 20), fill="x")

    def get_input_devices(self):
        """Scan system for recording endpoints with at least 1 input channel."""
        devices = sd.query_devices()
        input_names = []
        input_indices = []

        seen_names = set()
        for idx, dev in enumerate(devices):
            if dev.get("max_input_channels", 0) > 0:
                name = dev.get("name", f"Device {idx}").strip()
                display_name = f"{name} (Device {idx})"
                if name not in seen_names:
                    seen_names.add(name)
                    input_names.append(display_name)
                    input_indices.append(idx)

        return input_names, input_indices

    def on_device_selected(self, selected_name):
        """Handle user changing device selection in dropdown."""
        try:
            pos = self.device_names.index(selected_name)
            self.selected_device_index = self.device_indices[pos]
            if self.is_monitoring:
                self.stop_mic_test()
                self.start_mic_test()
            self.validate_inputs()
        except ValueError:
            pass

    def refresh_devices(self):
        """Rescan audio hardware endpoints."""
        self.stop_mic_test()
        self.device_names, self.device_indices = self.get_input_devices()
        if self.device_names:
            self.device_dropdown.configure(values=self.device_names)
            self.device_dropdown.set(self.device_names[0])
            self.selected_device_index = self.device_indices[0]
        self.validate_inputs()

    def toggle_mic_test(self):
        """Toggle audio monitoring on or off."""
        if self.is_monitoring:
            self.stop_mic_test()
        else:
            self.start_mic_test()

    def start_mic_test(self):
        """Start capturing audio stream to drive the visual meter."""
        if self.selected_device_index is None:
            return

        self.is_monitoring = True
        self.test_button.configure(text="Stop Test", fg_color="firebrick")
        self.validation_label.configure(
            text="Listening to microphone. Speak to test volume levels.",
            text_color="gray80"
        )

        def audio_callback(indata, frames, time_info, status):
            if not self.is_monitoring:
                return
            rms = np.sqrt(np.mean(indata**2))
            normalized_level = min(1.0, float(rms * 12.0))
            self.after(0, self.update_meter, normalized_level)

        try:
            self.audio_stream = sd.InputStream(
                device=self.selected_device_index,
                channels=1,
                samplerate=16000,
                blocksize=1024,
                callback=audio_callback
            )
            self.audio_stream.start()
        except Exception as e:
            self.validation_label.configure(
                text=f"Microphone access error: {str(e)}",
                text_color="firebrick"
            )
            self.stop_mic_test()

    def update_meter(self, level):
        """Update the visual progress bar."""
        if self.is_monitoring:
            self.level_bar.set(level)

    def stop_mic_test(self):
        """Close audio capture stream and reset meter."""
        self.is_monitoring = False
        if self.audio_stream is not None:
            try:
                self.audio_stream.stop()
                self.audio_stream.close()
            except Exception:
                pass
            self.audio_stream = None

        self.level_bar.set(0.0)
        self.test_button.configure(text="Test Microphone", fg_color=["#3B8ED0", "#1F6AA5"])
        self.validate_inputs()

    def validate_inputs(self, event=None):
        """Validate that a device is selected and passphrase has at least 3 words."""
        phrase = self.phrase_entry.get().strip()
        words = [w for w in phrase.split() if w.isalnum()]

        has_device = self.selected_device_index is not None
        has_valid_phrase = len(words) >= 3

        if not has_device:
            self.validation_label.configure(
                text="Please select an active microphone device above.",
                text_color="firebrick"
            )
            self.continue_button.configure(state="disabled")
            return False

        if len(phrase) == 0:
            self.validation_label.configure(
                text="Use at least 3 distinct words for accurate biometric verification.",
                text_color="gray60"
            )
            self.continue_button.configure(state="disabled")
            return False

        if not has_valid_phrase:
            self.validation_label.configure(
                text=f"Phrase too short ({len(words)}/3 words). Enter at least 3 words.",
                text_color="goldenrod"
            )
            self.continue_button.configure(state="disabled")
            return False

        self.validation_label.configure(
            text="Valid passphrase. Ready to proceed to voice enrollment.",
            text_color="#2CC985"
        )
        self.continue_button.configure(state="normal")
        return True

    def on_proceed_clicked(self):
        """Transition callback to open the Issue 05 Multi-Take Voice Enrollment Wizard."""
        if self.validate_inputs():
            self.stop_mic_test()
            phrase = self.phrase_entry.get().strip()
            self.validation_label.configure(
                text="Launching Voice Enrollment Wizard...",
                text_color="#2CC985"
            )
            # Launch modal wizard dialog
            wizard = EnrollmentWizardView(
                master=self,
                device_index=self.selected_device_index,
                passphrase=phrase,
                username=os.environ.get("USERNAME", "user"),
                on_complete_callback=self.on_enrollment_complete,
            )

    def on_enrollment_complete(self, profile):
        """Called when multi-take voiceprint is successfully created and serialized."""
        self.validation_label.configure(
            text="Voiceprint successfully enrolled and saved to user_voiceprint.dat!",
            text_color="#2CC985"
        )
        self.continue_button.configure(
            text="Enrollment Complete (user_voiceprint.dat ready)",
            state="disabled",
            fg_color="#2CC985"
        )

    def on_closing(self):
        """Cleanup audio resources on window close."""
        self.stop_mic_test()
        self.destroy()


if __name__ == "__main__":
    app = EnrollmentApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
