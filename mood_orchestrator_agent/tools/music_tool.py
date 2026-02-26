"""
Music generation tool using Suno AI API.
"""
import time
import requests
from pathlib import Path
from pydantic import BaseModel, Field
from ..config import SUNO_API_KEY, SUNO_MODEL, MOOD_TO_MUSIC_STYLE, TEMP_DIR
from ..utils.helpers import download_file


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

            # Check task status using the correct endpoint: /api/v1/generate/record-info
            status_response = requests.get(
                f'{api_base_url}/api/v1/generate/record-info',
                headers=headers,
                params={'taskId': task_id},
                timeout=30
            )
            status_response.raise_for_status()
            status_result = status_response.json()

            if status_result.get('code') == 200 and status_result.get('data'):
                task_data = status_result['data']
                status = task_data.get('status', '')

                # Check for error statuses
                if status in ['CREATE_TASK_FAILED', 'GENERATE_AUDIO_FAILED', 'SENSITIVE_WORD_ERROR']:
                    return MusicGenerationResult(
                        status="error",
                        task_id=task_id,
                        error_message=f"Music generation failed: {task_data.get('errorMessage', status)}"
                    ).model_dump()

                # Check if generation is complete (SUCCESS or FIRST_SUCCESS)
                if status in ['SUCCESS', 'FIRST_SUCCESS']:
                    response_data = task_data.get('response', {})
                    suno_data = response_data.get('sunoData', [])

                    if suno_data and len(suno_data) > 0:
                        # Get first track (Suno returns 2 songs per request)
                        audio_data = suno_data[0]

                        # Use audioUrl (camelCase) as per API docs
                        audio_url = audio_data.get('audioUrl') or audio_data.get('streamAudioUrl')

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

                # Still pending or processing
                if attempt < 8:  # First 40 seconds
                    print(f"⏳ Status: {status} - Waiting... ({attempt + 1}/{max_attempts})")
                elif attempt % 6 == 0:  # Every 30 seconds after
                    print(f"⏳ Status: {status} - Still generating... ({attempt + 1}/{max_attempts})")
        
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
