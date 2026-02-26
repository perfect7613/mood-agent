"""
Music generation tool using Suno AI API.
"""
import time
import requests
from pathlib import Path
from pydantic import BaseModel, Field
from config import SUNO_API_KEY, SUNO_MODEL, MOOD_TO_MUSIC_STYLE, TEMP_DIR
from utils.helpers import download_file


class MusicGenerationResult(BaseModel):
    """Result from music generation."""
    status: str = Field(description="Status of generation (success/error)")
    file_path: str = Field(default="", description="Path to the generated music file")
    task_id: str = Field(default="", description="Suno task ID")
    title: str = Field(default="", description="Title of the generated music")
    duration: float = Field(default=0.0, description="Duration in seconds")
    audio_url: str = Field(default="", description="URL to the audio file")
    error_message: str = Field(default="", description="Error message if failed")


def generate_music(mood: str, description: str = "") -> dict:
    """
    Generate music based on detected mood using Suno AI API.
    
    This tool creates custom music that matches the user's emotional state by
    sending a prompt to Suno AI and polling until the generation is complete.
    
    Args:
        mood: The detected mood (happy/sad/calm/energetic/angry)
        description: Additional description for music generation
        
    Returns:
        dict: Generation result with file path, task ID, and metadata
    """
    try:
        # Get music style for mood
        style = MOOD_TO_MUSIC_STYLE.get(mood.lower(), MOOD_TO_MUSIC_STYLE["calm"])
        
        # Combine with user description if provided
        if description:
            prompt = f"{style}. {description}"
        else:
            prompt = style
        
        # Ensure prompt is within 500 character limit for non-custom mode
        if len(prompt) > 500:
            prompt = prompt[:497] + "..."
        
        print(f"🎵 Generating music for mood: {mood}")
        print(f"📝 Prompt: {prompt}")
        
        # Prepare API request - Using correct Suno API endpoint
        headers = {
            'Authorization': f'Bearer {SUNO_API_KEY}',
            'Content-Type': 'application/json'
        }
        
        # Using Non-custom Mode (customMode: false) as recommended for simplicity
        # In non-custom mode, only prompt is required
        data = {
            'prompt': prompt,
            'customMode': False,
            'instrumental': True,  # Instrumental music (no vocals)
            'model': SUNO_MODEL,
            'callBackUrl': 'https://example.com/callback'  # Required parameter
        }
        
        # Generate music using correct API endpoint
        api_base_url = 'https://api.sunoapi.org'
        response = requests.post(
            f'{api_base_url}/api/v1/generate',
            headers=headers,
            json=data,
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        
        if result.get('code') != 200:
            return MusicGenerationResult(
                status="error",
                error_message=f"Suno API error: {result.get('msg', 'Unknown error')}"
            ).model_dump()
        
        task_id = result['data']['taskId']
        print(f"⏳ Task created: {task_id}. Waiting for generation...")
        print(f"   Note: Stream URL available in 30-40s, full download in 2-3 minutes")
        
        # Poll for completion (max 4 minutes for full quality)
        max_attempts = 48  # 48 * 5 seconds = 4 minutes
        for attempt in range(max_attempts):
            time.sleep(5)
            
            # Check task status using the query endpoint
            status_response = requests.get(
                f'{api_base_url}/api/v1/query',
                headers=headers,
                params={'taskId': task_id},
                timeout=30
            )
            status_response.raise_for_status()
            status_result = status_response.json()
            
            if status_result.get('code') == 200 and status_result.get('data'):
                task_data = status_result['data']
                
                # Check if we have any audio data (even if still processing)
                if isinstance(task_data, dict) and task_data.get('data'):
                    audio_list = task_data['data']
                    if audio_list and len(audio_list) > 0:
                        # Get first track (Suno returns 2 songs per request)
                        audio_data = audio_list[0]
                        
                        # Try to get downloadable URL first, fallback to stream URL
                        audio_url = audio_data.get('audio_url') or audio_data.get('stream_audio_url')
                        
                        if audio_url:
                            # Download the music file
                            output_file = TEMP_DIR / f"generated_music_{mood}.mp3"
                            
                            if download_file(audio_url, output_file):
                                print(f"✓ Music generated successfully!")
                                
                                result = MusicGenerationResult(
                                    status="success",
                                    file_path=str(output_file),
                                    task_id=task_id,
                                    title=audio_data.get('title', f'{mood.capitalize()} Music'),
                                    duration=audio_data.get('duration', 0),
                                    audio_url=audio_url
                                )
                                return result.model_dump()
                        else:
                            # Still generating, continue polling
                            if attempt < 8:  # First 40 seconds
                                print(f"⏳ Waiting for stream URL... ({attempt + 1}/{max_attempts})")
                            elif attempt % 6 == 0:  # Every 30 seconds after
                                print(f"⏳ Still generating... ({attempt + 1}/{max_attempts})")
                
                # Check for error status
                if isinstance(task_data, dict) and task_data.get('status') == 'error':
                    return MusicGenerationResult(
                        status="error",
                        task_id=task_id,
                        error_message="Music generation failed"
                    ).model_dump()
            
            # Only print progress periodically to avoid spam
            if attempt == 0 or (attempt + 1) % 6 == 0:
                print(f"⏳ Generating... ({attempt + 1}/{max_attempts})")
        
        return MusicGenerationResult(
            status="error",
            task_id=task_id,
            error_message="Music generation timed out after 4 minutes"
        ).model_dump()
        
    except Exception as e:
        result = MusicGenerationResult(
            status="error",
            error_message=f"Failed to generate music: {str(e)}"
        )
        return result.model_dump()
