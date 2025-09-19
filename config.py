#!/usr/bin/env python3
"""
Configuration file for API keys and settings
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Environment Variables Configuration
# Create a .env file in the project root with the following variables:
# GOOGLE_API_KEY=your_google_api_key_here
# TIKTOK_API_KEY=your_tiktok_api_key_here (optional, has default)
# TIKTOK_API_HOST=your_tiktok_api_host_here (optional, has default)
# MAX_VIDEOS_PER_KEYWORD=100 (optional, has default)
# MAX_WORKERS=5 (optional, has default)

# TikTok API Configuration
TIKTOK_API_KEY = os.getenv("TIKTOK_API_KEY", "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a")
TIKTOK_API_HOST = os.getenv("TIKTOK_API_HOST", "tiktok-api23.p.rapidapi.com")

# Google API Configuration
# Get your API key from: https://makersuite.google.com/app/apikey
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "your_google_api_key_here")

# Processing Configuration
MAX_VIDEOS_PER_KEYWORD = int(os.getenv("MAX_VIDEOS_PER_KEYWORD", "2"))
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "5"))

# Directory Configuration
OUTPUT_DIR = "static/inspirations"
VIDEO_CACHE_DIR = "tmp/tiktok_videos"
PROMPTED_OUTPUT_DIR = "static/prompted_inspirations"

# Google AI Prompt Configuration
GOOGLE_AI_PROMPT_TEMPLATE = """
Analyze this image and create a detailed, creative prompt that describes the visual content.

IMPORTANT REQUIREMENTS:
1. Focus ONLY on the visual elements, composition, style, mood, and artistic qualities
2. EXCLUDE any text, captions, watermarks, or video-related elements
3. Create a prompt suitable for AI image generation
4. Be descriptive about colors, lighting, perspective, and artistic style
5. If there are people, describe their appearance, poses, and expressions
6. If there are objects or scenes, describe them in detail

The prompt should be clean and ready for use in AI image generation tools.
"""
