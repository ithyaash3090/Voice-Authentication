"""
Voice Authentication - User Enrollment Application
Issue #02: Desktop GUI Shell and Audio Device Selector
"""

import sys
import threading
import numpy as np
import sounddevice as sd
import customtkinter as ctk

# Configure CustomTkinter visual appearance
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class EnrollmentApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Window Configuration
        self.title("Windows Voice Authentication - Setup")
        self.geometry("640x520")
        self.resizable(False, False)

        # Audio stream state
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
            text="Step 1: Select and calibrate your microphone before enrolling.",
            font=ctk.CTkFont(size=13),
            text_color="gray70"
        )
        self.subtitle_label.pack(pady=(0, 20))

        # Main Card Frame
        self.card_frame = ctk.CTkFrame(self, corner_radius=10)
        self.card_frame.pack(padx=30, pady=10, fill="both", expand=True)

        # Device Selection Section
        self.device_label = ctk.CTkLabel(
            self.card_frame,
            text="Input Microphone Device:",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.device_label.pack(anchor="w", padx=25, pady=(20, 5))

        # Retrieve available input devices
        self.device_names, self.device_indices = self.get_input_devices()

        self.device_dropdown = ctk.CTkOptionMenu(
            self.card_frame,
            values=self.device_names if self.device_names else ["No Microphones Found"],
            command=self.on_device_selected,
            width=500
        )
        self.device_dropdown.pack(padx=25, pady=(0, 15))

        # Set default selection
        if self.device_names:
            self.device_dropdown.set(self.device_names[0])
            self.selected_device_index = self.device_indices[0]

        # Audio Meter Section
        self.meter_label = ctk.CTkLabel(
            self.card_frame,
            text="Live Microphone Level:",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.meter_label.pack(anchor="w", padx=25, pady=(10, 5))

        # Visual Level Bar
        self.level_bar = ctk.CTkProgressBar(self.card_frame, width=500, height=18)
        self.level_bar.set(0.0)
        self.level_bar.pack(padx=25, pady=(5, 10))

        # Status text for volume feedback
        self.status_label = ctk.CTkLabel(
            self.card_frame,
            text="Click 'Test Microphone' and speak into your mic.",
            font=ctk.CTkFont(size=12),
            text_color="gray60"
        )
        self.status_label.pack(padx=25, pady=(0, 15))

        # Controls Button Row
        self.btn_frame = ctk.CTkFrame(self.card_frame, fg_color="transparent")
        self.btn_frame.pack(padx=25, pady=(10, 20), fill="x")

        self.test_button = ctk.CTkButton(
            self.btn_frame,
            text="Test Microphone",
            command=self.toggle_mic_test,
            width=180
        )
        self.test_button.pack(side="left")

        self.refresh_button = ctk.CTkButton(
            self.btn_frame,
            text="Refresh Devices",
            command=self.refresh_devices,
            fg_color="gray30",
            hover_color="gray40",
            width=140
        )
        self.refresh_button.pack(side="left", padx=10)

        # Footer Actions
        self.continue_button = ctk.CTkButton(
            self,
            text="Next: Record Voiceprint (Phase 4)",
            state="disabled",
            height=40,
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
                # Deduplicate identical names across host APIs for cleaner display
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
        self.status_label.configure(text="Listening... Speak normally to observe level.")

        def audio_callback(indata, frames, time_info, status):
            if not self.is_monitoring:
                return
            # Calculate Root Mean Square (RMS) volume amplitude
            rms = np.sqrt(np.mean(indata**2))
            # Normalize to 0.0 - 1.0 range with gain multiplier
            normalized_level = min(1.0, float(rms * 12.0))
            # Safely schedule UI update on main thread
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
            self.status_label.configure(text=f"Error accessing microphone: {str(e)}")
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
        self.status_label.configure(text="Microphone test stopped.")

    def on_closing(self):
        """Cleanup audio resources on window close."""
        self.stop_mic_test()
        self.destroy()


if __name__ == "__main__":
    app = EnrollmentApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
