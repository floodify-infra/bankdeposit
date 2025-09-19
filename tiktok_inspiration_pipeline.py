#!/usr/bin/env python3
"""
TikTok Inspiration Pipeline - Combined Script
This script combines find_inspirations.py and generate_overlays.py functionality:

1. Scrape TikTok videos under listed keywords
2. Take a picture of every 30th frame
3. Describe the image in a nano-banana ready prompt (creative prodigy 7th grader style)
4. Generate the image using just the prompt from (3)
5. Upload the image to blob
6. Store the overlay into overlays making the duration = 60s and writing the prompt, image description, blob link, width, height, etc.
7. Add to overlay_tags the overlay_id and tag_id = 5808
"""

import http.client
import ssl
import json
import os
import time
import cv2
import requests
from urllib.parse import urlparse
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import google.generativeai as genai
from google import genai as genai_client
from PIL import Image
import base64
import io
from datetime import datetime
import signal
import time
import sys
import logging
from dotenv import load_dotenv

# Database and Azure imports
try:
    from azure.storage.blob import BlobServiceClient
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False
    print("⚠️ Azure SDK not available - blob uploads will be skipped")

try:
    import pymysql
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False
    print("⚠️ MySQL driver not available - database operations will be skipped")

# Create SSL context that doesn't verify certificates (for development/testing)
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('tiktok_pipeline.log'),
        logging.StreamHandler()
    ]
)

# Configuration from environment variables
MAX_VIDEOS_PER_KEYWORD = int(os.getenv("MAX_VIDEOS_PER_KEYWORD", "100"))  # Reduced for testing
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "3"))  # Reduced to prevent database connection overload
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "static/inspirations")
VIDEO_CACHE_DIR = os.getenv("VIDEO_CACHE_DIR", "tmp/tiktok_videos")
PROMPTED_OUTPUT_DIR = os.getenv("PROMPTED_OUTPUT_DIR", "static/prompted_inspirations")

# Rate limiting configuration
MAX_IMAGES_PER_MINUTE = int(os.getenv("MAX_IMAGES_PER_MINUTE", "15"))  # 15 images per minute
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "your_google_api_key_here")
TIKTOK_API_KEY = os.getenv("TIKTOK_API_KEY", "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a")
TIKTOK_API_HOST = os.getenv("TIKTOK_API_HOST", "tiktok-api23.p.rapidapi.com")

# Database and Azure Configuration
MYSQL_HOST = os.getenv("MYSQL_HOST")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE")
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_SSL = os.getenv("MYSQL_SSL", "/Users/joe/desktop/ssl_certificate.pem")

AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
AZURE_BLOB_CONTAINER = os.getenv("AZURE_BLOB_CONTAINER")

# Frame extraction configuration
FRAME_INTERVAL = 15  # Extract every 30th frame

# Ensure output directories exist
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(VIDEO_CACHE_DIR, exist_ok=True)
os.makedirs(PROMPTED_OUTPUT_DIR, exist_ok=True)

# Google API Configuration
print(f"🔍 DEBUG: GOOGLE_API_KEY value: {GOOGLE_API_KEY[:10]}..." if GOOGLE_API_KEY != "your_google_api_key_here" else "🔍 DEBUG: GOOGLE_API_KEY not set")

if GOOGLE_API_KEY != "your_google_api_key_here":
    try:
        print("🔍 DEBUG: Configuring Google AI...")
        genai.configure(api_key=GOOGLE_API_KEY)
        print("🔍 DEBUG: Google AI configured successfully")
        
        # Initialize Gemini models for both text and image generation
        print("🔍 DEBUG: Initializing text model (gemini-1.5-pro)...")
        model = genai.GenerativeModel('gemini-1.5-pro')  # For text generation
        print("🔍 DEBUG: Text model initialized successfully")
        
        print("🔍 DEBUG: Initializing image model (gemini-1.5-pro)...")
        image_model = genai.GenerativeModel('gemini-1.5-pro')  # For image generation
        print("🔍 DEBUG: Image model initialized successfully")
        
        print("✅ Google AI API configured for both text and image generation")
    except Exception as e:
        print(f"❌ ERROR initializing Google AI models: {e}")
        import traceback
        traceback.print_exc()
        model = None
        image_model = None
else:
    print("⚠️  Google API key not configured - AI prompt generation will be skipped")
    model = None
    image_model = None

# Initialize Azure connections
azure_client = None

# Rate limiter for image generation (15 images per minute = 4 seconds between requests)
class RateLimiter:
    def __init__(self, max_requests=15, time_window=60):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = []
        self.lock = threading.Lock()
    
    def wait_if_needed(self):
        with self.lock:
            now = time.time()
            # Remove requests older than the time window
            self.requests = [req_time for req_time in self.requests if now - req_time < self.time_window]
            
            if len(self.requests) >= self.max_requests:
                # Calculate how long to wait
                oldest_request = min(self.requests)
                wait_time = self.time_window - (now - oldest_request) + 1  # Add 1 second buffer
                if wait_time > 0:
                    print(f"⏳ Rate limit reached ({len(self.requests)}/{self.max_requests} requests in last {self.time_window}s). Waiting {wait_time:.1f} seconds...")
                    time.sleep(wait_time)
                    # Update the list after waiting
                    now = time.time()
                    self.requests = [req_time for req_time in self.requests if now - req_time < self.time_window]
            else:
                print(f"🔄 Rate limit status: {len(self.requests)}/{self.max_requests} requests in last {self.time_window}s")
            
            # Record this request
            self.requests.append(now)

# Global rate limiter instance
image_rate_limiter = RateLimiter(max_requests=MAX_IMAGES_PER_MINUTE, time_window=60)

# Thread-local storage for database connections
thread_local = threading.local()

def get_db_connection():
    """Get a database connection for the current thread"""
    if not MYSQL_AVAILABLE:
        return None
    
    if not all([MYSQL_HOST, MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD]):
        return None
    
    # Check if this thread already has a connection
    if hasattr(thread_local, 'db_connection') and thread_local.db_connection:
        try:
            # Test the connection
            cursor = thread_local.db_connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            return thread_local.db_connection
        except:
            # Connection is dead, close it
            try:
                thread_local.db_connection.close()
            except:
                pass
            thread_local.db_connection = None
    
    # Create new connection for this thread
    try:
        connection_params = {
            'host': MYSQL_HOST,
            'database': MYSQL_DATABASE,
            'user': MYSQL_USER,
            'password': MYSQL_PASSWORD,
            'charset': 'utf8mb4',
            'autocommit': False,
            'connect_timeout': 10,
            'read_timeout': 10,
            'write_timeout': 10,
            'max_allowed_packet': 16777216,
        }
        
        # Add SSL if certificate exists
        if MYSQL_SSL and os.path.exists(MYSQL_SSL):
            # Create a more permissive SSL context for self-signed certificates
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            ssl_context.load_verify_locations(MYSQL_SSL)
            connection_params['ssl'] = ssl_context
        
        thread_local.db_connection = pymysql.connect(**connection_params)
        print(f"✅ Database connection created for thread {threading.current_thread().name}")
        return thread_local.db_connection
        
    except Exception as e:
        print(f"❌ Database connection failed for thread {threading.current_thread().name}: {e}")
        thread_local.db_connection = None
        return None

def close_db_connection():
    """Close the database connection for the current thread"""
    if hasattr(thread_local, 'db_connection') and thread_local.db_connection:
        try:
            thread_local.db_connection.close()
            print(f"✅ Database connection closed for thread {threading.current_thread().name}")
        except:
            pass
        thread_local.db_connection = None

def init_azure():
    """Initialize Azure Blob Storage client"""
    global azure_client
    
    if not AZURE_AVAILABLE:
        print("⚠️ Azure SDK not available - blob uploads will be skipped")
        return False
    
    if not AZURE_STORAGE_CONNECTION_STRING or not AZURE_BLOB_CONTAINER:
        print("⚠️ Azure environment variables not found - blob uploads will be skipped")
        return False
    
    try:
        azure_client = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
        # Test connection
        azure_client.get_container_client(AZURE_BLOB_CONTAINER).get_container_properties()
        print("✅ Azure Blob Storage initialized")
        return True
    except Exception as e:
        print(f"❌ Azure initialization failed: {e}")
        azure_client = None
        return False

def upload_to_azure(file_path, inspiration_name, filename):
    """Upload file to Azure Blob Storage"""
    if not azure_client:
        print("⚠️ Azure not available - skipping blob upload")
        return None
    
    try:
        # Create blob path
        blob_path = f"static/prompted_inspirations/{inspiration_name}/{filename}"
        
        # Get blob client
        blob_client = azure_client.get_blob_client(
            container=AZURE_BLOB_CONTAINER,
            blob=blob_path
        )
        
        # Upload file
        with open(file_path, 'rb') as data:
            blob_client.upload_blob(data, overwrite=True)
        
        # Return the full blob URL with proper URL encoding
        from urllib.parse import quote
        encoded_blob_path = quote(blob_path, safe='/')
        blob_url = f"https://{azure_client.account_name}.blob.core.windows.net/{AZURE_BLOB_CONTAINER}/{encoded_blob_path}"
        print(f"✅ Uploaded to Azure: {blob_url}")
        return blob_url
        
    except Exception as e:
        print(f"❌ Error uploading to Azure: {e}")
        return None

def download_video(video_url, video_id, keyword, max_retries=2):
    """Download a single video using the TikTok API and return the file path"""
    for attempt in range(max_retries):
        try:
            # Use API download directly since it's more reliable than direct download
            print(f"Using API download for video {video_id}, attempt {attempt + 1}")
            
            conn = http.client.HTTPSConnection("tiktok-api23.p.rapidapi.com", context=ssl_context)
            api_headers = {
                'x-rapidapi-key': "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a",
                'x-rapidapi-host': "tiktok-api23.p.rapidapi.com"
            }
            
            # Try to construct a share URL from the video ID
            share_url = f"https://www.tiktok.com/@user/video/{video_id}"
            encoded_url = requests.utils.quote(share_url, safe='')
            download_url = f"/api/download/video?url={encoded_url}"
            
            conn.request("GET", download_url, headers=api_headers)
            res = conn.getresponse()
            
            if res.status == 200:
                data = res.read()
                try:
                    response_json = json.loads(data.decode('utf-8'))
                    
                    if 'play' in response_json:
                        download_link = response_json['play']
                        
                        if download_link:
                            video_response = requests.get(download_link, stream=True, timeout=30)
                            if video_response.status_code == 200:
                                video_filename = f"{keyword}_{video_id}.mp4"
                                video_path = os.path.join(VIDEO_CACHE_DIR, video_filename)
                                
                                with open(video_path, 'wb') as f:
                                    for chunk in video_response.iter_content(chunk_size=8192):
                                        f.write(chunk)
                                
                                print(f"✓ API download successful: {video_filename}")
                                conn.close()
                                return video_path
                            else:
                                print(f"Video download failed with status: {video_response.status_code}, attempt {attempt + 1}")
                        else:
                            print(f"No download link found in API response, attempt {attempt + 1}")
                    else:
                        print(f"No 'play' field in API response, attempt {attempt + 1}")
                        
                except json.JSONDecodeError as e:
                    print(f"Failed to parse API response JSON, attempt {attempt + 1}: {e}")
            else:
                print(f"API request failed with status: {res.status}, attempt {attempt + 1}")
            
            conn.close()
            
            if attempt < max_retries - 1:
                time.sleep(1)  # Reduced delay since API is more reliable
                continue
                
        except Exception as e:
            print(f"Error downloading video {video_id}, attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(1)  # Reduced delay since API is more reliable
                continue
            else:
                return None
    
    print(f"Failed to download video {video_id} after {max_retries} attempts")
    return None

def extract_frames_every_30th(video_path, keyword, video_id):
    """Extract frames every 30th frame from a video and save them as images"""
    try:
        # Open the video file
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            print(f"Could not open video: {video_path}")
            return None
        
        # Get video properties
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        duration = total_frames / fps if fps > 0 else 0
        
        print(f"Video {video_id}: {total_frames} frames, {fps:.2f} fps, {duration:.2f}s duration")
        
        # Extract frames every 30th frame
        frame_numbers = list(range(0, total_frames, FRAME_INTERVAL))
        extracted_frames = []
        
        for frame_num in frame_numbers:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            ret, frame = cap.read()
            
            if ret:
                # Create filename for the screenshot
                screenshot_filename = f"{keyword}_{video_id}_frame{frame_num:04d}.jpg"
                screenshot_path = os.path.join(OUTPUT_DIR, screenshot_filename)
                
                # Save the frame as an image
                cv2.imwrite(screenshot_path, frame)
                print(f"Saved frame {frame_num}: {screenshot_filename}")
                
                extracted_frames.append({
                    'frame_number': frame_num,
                    'path': screenshot_path,
                    'filename': screenshot_filename,
                    'timestamp': frame_num / fps if fps > 0 else 0
                })
            else:
                print(f"Could not read frame {frame_num} from video {video_id}")
        
        # Clean up
        cap.release()
        
        # Remove the video file to save space
        os.remove(video_path)
        
        print(f"Extracted {len(extracted_frames)} frames from video {video_id}")
        return extracted_frames
        
    except Exception as e:
        print(f"Error extracting frames from {video_path}: {e}")
        return None

def generate_nano_banana_prompt(image_path, keyword, video_id, frame_info):
    """Generate a nano-banana ready prompt specifically optimized for Google Gemini AI"""
    global model
    
    if not model:
        print(f"⚠️  Google AI not configured - skipping prompt generation for {video_id}")
        return None
    
    try:
        # Load the image
        image = Image.open(image_path)
        
        # Convert to RGB if necessary
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Create a nano-banana (Google Gemini) optimized prompt for perfect image copying
        prompt = f"""
        You are a nano-banana prompt master - an expert at creating prompts specifically optimized for Google Gemini AI image generation.
        
        Your task is to analyze this image and create a prompt that will allow Gemini to create an EXACT COPY of this image.
        
        NANO-BANANA / GEMINI OPTIMIZATION REQUIREMENTS:
        - Use Gemini-specific terminology and style that the model understands best
        - Focus on visual elements that Gemini excels at: composition, lighting, colors, textures
        - Use clear, descriptive language that Gemini can interpret accurately
        - Avoid overly complex technical jargon - Gemini works better with natural, descriptive language
        - Emphasize the visual story and composition that Gemini can recreate
        - Use Gemini's preferred prompt structure: clear subject + setting + style + mood
        
        CRITICAL REQUIREMENTS:
        - Be EXTREMELY precise and detailed about every visual element
        - Focus on ACCURACY over creativity - you want to copy, not interpret
        - Describe exact colors, positions, lighting, composition, and details
        - Use natural, descriptive language that Gemini understands
        - Include specific spatial relationships and positioning
        - Describe textures, materials, and surface qualities exactly as they appear
        - Capture the exact mood, atmosphere, and lighting conditions
        - Be comprehensive but use Gemini-friendly language
        
        DESCRIBE WITH GEMINI PRECISION:
        - Exact subject positioning and proportions (use Gemini's spatial understanding)
        - Precise color descriptions (use natural color names Gemini recognizes)
        - Specific lighting direction, intensity, and quality (Gemini excels at lighting)
        - Exact camera angle, perspective, and framing (composition is Gemini's strength)
        - Detailed textures, patterns, and surface qualities
        - Spatial relationships between all elements
        - Atmospheric conditions and mood (Gemini is great at atmosphere)
        - Any distinctive features or unique characteristics
        
        GEMINI-SPECIFIC TIPS:
        - Start with the main subject, then describe the setting
        - Use descriptive adjectives that Gemini understands well
        - Mention the overall style and aesthetic
        - Include the emotional or atmospheric quality
        - Be specific about composition and framing
        
        Your goal is to create a nano-banana prompt so accurate that Gemini could recreate this image perfectly.
        Write your Gemini-optimized, copy-perfect prompt now:
        """
        
        # Generate response using Gemini model
        response = model.generate_content([prompt, image])
        
        if response and response.text:
            prompt_text = response.text.strip()
            print(f"✅ Generated nano-banana (Gemini) prompt for {video_id} frame {frame_info['frame_number']}: {prompt_text[:100]}...")
            return prompt_text
        else:
            print(f"❌ No response generated for {video_id}")
            return None
            
    except Exception as e:
        print(f"❌ Error generating prompt for {video_id}: {e}")
        return None

def generate_image_from_prompt(prompt_text, keyword, video_id, frame_info):
    """Generate an image using Gemini based on the nano-banana prompt"""
    global image_model, image_rate_limiter
    
    if not image_model:
        print(f"❌ ERROR: Google AI not configured - skipping image generation for {video_id}")
        return None
    
    try:
        print(f"\n🔄 Generating image for {video_id} frame {frame_info['frame_number']}...")
        
        # Apply rate limiting (15 images per minute)
        image_rate_limiter.wait_if_needed()
        
        # Create the prompt for image generation
        image_prompt = f"""
        Create an image based on this creative description:
        
        {prompt_text}
        
        The image should:
        1. Be completely original and creative
        2. Match the description perfectly
        3. Be high quality and visually stunning
        4. Contain NO TEXT, NO WORDS, NO LETTERS, NO NUMBERS, NO SYMBOLS, NO WRITING of any kind
        5. Be suitable for social media content
        """
        
        # Use the correct Gemini API approach
        client = genai_client.Client(api_key=GOOGLE_API_KEY)
        print(f"🔍 DEBUG: Created Gemini client for image generation")
        
        # Prepare contents for Gemini
        contents = [image_prompt]
        
        # Use the client to generate content with the IMAGE GENERATION model
        response = client.models.generate_content(
            model="gemini-2.5-flash-image-preview",
            contents=contents
        )
        
        print(f"🔍 DEBUG: Response received: {response is not None}")
        
        # Process the response to find image data
        if hasattr(response, 'candidates') and response.candidates:
            print(f"🔍 DEBUG: Found {len(response.candidates)} candidates")
            for i, part in enumerate(response.candidates[0].content.parts, 1):
                if hasattr(part, 'inline_data') and part.inline_data is not None:
                    # Check if inline_data actually contains data
                    data_found = False
                    image_data = None
                    
                    # Method 1: Check for .data attribute (THIS IS THE CORRECT ONE)
                    if hasattr(part.inline_data, 'data') and part.inline_data.data:
                        print(f"🔍 DEBUG: Found data in .data attribute, length: {len(part.inline_data.data)}")
                        data_found = True
                        image_data = part.inline_data.data
                        print(f"✅ SUCCESS: Using .data attribute - this is the correct path!")
                    
                    # Method 2: Check for .bytes attribute (fallback)
                    elif hasattr(part.inline_data, 'bytes') and part.inline_data.bytes:
                        print(f"🔍 DEBUG: Found data in .bytes attribute, length: {len(part.inline_data.bytes)}")
                        data_found = True
                        image_data = part.inline_data.bytes
                    
                    if data_found:
                        print(f"✅ SUCCESS: Found image data in part {i}")
                        
                        # Save the image with clean naming convention
                        filename = f"{keyword}_{video_id}_frame{frame_info['frame_number']:04d}_generated.png"
                        filepath = os.path.join(PROMPTED_OUTPUT_DIR, filename)
                        
                        # Save image from bytes
                        try:
                            image = Image.open(io.BytesIO(image_data))
                            print(f"🔍 DEBUG: Image loaded from bytes, size: {image.size}")
                            image.save(filepath)
                            print(f"🔍 DEBUG: Image saved to: {filepath}")
                            
                            # Get image dimensions
                            width, height = image.size
                            
                            # Upload to Azure Blob Storage
                            print(f"🔄 Uploading image to Azure...")
                            blob_url = upload_to_azure(filepath, keyword, filename)
                            
                            if blob_url:
                                print(f"✅ Generated and uploaded image: {filepath}")
                                return {
                                    'local_path': filepath,
                                    'blob_url': blob_url,
                                    'filename': filename,
                                    'width': width,
                                    'height': height,
                                    'prompt': prompt_text
                                }
                            else:
                                print(f"⚠️ Image generated but failed to upload to Azure")
                                return None
                                
                        except Exception as e:
                            print(f"❌ ERROR saving image: {e}")
                            return None
                    else:
                        print(f"🔍 DEBUG: No image data found in inline_data")
        
        print(f"\n❌ No image generated after processing all parts")
        return None
        
    except Exception as e:
        error_msg = str(e).lower()
        if 'rate limit' in error_msg or 'quota' in error_msg or '429' in error_msg:
            print(f"⏳ Rate limit detected: {e}")
            print(f"   🔄 Will retry after longer delay...")
            time.sleep(10)  # Wait 10 seconds for rate limit
            return None
        else:
            print(f"❌ ERROR generating image: {e}")
            import traceback
            traceback.print_exc()
            return None

def save_overlay_to_database(name, prompt, blob_url, width, height, keyword, video_id, frame_info):
    """Save overlay to database with all required fields"""
    db_connection = get_db_connection()
    if not db_connection:
        print("⚠️ Database not available - skipping database save")
        return None
    
    cursor = None
    try:
        cursor = db_connection.cursor()
        
        # Insert into overlays table
        sql = """
        INSERT INTO overlays (name, prompt, ext, duration, width, height, is_image, uploaded, blob_link, model) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), %s, %s)
        """
        
        data = (
            name,
            prompt,
            'png',
            60.0,  # duration = 60s as requested
            width,
            height,
            1,  # is_image = 1
            blob_url,
            'gemini-2.5-flash-image-preview'  # model field
        )
        
        cursor.execute(sql, data)
        
        # Get the inserted overlay ID
        overlay_id = cursor.lastrowid
        
        # Commit the transaction
        db_connection.commit()
        
        print(f"✅ Saved overlay '{name}' to database with ID {overlay_id}")
        return overlay_id
        
    except Exception as e:
        print(f"❌ Error saving overlay to database: {e}")
        try:
            db_connection.rollback()
            print("✅ Database rollback completed")
        except Exception as rollback_e:
            print(f"❌ Rollback failed: {rollback_e}")
        return None
        
    finally:
        if cursor:
            try:
                cursor.close()
            except:
                pass

def insert_overlay_tag(overlay_id, tag_id=5808):
    """Insert overlay tag into overlay_tags table"""
    db_connection = get_db_connection()
    if not db_connection:
        print("⚠️ Database not available - skipping overlay tag insert")
        return False
    
    cursor = None
    try:
        cursor = db_connection.cursor()
        
        # Insert into overlay_tags table
        sql = "INSERT INTO overlay_tags (overlay_id, tag_id) VALUES (%s, %s)"
        cursor.execute(sql, (overlay_id, tag_id))
        
        # Commit the transaction
        db_connection.commit()
        
        print(f"✅ Inserted overlay tag for overlay {overlay_id} with tag_id {tag_id}")
        return True
        
    except Exception as e:
        print(f"❌ Error inserting overlay tag for overlay {overlay_id}: {e}")
        try:
            db_connection.rollback()
            print("✅ Database rollback completed")
        except Exception as rollback_e:
            print(f"❌ Rollback failed: {rollback_e}")
        return False
        
    finally:
        if cursor:
            try:
                cursor.close()
            except:
                pass

def process_video(video_data, keyword, video_id):
    """Process a single video: download, extract frames, generate prompts, create images, and save to database"""
    try:
        # Try multiple possible video URL locations in the response
        video_url = None
        
        # Method 1: Try playAddr (direct URL string)
        if 'video' in video_data and 'playAddr' in video_data['video']:
            play_addr = video_data['video']['playAddr']
            if isinstance(play_addr, str) and play_addr.startswith('http'):
                video_url = play_addr
            elif isinstance(play_addr, dict) and 'url_list' in play_addr:
                url_list = play_addr['url_list']
                if url_list:
                    video_url = url_list[0]
        
        # Method 2: Try downloadAddr (direct URL string)
        if not video_url and 'video' in video_data and 'downloadAddr' in video_data['video']:
            download_addr = video_data['video']['downloadAddr']
            if isinstance(download_addr, str) and download_addr.startswith('http'):
                video_url = download_addr
            elif isinstance(download_addr, dict) and 'url_list' in download_addr:
                url_list = download_addr['url_list']
                if url_list:
                    video_url = url_list[0]
        
        # Method 3: Try legacy play_addr.url_list structure
        if not video_url and 'video' in video_data and 'play_addr' in video_data['video']:
            play_addr = video_data['video']['play_addr']
            if isinstance(play_addr, dict) and 'url_list' in play_addr:
                url_list = play_addr['url_list']
                if url_list:
                    video_url = url_list[0]
        
        # Method 4: Try legacy download_addr.url_list structure
        if not video_url and 'video' in video_data and 'download_addr' in video_data['video']:
            download_addr = video_data['video']['download_addr']
            if isinstance(download_addr, dict) and 'url_list' in download_addr:
                url_list = download_addr['url_list']
                if url_list:
                    video_url = url_list[0]
        
        # Method 5: Try direct video URL
        if not video_url and 'video' in video_data:
            video_url = video_data['video'].get('play_url', '')
        
        # Method 6: Try share_url
        if not video_url and 'share_url' in video_data:
            video_url = video_data['share_url']
        
        # Method 7: Try desc with tiktok.com link
        if not video_url and 'desc' in video_data:
            desc = video_data['desc']
            if 'tiktok.com' in desc:
                # Extract URL from description
                import re
                url_match = re.search(r'https://[^\s]+', desc)
                if url_match:
                    video_url = url_match.group(0)
        
        if not video_url:
            print(f"No video URL found for video {video_id}")
            return None
        
        print(f"Found video URL for {video_id}: {video_url[:50]}...")
        
        # Convert relative URLs to absolute if needed
        if video_url.startswith('//'):
            video_url = 'https:' + video_url
        elif video_url.startswith('/'):
            video_url = 'https://www.tiktok.com' + video_url
        
        # Download the video
        video_path = download_video(video_url, video_id, keyword)
        if video_path:
            # Extract frames every 30th frame
            frames = extract_frames_every_30th(video_path, keyword, video_id)
            
            if frames:
                successful_frames = 0
                total_frames = len(frames)
                
                # Check how many frames already exist
                existing_frames = 0
                for frame_info in frames:
                    expected_filename = f"{keyword}_{video_id}_frame{frame_info['frame_number']:04d}_generated.png"
                    expected_filepath = os.path.join(PROMPTED_OUTPUT_DIR, expected_filename)
                    if os.path.exists(expected_filepath):
                        existing_frames += 1
                
                print(f"📊 Frame analysis for video {video_id}:")
                print(f"   🎬 Total frames to process: {total_frames}")
                print(f"   📁 Existing generated images: {existing_frames}")
                print(f"   🆕 Frames needing generation: {total_frames - existing_frames}")
                
                for frame_info in frames:
                    try:
                        print(f"\n🔄 Processing frame {frame_info['frame_number']}/{total_frames} for video {video_id}")
                        
                        # Check if image already exists using templated naming convention FIRST
                        expected_filename = f"{keyword}_{video_id}_frame{frame_info['frame_number']:04d}_generated.png"
                        expected_filepath = os.path.join(PROMPTED_OUTPUT_DIR, expected_filename)
                        
                        if os.path.exists(expected_filepath):
                            print(f"🔄 Image already exists for frame {frame_info['frame_number']}: {expected_filename}")
                            print(f"   📁 Checking if it's already in database...")
                            
                            # Check if this image is already in the database
                            try:
                                db_connection = get_db_connection()
                                if not db_connection:
                                    print(f"   ⚠️ Database not available, will regenerate image")
                                else:
                                    cursor = db_connection.cursor()
                                    # Check if overlay with this name already exists
                                    cursor.execute("SELECT id, blob_link FROM overlays WHERE name = %s", (expected_filename,))
                                    existing_overlay = cursor.fetchone()
                                    
                                    if existing_overlay:
                                        overlay_id = existing_overlay[0]
                                        blob_url = existing_overlay[1]
                                        print(f"   ✅ Found existing overlay in database: ID {overlay_id}")
                                        
                                        # Check if it has the correct tag
                                        cursor.execute("SELECT COUNT(*) FROM overlay_tags WHERE overlay_id = %s AND tag_id = %s", (overlay_id, 5808))
                                        has_tag = cursor.fetchone()[0] > 0
                                        
                                        if has_tag:
                                            print(f"   🏷️ Overlay already has tag_id 5808")
                                            successful_frames += 1
                                            print(f"🎉 Frame {frame_info['frame_number']} already processed and stored!")
                                            print(f"   📁 Local file: {expected_filepath}")
                                            print(f"   ☁️ Blob URL: {blob_url}")
                                            print(f"   🏷️ Overlay ID: {overlay_id} with tag_id 5808")
                                            print(f"   📊 Progress: {successful_frames}/{total_frames} frames completed")
                                            cursor.close()
                                            continue
                                        else:
                                            print(f"   ⚠️ Overlay exists but missing tag_id 5808, adding tag...")
                                            cursor.execute("INSERT INTO overlay_tags (overlay_id, tag_id) VALUES (%s, %s)", (overlay_id, 5808))
                                            db_connection.commit()
                                            successful_frames += 1
                                            print(f"🎉 Frame {frame_info['frame_number']} tag added successfully!")
                                            print(f"   📁 Local file: {expected_filepath}")
                                            print(f"   ☁️ Blob URL: {blob_url}")
                                            print(f"   🏷️ Overlay ID: {overlay_id} with tag_id 5808")
                                            print(f"   📊 Progress: {successful_frames}/{total_frames} frames completed")
                                            cursor.close()
                                            continue
                                    else:
                                        print(f"   ⚠️ Image exists but not in database, will regenerate")
                                    cursor.close()
                            except Exception as e:
                                print(f"   ⚠️ Error checking database: {e}, will regenerate image")
                        else:
                            print(f"   📁 No existing image found, will generate new one")
                        
                        # Database connection will be checked automatically in thread-safe functions
                        
                        # Generate nano-banana ready prompt
                        print(f"📝 Generating prompt for {video_id} frame {frame_info['frame_number']}...")
                        prompt_text = generate_nano_banana_prompt(
                            frame_info['path'], keyword, video_id, frame_info
                        )
                        
                        if prompt_text:
                            print(f"✅ Prompt generated successfully for frame {frame_info['frame_number']}")
                            
                            # Generate new image using AI with the prompt (with retry for rate limits)
                            print(f"🎨 Generating image for {video_id} frame {frame_info['frame_number']}...")
                            ai_result = None
                            max_retries = 3
                            
                            for attempt in range(max_retries):
                                ai_result = generate_image_from_prompt(
                                    prompt_text, keyword, video_id, frame_info
                                )
                                
                                if ai_result is not None:
                                    break  # Success, exit retry loop
                                
                                if attempt < max_retries - 1:
                                    wait_times = [5, 20, 35]  # 5, 20, 35 seconds
                                    wait_time = wait_times[attempt]
                                    print(f"⏳ Retrying image generation in {wait_time} seconds... (attempt {attempt + 2}/{max_retries})")
                                    time.sleep(wait_time)
                            
                            if ai_result and isinstance(ai_result, dict):
                                print(f"✅ Image generated successfully for frame {frame_info['frame_number']}")
                                
                                # Save to database
                                print(f"💾 Saving overlay to database for {video_id} frame {frame_info['frame_number']}...")
                                overlay_id = save_overlay_to_database(
                                    ai_result['filename'],
                                    ai_result['prompt'],
                                    ai_result['blob_url'],
                                    ai_result['width'],
                                    ai_result['height'],
                                    keyword,
                                    video_id,
                                    frame_info
                                )
                                
                                if overlay_id:
                                    print(f"✅ Database save successful for frame {frame_info['frame_number']}, overlay_id: {overlay_id}")
                                    
                                    # Add overlay tag
                                    print(f"🏷️ Adding overlay tag for overlay {overlay_id}...")
                                    if insert_overlay_tag(overlay_id, 5808):
                                        successful_frames += 1
                                        print(f"🎉 Complete pipeline successful for {video_id} frame {frame_info['frame_number']}")
                                        print(f"   📁 Local file: {ai_result['local_path']}")
                                        print(f"   ☁️ Blob URL: {ai_result['blob_url']}")
                                        print(f"   🏷️ Overlay ID: {overlay_id} with tag_id 5808")
                                        print(f"   📊 Progress: {successful_frames}/{total_frames} frames completed")
                                    else:
                                        print(f"⚠️ Overlay created but tag insertion failed for {video_id} frame {frame_info['frame_number']}")
                                        print(f"   🔍 This frame will not be counted as successful")
                                else:
                                    print(f"❌ Database save failed for frame {frame_info['frame_number']}")
                                    print(f"   🔍 This frame will not be counted as successful")
                            else:
                                print(f"❌ AI image generation failed for {video_id} frame {frame_info['frame_number']}")
                                print(f"   🔍 This frame will not be counted as successful")
                        else:
                            print(f"❌ Prompt generation failed for {video_id} frame {frame_info['frame_number']}")
                            print(f"   🔍 This frame will not be counted as successful")
                            
                    except Exception as e:
                        print(f"❌ Error processing frame {frame_info['frame_number']} for video {video_id}: {e}")
                        import traceback
                        traceback.print_exc()
                        print(f"   🔍 Continuing with next frame...")
                        continue
                
                print(f"\n🎯 VIDEO PROCESSING COMPLETE for {video_id}")
                print(f"   📊 Total frames extracted: {total_frames}")
                print(f"   📁 Existing images found: {existing_frames}")
                print(f"   🆕 New images generated: {successful_frames - existing_frames}")
                print(f"   ✅ Total frames successfully stored in database: {successful_frames}")
                print(f"   ❌ Frames that failed: {total_frames - successful_frames}")
                print(f"   📈 Success rate: {(successful_frames/total_frames*100):.1f}%")
                
                if successful_frames > 0:
                    print(f"   🎉 Successfully processed {successful_frames} frames!")
                    if existing_frames > 0:
                        print(f"   🔄 Reused {existing_frames} existing images")
                    if (successful_frames - existing_frames) > 0:
                        print(f"   🆕 Generated {(successful_frames - existing_frames)} new images")
                else:
                    print(f"   ⚠️ No frames were successfully processed for this video")
                
                return successful_frames
            else:
                print(f"Failed to extract frames from video {video_id}")
                return None
        else:
            print(f"Failed to download video {video_id}")
            return None
            
    except Exception as e:
        print(f"Error processing video {video_id}: {e}")
        return None
    finally:
        # Clean up database connection for this thread
        close_db_connection()

def search_and_download_videos(keyword):
    """Search for videos with a keyword and process up to MAX_VIDEOS_PER_KEYWORD videos"""
    print(f"\n=== Processing keyword: {keyword} ===")
    
    # Test database connection before starting video processing
    print("🔍 Testing database connection before starting video processing...")
    test_connection = get_db_connection()
    if not test_connection:
        print("❌ Database connection not available - video processing will be limited")
        print("🔍 Some operations may fail, but the script will continue")
    else:
        print("✅ Database connection verified and ready for video processing")
        close_db_connection()  # Close test connection
    
    conn = http.client.HTTPSConnection("tiktok-api23.p.rapidapi.com", context=ssl_context)
    headers = {
        'x-rapidapi-key': "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a",
        'x-rapidapi-host': "tiktok-api23.p.rapidapi.com"
    }
    
    cursor = 0
    search_id = 0
    videos_processed = 0
    page = 0
    
    try:
        while videos_processed < MAX_VIDEOS_PER_KEYWORD and page < 20:  # Limit pages to avoid infinite loops
            page += 1
            print(f"\n🔍 Searching page {page} for keyword '{keyword}'...")
            print(f"   📊 Videos processed so far: {videos_processed}/{MAX_VIDEOS_PER_KEYWORD}")
            print(f"   🔗 Using cursor: {cursor}, search_id: {search_id}")
            
            url = f"/api/search/video?keyword={keyword.replace(' ', '%20')}&cursor={cursor}&search_id={search_id}"
            print(f"   🌐 API URL: {url}")
            conn.request("GET", url, headers=headers)
            
            res = conn.getresponse()
            data = res.read()
            
            if res.status != 200:
                print(f"Search API failed with status: {res.status}")
                break
            
            try:
                json_data = json.loads(data.decode('utf-8'))
                
                # Check if we have video data
                if 'item_list' in json_data:
                    items = json_data['item_list']
                    
                    if not items:
                        print(f"No more items found on page {page}")
                        break
                    
                    print(f"Found {len(items)} items on page {page}")
                    
                    # Test database connection before processing videos
                    test_connection = get_db_connection()
                    if not test_connection:
                        print("⚠️ Database connection test failed before processing videos")
                        print("🔍 Continuing with video processing, but database saves may fail")
                    else:
                        close_db_connection()  # Close test connection
                    
                    # Process videos with threading for better performance
                    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                        # Submit video processing tasks
                        future_to_video = {}
                        for i, item in enumerate(items):
                            if videos_processed >= MAX_VIDEOS_PER_KEYWORD:
                                break
                            
                            video_id = item.get('id', f"unknown_{i}")
                            future = executor.submit(process_video, item, keyword, video_id)
                            future_to_video[future] = video_id
                        
                        # Process completed tasks with progress tracking
                        completed = 0
                        for future in as_completed(future_to_video):
                            video_id = future_to_video[future]
                            completed += 1
                            
                            # Periodic database health check every 10 videos (reduced frequency)
                            if completed > 0 and completed % 10 == 0:
                                print(f"🔍 Performing periodic database health check...")
                                test_connection = get_db_connection()
                                if not test_connection:
                                    print("⚠️ Database health check failed, but continuing...")
                                else:
                                    close_db_connection()  # Close test connection
                            
                            try:
                                result = future.result()
                                if result and result > 0:
                                    videos_processed += 1
                                    print(f"✅ Successfully processed video {video_id} ({videos_processed}/{MAX_VIDEOS_PER_KEYWORD})")
                                    print(f"   🎬 Frames processed: {result}")
                                    print(f"   📊 Progress: {completed}/{len(items)} items completed on page {page}")
                                elif result == 0:
                                    print(f"⚠️ Partially processed video {video_id} - no frames completed")
                                    print(f"   📊 Progress: {completed}/{len(items)} items completed on page {page}")
                                else:
                                    print(f"❌ Failed to process video {video_id}")
                                    print(f"   📊 Progress: {completed}/{len(items)} items completed on page {page}")
                                
                                if videos_processed >= MAX_VIDEOS_PER_KEYWORD:
                                    print(f"🎯 Reached target of {MAX_VIDEOS_PER_KEYWORD} videos for keyword '{keyword}'")
                                    break
                                    
                            except Exception as e:
                                print(f"❌ Error processing video {video_id}: {e}")
                                print(f"   📊 Progress: {completed}/{len(items)} items completed on page {page}")
                                import traceback
                                traceback.print_exc()
                        
                        print(f"Page {page} completed: {completed}/{len(items)} items processed successfully")
                    
                    # Update cursor for next page
                    if 'cursor' in json_data:
                        old_cursor = cursor
                        cursor = json_data['cursor']
                        print(f"   🔄 Updated cursor: {old_cursor} → {cursor}")
                        
                        # Check if cursor actually changed (if not, we might be at the end)
                        if cursor == old_cursor:
                            print(f"   ⚠️ Cursor didn't change, might be at end of results")
                    else:
                        print(f"   ❌ No cursor found in response, stopping pagination")
                        break
                    
                    # Check if we have enough videos
                    if videos_processed >= MAX_VIDEOS_PER_KEYWORD:
                        print(f"   ✅ Reached target of {MAX_VIDEOS_PER_KEYWORD} videos for keyword '{keyword}'")
                        break
                        
                    # Add delay to avoid rate limiting
                    print(f"   ⏱️ Waiting 1 second before next page...")
                    time.sleep(1)
                    
                else:
                    print(f"No item_list found in response on page {page}")
                    break
                    
            except json.JSONDecodeError:
                print(f"Invalid JSON response on page {page}")
                break
                
    except Exception as e:
        print(f"Error searching for keyword '{keyword}': {e}")
        
    finally:
        conn.close()
    
    print(f"Completed keyword '{keyword}': Processed {videos_processed} videos")
    return videos_processed

def main():
    """Main function to process all keywords"""
    # keywords = ["me core", "aesthetic", "mood core", "luxury", "lifestyle", "corecore", "anime", "feels mood"]  # Add more keywords as needed
    keywords = ["nostalgia edits", "vintage memes", "retrocore memes", "cartoon nostalgia", "classic memes", "childhood vibes", "nostalgic sounds", "old school internet", "flash game nostalgia", "arcade vibes", "school days aesthetic", "old phone aesthetic", "flip phone vibes", "cd era nostalgia", "vhs aesthetic", "cassette aesthetic", "retro tv vibes", "nostalgic edits", "90s nostalgia", "80s aesthetic", "retro vibes", "nostalgia core", "simpler times meme", "old aesthetic memes"]




    
    print("=== TikTok Inspiration Pipeline ===")
    print(f"Target: {MAX_VIDEOS_PER_KEYWORD} videos per keyword")
    print(f"Frame extraction: Every {FRAME_INTERVAL}th frame")
    print(f"Keywords: {', '.join(keywords)}")
    print(f"Total keywords to process: {len(keywords)}")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Max concurrent workers: {MAX_WORKERS}")
    print(f"Image generation rate limit: {MAX_IMAGES_PER_MINUTE} images per minute")
    print("=" * 50)
    
    # Test that the keyword loop will actually run
    print(f"🔍 DEBUG: Keyword loop test - will process {len(keywords)} keywords")
    for i, keyword in enumerate(keywords, 1):
        print(f"   {i}. {keyword}")
    print("=" * 50)
    
    # Test database connection before starting
    print("🔍 DEBUG: Testing database connection...")
    test_connection = get_db_connection()
    if not test_connection:
        print("⚠️ Database connection not available - some operations may fail")
        print("🔍 Continuing with video processing, but database saves will be skipped")
    else:
        print("✅ Database connection verified")
        close_db_connection()  # Close test connection
    
    # Ensure Azure connection is healthy before starting
    print("🔍 DEBUG: Testing Azure connection...")
    if not init_azure():
        print("⚠️ Azure connection not available - blob uploads will be skipped")
        print("🔍 Continuing with video processing, but blob uploads will be skipped")
    else:
        print("✅ Azure connection verified")
    
    total_videos = 0
    keyword_results = {}
    
    for i, keyword in enumerate(keywords, 1):
        print(f"\n{'='*60}")
        print(f"🎯 KEYWORD {i}/{len(keywords)}: '{keyword}'")
        print(f"{'='*60}")
        print(f"📊 Progress: {i}/{len(keywords)} keywords processed")
        print(f"🎬 Total videos processed so far: {total_videos}")
        
        videos_count = search_and_download_videos(keyword)
        total_videos += videos_count
        keyword_results[keyword] = videos_count
        
        print(f"\n✅ Completed keyword '{keyword}': {videos_count} videos processed")
        print(f"📈 Running total: {total_videos} videos across all keywords")
        
        # Add delay between keywords to avoid rate limiting
        if i < len(keywords):  # Don't sleep after the last keyword
            print(f"⏱️ Waiting 2 seconds before next keyword...")
            time.sleep(2)
    
    # Print summary
    print_summary(keyword_results, total_videos)
    
    # Close all thread database connections
    print("🔍 Closing all database connections...")
    # Note: Thread-local connections will be cleaned up automatically when threads end

def print_summary(keyword_results, total_videos):
    """Print a detailed summary of the processing results"""
    print("\n" + "=" * 50)
    print("=== PIPELINE SUMMARY ===")
    print("=" * 50)
    
    for keyword, count in keyword_results.items():
        status = "✓ COMPLETE" if count >= MAX_VIDEOS_PER_KEYWORD else f"⚠ PARTIAL ({count}/{MAX_VIDEOS_PER_KEYWORD})"
        print(f"{keyword:15} : {status}")
    
    print("-" * 50)
    print(f"Total videos processed: {total_videos}")
    print(f"Expected total: {len(keyword_results) * MAX_VIDEOS_PER_KEYWORD}")
    print(f"Success rate: {(total_videos / (len(keyword_results) * MAX_VIDEOS_PER_KEYWORD) * 100):.1f}%")
    print(f"Frame extraction interval: Every {FRAME_INTERVAL}th frame")
    print(f"Generated images saved to: {PROMPTED_OUTPUT_DIR}")
    print(f"Overlays stored in database with tag_id: 5808")
    
    # Verify database contents if connection is available
    db_connection = get_db_connection()
    if db_connection:
        try:
            cursor = db_connection.cursor()
            
            # Count total overlays created
            cursor.execute("SELECT COUNT(*) FROM overlays WHERE model = 'gemini-2.5-flash-image-preview'")
            total_overlays = cursor.fetchone()[0]
            
            # Count overlays with tag_id 5808
            cursor.execute("""
                SELECT COUNT(*) FROM overlay_tags ot 
                JOIN overlays o ON ot.overlay_id = o.id 
                WHERE ot.tag_id = 5808 AND o.model = 'gemini-2.5-flash-image-preview'
            """)
            tagged_overlays = cursor.fetchone()[0]
            
            cursor.close()
            close_db_connection()
            
            print(f"\n🗄️ DATABASE VERIFICATION:")
            print(f"   📊 Total overlays created: {total_overlays}")
            print(f"   🏷️ Overlays with tag_id 5808: {tagged_overlays}")
            
            if total_overlays > 0:
                print(f"   ✅ Database storage confirmed!")
                if tagged_overlays == total_overlays:
                    print(f"   🎯 All overlays properly tagged!")
                else:
                    print(f"   ⚠️ {total_overlays - tagged_overlays} overlays missing tags")
            else:
                print(f"   ❌ No overlays found in database")
                
        except Exception as e:
            print(f"   ⚠️ Could not verify database contents: {e}")
            close_db_connection()
    
    if total_videos > 0:
        print(f"\n🎉 Pipeline completed successfully!")
        print(f"📁 Check {PROMPTED_OUTPUT_DIR} for your generated images")
        print(f"🗄️ Check database for overlay entries with tag_id 5808")
    else:
        print(f"\n❌ No videos were processed. Check the logs above for errors.")

def signal_handler(sig, frame):
    """Handle shutdown signals gracefully"""
    print("\n🛑 Shutdown signal received, cleaning up...")
    close_db_connection()
    print("✅ Database connections closed")
    print("👋 Goodbye!")
    sys.exit(0)

if __name__ == "__main__":
    # Set up signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    main()
