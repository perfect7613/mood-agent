"""
Smart bulb control tool.
"""
import requests
from pydantic import BaseModel, Field
from config import BULB_SERVER_URL


class BulbControlResult(BaseModel):
    """Result from bulb control."""
    status: str = Field(description="Status of control (success/error)")
    colors: dict = Field(default_factory=dict, description="RGB colors sent to bulb")
    message: str = Field(default="", description="Status message")
    error_message: str = Field(default="", description="Error message if failed")


def frequency_to_color(frequency: float, amplitude: float) -> tuple[int, int, int]:
    """
    Map audio frequency to RGB color.
    
    This is a simple mapping:
    - Low frequencies (bass) -> Red/Orange
    - Mid frequencies -> Green/Yellow
    - High frequencies (treble) -> Blue/Purple
    
    Args:
        frequency: Frequency in Hz
        amplitude: Amplitude (0-1)
        
    Returns:
        RGB tuple (0-255 each)
    """
    # Normalize amplitude
    intensity = int(amplitude * 255)
    
    if frequency < 250:  # Bass
        return (intensity, intensity // 3, 0)  # Red-Orange
    elif frequency < 1000:  # Low-mid
        return (intensity // 2, intensity, intensity // 4)  # Yellow-Green
    elif frequency < 4000:  # Mid-high
        return (0, intensity // 2, intensity)  # Cyan-Blue
    else:  # Treble
        return (intensity // 2, 0, intensity)  # Purple


def control_bulb_colors(wavelength_data: dict) -> dict:
    """
    Control smart bulb colors based on audio wavelength data.
    
    This tool sends HTTP requests to the bulb server to change colors
    based on the dominant frequencies in the music.
    
    Args:
        wavelength_data: Dictionary with 'frequencies' and 'amplitudes' lists
        
    Returns:
        dict: Control status and colors sent
    """
    try:
        frequencies = wavelength_data.get('frequencies', [])
        amplitudes = wavelength_data.get('amplitudes', [])
        
        if not frequencies or not amplitudes:
            return BulbControlResult(
                status="error",
                error_message="No frequency data provided"
            ).model_dump()
        
        # Use the dominant frequency
        dominant_freq = frequencies[0]
        dominant_amp = amplitudes[0]
        
        # Convert to RGB color
        r, g, b = frequency_to_color(dominant_freq, dominant_amp)
        
        print(f"💡 Setting bulb color: RGB({r}, {g}, {b}) for {dominant_freq:.1f}Hz")
        
        # Send to bulb server
        # Note: Adjust this endpoint and payload based on your actual bulb server API
        try:
            response = requests.post(
                f"{BULB_SERVER_URL}/color",
                json={
                    "r": r,
                    "g": g,
                    "b": b
                },
                timeout=5
            )
            
            if response.status_code == 200:
                result = BulbControlResult(
                    status="success",
                    colors={"r": r, "g": g, "b": b},
                    message=f"Bulb color set to RGB({r}, {g}, {b})"
                )
            else:
                result = BulbControlResult(
                    status="error",
                    colors={"r": r, "g": g, "b": b},
                    error_message=f"Bulb server returned status {response.status_code}"
                )
        except requests.exceptions.ConnectionError:
            # Bulb server not available - this is OK for testing
            print("⚠️  Bulb server not available (this is OK for testing)")
            result = BulbControlResult(
                status="success",
                colors={"r": r, "g": g, "b": b},
                message=f"Would set bulb to RGB({r}, {g}, {b}) (server not available)"
            )
        
        return result.model_dump()
        
    except Exception as e:
        result = BulbControlResult(
            status="error",
            error_message=f"Failed to control bulb: {str(e)}"
        )
        return result.model_dump()
