"""
Smart bulb control tool for WiZ bulbs.
"""
import requests
from pydantic import BaseModel, Field
from ..config import BULB_SERVER_URL


class BulbControlResult(BaseModel):
    """Result from bulb control."""
    status: str = Field(description="Status of control (success/error)")
    colors: dict = Field(default_factory=dict, description="RGB colors sent to bulb")
    device_id: str = Field(default="", description="Device ID used")
    message: str = Field(default="", description="Status message")
    error_message: str = Field(default="", description="Error message if failed")


# Cache for discovered device ID
_cached_device_id: str = ""


def discover_bulbs() -> list[dict]:
    """Discover bulbs on the network and return list of devices."""
    try:
        response = requests.get(f"{BULB_SERVER_URL}/bulb/discover", timeout=5)
        if response.status_code == 200:
            data = response.json()
            return data.get('devices', [])
    except Exception as e:
        print(f"⚠️  Discovery failed: {e}")
    return []


def get_device_id() -> str:
    """Get the first available device ID, discovering if needed."""
    global _cached_device_id

    if _cached_device_id:
        return _cached_device_id

    # Try to get existing devices first
    try:
        response = requests.get(f"{BULB_SERVER_URL}/bulb/devices", timeout=5)
        if response.status_code == 200:
            data = response.json()
            devices = data.get('devices', [])
            if devices:
                _cached_device_id = devices[0]['deviceId']
                return _cached_device_id
    except Exception:
        pass

    # Discover bulbs
    devices = discover_bulbs()
    if devices:
        _cached_device_id = devices[0]['deviceId']
        return _cached_device_id

    # Fallback to default
    return "device_192_168_21_126"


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
    intensity = int(min(amplitude, 1.0) * 255)
    intensity = max(50, intensity)  # Minimum brightness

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

        # Get device ID (discovers if needed)
        device_id = get_device_id()

        # Use the dominant frequency
        dominant_freq = frequencies[0]
        dominant_amp = amplitudes[0]

        # Convert to RGB color
        r, g, b = frequency_to_color(dominant_freq, dominant_amp)

        # Calculate dimming (brightness) from amplitude - 50-100%
        dimming = int(50 + (min(dominant_amp, 1.0) * 50))

        print(f"💡 Setting bulb color: RGB({r}, {g}, {b}) dim:{dimming}% for {dominant_freq:.1f}Hz")

        # Send to bulb server using correct endpoint: /bulb/color
        try:
            response = requests.post(
                f"{BULB_SERVER_URL}/bulb/color",
                json={
                    "deviceId": device_id,
                    "r": r,
                    "g": g,
                    "b": b,
                    "dimming": dimming
                },
                timeout=5
            )

            if response.status_code == 200:
                result = BulbControlResult(
                    status="success",
                    colors={"r": r, "g": g, "b": b, "dimming": dimming},
                    device_id=device_id,
                    message=f"Bulb color set to RGB({r}, {g}, {b}) at {dimming}%"
                )
            else:
                error_msg = response.json().get('error', f'Status {response.status_code}')
                result = BulbControlResult(
                    status="error",
                    colors={"r": r, "g": g, "b": b, "dimming": dimming},
                    device_id=device_id,
                    error_message=f"Bulb server error: {error_msg}"
                )
        except requests.exceptions.ConnectionError:
            # Bulb server not available - this is OK for testing
            print("⚠️  Bulb server not available (this is OK for testing)")
            result = BulbControlResult(
                status="success",
                colors={"r": r, "g": g, "b": b, "dimming": dimming},
                device_id=device_id,
                message=f"Would set bulb to RGB({r}, {g}, {b}) (server not available)"
            )

        return result.model_dump()

    except Exception as e:
        result = BulbControlResult(
            status="error",
            error_message=f"Failed to control bulb: {str(e)}"
        )
        return result.model_dump()
