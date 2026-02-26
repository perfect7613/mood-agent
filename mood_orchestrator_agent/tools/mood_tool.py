"""
Mood detection tool using Gemini's multimodal capabilities.
"""
from pathlib import Path
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from ..config import GEMINI_API_KEY


class MoodAnalysisResult(BaseModel):
    """Result from mood analysis."""
    status: str = Field(description="Status of the analysis (success/error)")
    transcription: str = Field(default="", description="Transcribed text from audio")
    mood: str = Field(default="", description="Detected mood (happy/sad/calm/energetic/angry)")
    confidence: float = Field(default=0.0, description="Confidence score (0-1)")
    reasoning: str = Field(default="", description="Explanation of mood detection")
    error_message: str = Field(default="", description="Error message if failed")


def transcribe_and_analyze_mood(audio_file_path: str) -> dict:
    """
    Transcribe audio and analyze mood from speech using Gemini's multimodal capabilities.
    
    This tool uses Google's Gemini API to process audio input, transcribe the speech,
    and analyze the mood based on both the content and vocal characteristics like tone,
    pitch, and energy.
    
    Args:
        audio_file_path: Path to the audio file to analyze
        
    Returns:
        dict: Analysis result with transcription, mood, confidence, and reasoning
    """
    try:
        # Initialize Gemini client
        client = genai.Client(api_key=GEMINI_API_KEY)
        
        # Read audio file
        audio_path = Path(audio_file_path)
        if not audio_path.exists():
            return MoodAnalysisResult(
                status="error",
                error_message=f"Audio file not found: {audio_file_path}"
            ).model_dump()
        
        with open(audio_path, 'rb') as f:
            audio_bytes = f.read()
        
        # Create audio part for Gemini
        audio_part = types.Part.from_bytes(
            data=audio_bytes,
            mime_type='audio/wav'
        )
        
        # Prompt for mood analysis
        prompt = """Analyze this audio recording and:
1. Transcribe exactly what the person said
2. Detect their mood based on:
   - The words they used
   - Their tone of voice
   - Their vocal energy and pitch
   - Any emotional indicators in their speech

Classify the mood as one of: happy, sad, calm, energetic, angry

Respond in this exact JSON format:
{
    "transcription": "exact words spoken",
    "mood": "detected_mood",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation of why you detected this mood"
}"""
        
        # Call Gemini API
        response = client.models.generate_content(
            model='gemini-flash-latest',
            contents=[audio_part, prompt]
        )
        
        # Parse response
        response_text = response.text.strip()
        
        # Extract JSON from response (handle markdown code blocks)
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0].strip()
        
        # Parse JSON
        import json
        result_data = json.loads(response_text)
        
        result = MoodAnalysisResult(
            status="success",
            transcription=result_data.get("transcription", ""),
            mood=result_data.get("mood", "calm").lower(),
            confidence=float(result_data.get("confidence", 0.5)),
            reasoning=result_data.get("reasoning", "")
        )
        
        print(f"📝 Transcription: {result.transcription}")
        print(f"😊 Detected Mood: {result.mood} (confidence: {result.confidence:.2f})")
        print(f"💭 Reasoning: {result.reasoning}")
        
        return result.model_dump()
        
    except Exception as e:
        result = MoodAnalysisResult(
            status="error",
            error_message=f"Failed to analyze mood: {str(e)}"
        )
        return result.model_dump()
