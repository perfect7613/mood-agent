"""
Voice recording tool for capturing audio from microphone.
"""
import sounddevice as sd
import scipy.io.wavfile as wavfile
from pathlib import Path
from pydantic import BaseModel, Field
from ..config import AUDIO_SAMPLE_RATE, AUDIO_CHANNELS, RECORDING_DURATION, TEMP_DIR


class VoiceRecordingResult(BaseModel):
    """Result from voice recording."""
    status: str = Field(description="Status of the recording (success/error)")
    audio_file: str = Field(default="", description="Path to the recorded audio file")
    duration: float = Field(default=0.0, description="Duration of the recording in seconds")
    error_message: str = Field(default="", description="Error message if failed")


def record_voice_input(duration_seconds: int = RECORDING_DURATION) -> dict:
    """
    Record audio from the user's microphone.
    
    This tool captures audio input from the microphone for a specified duration
    and saves it to a temporary WAV file for further processing.
    
    Args:
        duration_seconds: Duration to record in seconds (default: 5)
        
    Returns:
        dict: Recording result with status, file path, and duration
    """
    try:
        print(f"🎤 Recording for {duration_seconds} seconds... Speak now!")
        
        # Record audio
        recording = sd.rec(
            int(duration_seconds * AUDIO_SAMPLE_RATE),
            samplerate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
            dtype='int16'
        )
        sd.wait()  # Wait until recording is finished
        
        print("✓ Recording complete!")
        
        # Save to file
        output_file = TEMP_DIR / "voice_input.wav"
        wavfile.write(str(output_file), AUDIO_SAMPLE_RATE, recording)
        
        result = VoiceRecordingResult(
            status="success",
            audio_file=str(output_file),
            duration=duration_seconds
        )
        
        return result.model_dump()
        
    except Exception as e:
        result = VoiceRecordingResult(
            status="error",
            error_message=f"Failed to record audio: {str(e)}"
        )
        return result.model_dump()
