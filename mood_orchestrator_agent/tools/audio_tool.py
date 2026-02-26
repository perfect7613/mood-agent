"""
Audio playback and analysis tools.
"""
import pygame
import numpy as np
from pathlib import Path
from pydantic import BaseModel, Field
from scipy.io import wavfile
from scipy import signal


class AudioPlaybackResult(BaseModel):
    """Result from audio playback."""
    status: str = Field(description="Status of playback (success/error)")
    message: str = Field(default="", description="Status message")
    error_message: str = Field(default="", description="Error message if failed")


class AudioAnalysisResult(BaseModel):
    """Result from audio analysis."""
    status: str = Field(description="Status of analysis (success/error)")
    frequencies: list[float] = Field(default_factory=list, description="Dominant frequencies in Hz")
    amplitudes: list[float] = Field(default_factory=list, description="Amplitudes for each frequency")
    dominant_freq: float = Field(default=0.0, description="Most dominant frequency")
    error_message: str = Field(default="", description="Error message if failed")


def play_music(file_path: str) -> dict:
    """
    Play the generated music file.
    
    This tool plays the music file using pygame mixer. It starts playback
    and returns immediately (non-blocking).
    
    Args:
        file_path: Path to the music file to play
        
    Returns:
        dict: Playback status
    """
    try:
        music_file = Path(file_path)
        if not music_file.exists():
            return AudioPlaybackResult(
                status="error",
                error_message=f"Music file not found: {file_path}"
            ).model_dump()
        
        # Initialize pygame mixer if not already initialized
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        
        # Load and play music
        pygame.mixer.music.load(str(music_file))
        pygame.mixer.music.play()
        
        print(f"🎵 Now playing: {music_file.name}")
        
        result = AudioPlaybackResult(
            status="success",
            message=f"Playing {music_file.name}"
        )
        return result.model_dump()
        
    except Exception as e:
        result = AudioPlaybackResult(
            status="error",
            error_message=f"Failed to play music: {str(e)}"
        )
        return result.model_dump()


def analyze_audio_wavelengths(file_path: str) -> dict:
    """
    Analyze audio file to extract frequency/wavelength data.
    
    This tool performs FFT (Fast Fourier Transform) analysis on the audio
    to extract dominant frequencies and their amplitudes, which can be used
    to control bulb colors.
    
    Args:
        file_path: Path to the audio file to analyze
        
    Returns:
        dict: Analysis result with frequencies and amplitudes
    """
    try:
        audio_file = Path(file_path)
        if not audio_file.exists():
            return AudioAnalysisResult(
                status="error",
                error_message=f"Audio file not found: {file_path}"
            ).model_dump()
        
        # Read audio file
        if audio_file.suffix == '.wav':
            sample_rate, audio_data = wavfile.read(str(audio_file))
        else:
            # For MP3, we'll do a simpler analysis
            # In a real implementation, you'd use librosa or pydub
            print("⚠️  MP3 analysis is simplified. Using default frequency bands.")
            result = AudioAnalysisResult(
                status="success",
                frequencies=[100.0, 500.0, 2000.0, 8000.0],  # Bass, Mid-low, Mid-high, Treble
                amplitudes=[0.7, 0.8, 0.6, 0.5],
                dominant_freq=500.0
            )
            return result.model_dump()
        
        # Convert to mono if stereo
        if len(audio_data.shape) > 1:
            audio_data = audio_data.mean(axis=1)
        
        # Take a sample from the middle of the audio
        sample_length = min(len(audio_data), sample_rate * 2)  # 2 seconds
        start_idx = len(audio_data) // 2
        audio_sample = audio_data[start_idx:start_idx + sample_length]
        
        # Perform FFT
        fft_result = np.fft.fft(audio_sample)
        fft_freq = np.fft.fftfreq(len(audio_sample), 1/sample_rate)
        
        # Get positive frequencies only
        positive_freq_idx = fft_freq > 0
        frequencies = fft_freq[positive_freq_idx]
        amplitudes = np.abs(fft_result[positive_freq_idx])
        
        # Find top 5 dominant frequencies
        top_indices = np.argsort(amplitudes)[-5:][::-1]
        top_frequencies = frequencies[top_indices].tolist()
        top_amplitudes = (amplitudes[top_indices] / amplitudes.max()).tolist()  # Normalize
        
        dominant_freq = top_frequencies[0] if top_frequencies else 0.0
        
        print(f"🎼 Dominant frequencies: {[f'{f:.1f}Hz' for f in top_frequencies[:3]]}")
        
        result = AudioAnalysisResult(
            status="success",
            frequencies=top_frequencies,
            amplitudes=top_amplitudes,
            dominant_freq=dominant_freq
        )
        return result.model_dump()
        
    except Exception as e:
        result = AudioAnalysisResult(
            status="error",
            error_message=f"Failed to analyze audio: {str(e)}"
        )
        return result.model_dump()
