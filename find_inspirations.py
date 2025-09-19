"""
The goal is to find inspirations from tiktok for a given niche. 
We will use the rapidapi tiktok api to find videos.
Then we will take screenshots of the scenes in the first 3 seconds of the video.
We will then save the screenshots to a folder.
We will have to take the text off the screenshot to derive a base image.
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
from google.generativeai import types
from PIL import Image
import base64
import io
from datetime import datetime
import signal
import sys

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
from dotenv import load_dotenv
load_dotenv()

# Configuration from environment variables
MAX_VIDEOS_PER_KEYWORD = int(os.getenv("MAX_VIDEOS_PER_KEYWORD", "100"))
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "10"))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "static/inspirations")
VIDEO_CACHE_DIR = os.getenv("VIDEO_CACHE_DIR", "tmp/tiktok_videos")
PROMPTED_OUTPUT_DIR = os.getenv("PROMPTED_OUTPUT_DIR", "static/prompted_inspirations")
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

# Initialize database and Azure connections
db_connection = None
azure_client = None

def check_db_connection():
    """Check if database connection is still alive and reconnect if needed"""
    global db_connection
    
    if not db_connection:
        return init_database()
    
    try:
        # Test the connection with a simple query
        cursor = db_connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        return True
    except Exception as e:
        print(f"⚠️ Database connection lost, attempting to reconnect: {e}")
        try:
            db_connection.close()
        except:
            pass
        db_connection = None
        return init_database()

def ensure_db_connection():
    """Ensure database connection is available, reconnecting if necessary"""
    if not check_db_connection():
        print("⚠️ Failed to establish database connection")
        return False
    return True

def periodic_db_health_check():
    """Periodic health check for database connection"""
    if db_connection:
        try:
            cursor = db_connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            return True
        except:
            print("⚠️ Periodic health check failed, reconnecting...")
            return check_db_connection()
    return False

def init_database():
    """Initialize database connection with better error handling and SSL configuration"""
    global db_connection
    
    if not MYSQL_AVAILABLE:
        print("⚠️ MySQL driver not available - database operations will be skipped")
        return False
    
    if not all([MYSQL_HOST, MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD]):
        print("⚠️ Database environment variables not found - database operations will be skipped")
        return False
    
    try:
        # Enhanced connection parameters for Azure MySQL
        connection_params = {
            'host': MYSQL_HOST,
            'database': MYSQL_DATABASE,
            'user': MYSQL_USER,
            'password': MYSQL_PASSWORD,
            'charset': 'utf8mb4',
            'autocommit': False,  # We'll handle commits manually
            'connect_timeout': 30,
            'read_timeout': 30,
            'write_timeout': 30,
            'max_allowed_packet': 16777216,  # 16MB
        }
        
        # Add SSL if certificate exists
        if MYSQL_SSL and os.path.exists(MYSQL_SSL):
            connection_params['ssl'] = {'ca': MYSQL_SSL}
            print(f"🔒 Using SSL certificate: {MYSQL_SSL}")
        else:
            print("⚠️ SSL certificate not found, connecting without SSL")
        
        # Create database connection
        db_connection = pymysql.connect(**connection_params)
        
        # Test the connection
        cursor = db_connection.cursor()
        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()
        cursor.close()
        
        print(f"✅ Database connection established successfully")
        print(f"🔍 Database version: {version[0] if version else 'Unknown'}")
        return True
        
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        print(f"🔍 Connection details: host={MYSQL_HOST}, database={MYSQL_DATABASE}, user={MYSQL_USER}")
        db_connection = None
        return False

def get_db_cursor():
    """Get a database cursor with connection health check"""
    if not check_db_connection():
        return None
    
    try:
        return db_connection.cursor()
    except Exception as e:
        print(f"❌ Error creating cursor: {e}")
        return None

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
        
        # Return the full blob URL
        blob_url = f"https://{azure_client.account_name}.blob.core.windows.net/{AZURE_BLOB_CONTAINER}/{blob_path}"
        print(f"✅ Uploaded to Azure: {blob_url}")
        return blob_url
        
    except Exception as e:
        print(f"❌ Error uploading to Azure: {e}")
        return None

def save_to_database(name, blob_link, atoms):
    """Save inspiration to database with atomic components and enhanced error handling"""
    if not check_db_connection():
        print("⚠️ Database not available - skipping database save")
        return False
    
    cursor = None
    try:
        cursor = get_db_cursor()
        if not cursor:
            print("❌ Could not create database cursor")
            return False
        
        # Validate that we have a blob_link (required field)
        if not blob_link:
            print("❌ No blob_link provided - cannot save to database")
            return False
        
        # Enhanced validation and cleaning of atom data
        required_atoms = ['subject_atom', 'setting_atom', 'palette_atom', 'motion_atom', 
                         'perspective_atom', 'texture_atom', 'lighting_atom', 'mood_atom', 'constant']
        
        cleaned_atoms = {}
        for atom_key in required_atoms:
            atom_value = atoms.get(atom_key, '')
            
            # Clean and validate the atom value
            if not atom_value or not isinstance(atom_value, str) or atom_value.strip() == '':
                print(f"⚠️ {atom_key} is empty or invalid, using default value")
                cleaned_atoms[atom_key] = 'Default description'
            else:
                # Clean the string: remove extra whitespace, truncate if too long
                cleaned_value = atom_value.strip()
                if len(cleaned_value) > 1000:  # Respect VARCHAR(1000) limit
                    cleaned_value = cleaned_value[:997] + "..."
                cleaned_atoms[atom_key] = cleaned_value
        
        # Validate constant atom is one of the allowed values
        allowed_constants = ['subject', 'setting', 'palette', 'motion', 'perspective', 'texture', 'lighting', 'mood']
        if cleaned_atoms['constant'] not in allowed_constants:
            print(f"⚠️ Invalid constant value '{cleaned_atoms['constant']}', defaulting to 'subject'")
            cleaned_atoms['constant'] = 'subject'
        
        # Insert into inspirations table with all atomic components
        sql = """
        INSERT INTO inspirations (name, subject_atom, setting_atom, palette_atom, motion_atom, 
                                perspective_atom, texture_atom, lighting_atom, mood_atom, 
                                model, blob_link, constant) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        data = (
            name,
            cleaned_atoms['subject_atom'],
            cleaned_atoms['setting_atom'],
            cleaned_atoms['palette_atom'],
            cleaned_atoms['motion_atom'],
            cleaned_atoms['perspective_atom'],
            cleaned_atoms['texture_atom'],
            cleaned_atoms['lighting_atom'],
            cleaned_atoms['mood_atom'],
            'gemini-2.5-flash-image-preview',
            blob_link,
            cleaned_atoms['constant']
        )
        
        print(f"🔍 DEBUG: Executing SQL with cleaned data:")
        for i, (key, value) in enumerate(zip(['name', 'subject_atom', 'setting_atom', 'palette_atom', 'motion_atom', 
                                             'perspective_atom', 'texture_atom', 'lighting_atom', 'mood_atom', 
                                             'model', 'blob_link', 'constant'], data)):
            print(f"   {key}: {str(value)[:100]}{'...' if len(str(value)) > 100 else ''}")
        
        cursor.execute(sql, data)
        
        # Commit the transaction
        db_connection.commit()
        print(f"✅ Saved inspiration '{name}' to database with all atomic components")
        return True
        
    except pymysql.err.OperationalError as e:
        print(f"❌ Database operational error: {e}")
        print(f"🔍 This might be a connection issue, attempting to reconnect...")
        if check_db_connection():
            print("✅ Reconnected to database, you can try the operation again")
        return False
        
    except pymysql.err.IntegrityError as e:
        print(f"❌ Database integrity error: {e}")
        print(f"🔍 This might be a duplicate entry or constraint violation")
        if db_connection:
            try:
                db_connection.rollback()
                print("✅ Database rollback completed")
            except Exception as rollback_e:
                print(f"❌ Rollback failed: {rollback_e}")
        return False
        
    except Exception as e:
        print(f"❌ Error saving to database: {e}")
        print(f"🔍 DEBUG: Exception type: {type(e)}")
        import traceback
        print(f"🔍 DEBUG: Full traceback:")
        traceback.print_exc()
        
        if db_connection:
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

# Initialize connections
print("🔍 Initializing database connection...")
if init_database():
    print("✅ Database initialized successfully")
    # Test the connection
    if ensure_db_connection():
        print("✅ Database connection verified and ready")
    else:
        print("⚠️ Database connection test failed")
else:
    print("⚠️ Database initialization failed")

print("🔍 Initializing Azure connection...")
if init_azure():
    print("✅ Azure initialized successfully")
else:
    print("⚠️ Azure initialization failed")

def signal_handler(sig, frame):
    """Handle shutdown signals gracefully"""
    print("\n🛑 Shutdown signal received, cleaning up...")
    if db_connection:
        db_connection.close()
        print("✅ Database connection closed")
    print("👋 Goodbye!")
    sys.exit(0)

# Set up signal handlers for graceful shutdown
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def download_video(video_url, video_id, keyword, max_retries=2):
    """Download a single video using the TikTok API and return the file path
    
    Note: video_url parameter is kept for compatibility but no longer used for direct download
    since the API method is more reliable.
    """
    for attempt in range(max_retries):
        try:
            # Use API download directly since it's more reliable than direct download
            # Note: video_url parameter is not used but kept for compatibility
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

def extract_first_frame(video_path, keyword, video_id):
    """Extract the first frame from a video and save it as an image"""
    try:
        # Open the video file
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            print(f"Could not open video: {video_path}")
            return None
        
        # Read the first frame
        ret, frame = cap.read()
        if ret:
            # Create filename for the screenshot
            screenshot_filename = f"{keyword}_{video_id}_frame1.jpg"
            screenshot_path = os.path.join(OUTPUT_DIR, screenshot_filename)
            
            # Save the frame as an image
            cv2.imwrite(screenshot_path, frame)
            print(f"Saved screenshot: {screenshot_filename}")
            
            # Clean up
            cap.release()
            
            # Remove the video file to save space
            os.remove(video_path)
            
            return screenshot_path
        else:
            print(f"Could not read first frame from: {video_path}")
            cap.release()
            return None
            
    except Exception as e:
        print(f"Error extracting frame from {video_path}: {e}")
        return None

def generate_prompt_from_image(image_path, keyword, video_id):
    """Use Google AI to generate atomic components describing the image, excluding video text"""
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
        
        # Prepare the prompt for Google AI - request JSON output with all atomic components
        prompt = f"""
        Analyze this image and create a JSON response that breaks down the visual content into atomic components.
        
        CRITICAL REQUIREMENTS - BE HYPER-SPECIFIC ABOUT:
        
        SUBJECT ATOM (max 250 chars):
        - Main subject(s) - what is the primary focus? Be extremely specific about what is shown
        - If people: exact age, gender, ethnicity, clothing style, facial expressions, body language, poses
        - If objects: precise materials, textures, sizes, shapes, and surface details
        - If scenes: exact location, architectural details, environmental elements
        
        SETTING ATOM (max 250 chars):
        - Environment and location - where does this take place? Be extremely specific about the setting
        - Background details, spatial context, and environmental elements
        - Time period, cultural context, and atmospheric conditions
        
        PALETTE ATOM (max 250 chars):
        - Color scheme and visual atmosphere - be extremely specific about colors and mood
        - Specific color names and relationships (complementary, analogous, monochromatic)
        - Saturation levels, contrast, and overall color harmony
        - Color temperature (warm, cool, neutral) and emotional impact
        
        MOTION ATOM (max 250 chars):
        - Motion, animation, or dynamic elements - if static, describe the stillness and composition
        - Movement direction, speed, and energy
        - Compositional flow and visual rhythm
        
        PERSPECTIVE ATOM (max 250 chars):
        - Camera angle, perspective, and framing (close-up, medium shot, wide angle, etc.)
        - Precise positioning of all elements in the frame
        - Depth of field, focus points, and spatial relationships
        - Rule of thirds, leading lines, or other compositional techniques used
        
        TEXTURE ATOM (max 250 chars):
        - Surface qualities and tactile characteristics
        - Material properties, grain, patterns, and surface details
        - Visual texture and how it contributes to the overall aesthetic
        
        LIGHTING ATOM (max 250 chars):
        - Lighting setup and atmospheric conditions
        - Light direction, intensity, and quality (soft, harsh, diffused, directional)
        - Time of day, weather conditions, and shadow characteristics
        - How lighting creates mood and depth
        
        MOOD ATOM (max 250 chars):
        - Emotional atmosphere and feeling (mysterious, joyful, melancholic, energetic, serene, etc.)
        - Overall aesthetic vibe and energy
        - Cultural or artistic influences (vintage, modern, retro, futuristic, etc.)
        - Emotional impact and viewer response
        
        CONSTANT ATOM (max 250 chars):
        - The core reason why this image is so good - what makes it special?
        - The single most important element that creates the visual impact
        - The "secret sauce" that makes this image compelling
        - Choose ONE of the above atoms as the constant (e.g., "subject", "lighting", "mood")
        
        EXCLUDE: Any text, captions, watermarks, or video-related elements
        AVOID: Mentioning famous people, celebrities, or public figures
        
        OUTPUT FORMAT - Return ONLY valid JSON with these exact keys:
        {{
            "subject_atom": "detailed description of main subject(s) - max 250 chars",
            "setting_atom": "detailed description of environment and location - max 250 chars", 
            "palette_atom": "detailed description of colors and visual atmosphere - max 250 chars",
            "motion_atom": "description of motion or stillness - max 250 chars",
            "perspective_atom": "detailed description of camera angle and composition - max 250 chars",
            "texture_atom": "description of surface qualities and materials - max 250 chars",
            "lighting_atom": "detailed description of lighting setup and atmosphere - max 250 chars",
            "mood_atom": "description of emotional atmosphere and aesthetic vibe - max 250 chars",
            "constant": "one word from: subject, setting, palette, motion, perspective, texture, lighting, mood"
        }}
        
        Each atom must be extremely detailed and specific, capturing every nuance of the image's visual identity, mood, and aesthetic qualities. Be as precise as possible while staying under 250 characters per atom. The constant should identify which single atom is most responsible for the image's visual impact.
        """
        
        # Generate response using Gemini model
        response = model.generate_content([prompt, image])
        
        if response and response.text:
            # Parse JSON response to extract atomic components
            try:
                response_text = response.text.strip()
                print(f"🔍 DEBUG: Raw response: {response_text[:200]}...")
                
                # Try to extract JSON from the response
                import json
                import re
                
                # Look for JSON pattern in the response
                json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0)
                    atoms = json.loads(json_str)
                    
                    # Validate required keys
                    required_keys = ['subject_atom', 'setting_atom', 'palette_atom', 'motion_atom', 
                                   'perspective_atom', 'texture_atom', 'lighting_atom', 'mood_atom', 'constant']
                    print("atoms", atoms)
                    if all(key in atoms for key in required_keys):
                        # Validate character limits
                        for key, value in atoms.items():
                            if len(value) > 250:
                                print(f"⚠️ {key} exceeds 250 characters ({len(value)} chars), truncating...")
                                atoms[key] = value[:247] + "..."
                        
                        print(f"✅ Generated atomic components for {video_id}:")
                        for key, value in atoms.items():
                            print(f"   {key}: {value[:100]}...")
                        return atoms
                    else:
                        print(f"❌ Missing required keys in JSON response: {list(atoms.keys())}")
                        return None
                else:
                    print(f"❌ No JSON found in response")
                    return None
                    
            except json.JSONDecodeError as e:
                print(f"❌ Failed to parse JSON response: {e}")
                print(f"🔍 DEBUG: Response text: {response_text}")
                return None
            except Exception as e:
                print(f"❌ Error processing response: {e}")
                return None
        else:
            print(f"❌ No response generated for {video_id}")
            return None
            
    except Exception as e:
        print(f"❌ Error generating prompt for {video_id}: {e}")
        return None

def generate_image_with_ai(atoms, keyword, video_id, reference_image_path=None):
    """Generate an image using Gemini Flash 2.5 based on atomic components (no reference image)"""
    global image_model
    
    print(f"\n🔍 DEBUG: Starting image generation for video {video_id}")
    print(f"🔍 DEBUG: Atomic components: {list(atoms.keys()) if atoms else 'None'}")
    print(f"🔍 DEBUG: Creating completely original image (no reference)")
    print(f"🔍 DEBUG: Image model available: {image_model is not None}")
    
    if not image_model:
        print(f"❌ ERROR: Google AI not configured - skipping image generation for {video_id}")
        return None
    
    if not atoms:
        print(f"❌ ERROR: No atomic components provided - skipping image generation for {video_id}")
        return None
    
    try:
        print(f"\n🔄 Generating image for {video_id}...")
        
        # Combine atomic components into a comprehensive prompt
        combined_prompt = f"""
        Create an image with the following specifications:
        
        SUBJECT: {atoms.get('subject_atom', '')}
        SETTING: {atoms.get('setting_atom', '')}
        PALETTE: {atoms.get('palette_atom', '')}
        MOTION: {atoms.get('motion_atom', '')}
        PERSPECTIVE: {atoms.get('perspective_atom', '')}
        TEXTURE: {atoms.get('texture_atom', '')}
        LIGHTING: {atoms.get('lighting_atom', '')}
        MOOD: {atoms.get('mood_atom', '')}
        
        CONSTANT FOCUS: The {atoms.get('constant', 'subject')} atom is the most important element - emphasize this above all others.
        
        Combine all these elements into a cohesive, visually stunning image that captures the exact mood, style, and aesthetic described in each component.
        
        QUALITY REQUIREMENTS:
        - Maintain professional-grade image quality with sharp details
        - Ensure proper lighting and shadows for depth and realism
        - Use high-resolution rendering for crisp, clear visuals
        - Preserve the same level of detail and fidelity as the original reference
        - Create a polished, production-ready image suitable for commercial use
        """
        
        print(f"📝 Combined prompt: {combined_prompt[:200]}...")
        
        # Prepare contents for Gemini
        contents = [combined_prompt]
        
        # Add instruction to create an exact match to the prompt with high fidelity
        exact_match_instruction = "CRITICAL: Generate an image that is an EXACT, PRECISE MATCH to the detailed prompt provided. Pay attention to EVERY detail mentioned - colors, lighting, composition, mood, style, and aesthetic. The final image must contain NO TEXT, NO WORDS, NO LETTERS, NO NUMBERS, NO SYMBOLS, NO WRITING of any kind. Create a completely text-free visual image that perfectly captures the described visual identity and emotional atmosphere. MAINTAIN THE SAME LEVEL OF DETAIL, QUALITY, AND FIDELITY as the original reference image - ensure sharp details, proper lighting, and professional image quality."
        contents.insert(0, exact_match_instruction)
        
        print(f"🔍 DEBUG: Initial contents array: {len(contents)} items")
        
        # No reference image - create completely original image based on prompt
        print("🎨 Creating completely original image based on detailed prompt")
        print("📷 No reference image - generating fresh creative content")
        
        print(f"🔍 DEBUG: Final contents array has {len(contents)} items")
        print(f"🔍 DEBUG: Contents types: {[type(item) for item in contents]}")
        print(f"🔍 DEBUG: Contents structure:")
        for i, item in enumerate(contents):
            print(f"   [{i}]: {type(item).__name__} - {str(item)[:100]}...")
        
        try:
            # Use the correct method for image generation
            print("🔍 DEBUG: Checking if model supports image generation...")
            
            # For image generation with Gemini, we need to use the client approach
            # Let's create a client and use the models.generate_content method
            from google import genai
            
            # Create a client for image generation
            client = genai.Client(api_key=GOOGLE_API_KEY)
            print("🔍 DEBUG: Created Gemini client for image generation")
            
            # Use the client to generate content with the IMAGE GENERATION model
            response = client.models.generate_content(
                model="gemini-2.5-flash-image-preview",  # This model supports image generation
                contents=contents
            )
            
            print(f"🔍 DEBUG: Response received: {response is not None}")
            
            # Print raw response for debugging
            print(f"🔍 DEBUG: Raw response object: {response}")
            if hasattr(response, '__dict__'):
                print(f"🔍 DEBUG: Response __dict__: {response.__dict__}")
            
            # COMPREHENSIVE DEBUGGING: Print the entire response structure
            print(f"🔍 DEBUG: Response type: {type(response)}")
            print(f"🔍 DEBUG: Response attributes: {dir(response)}")
            
            if hasattr(response, 'candidates'):
                print(f"🔍 DEBUG: Response has candidates: {len(response.candidates)}")
                for i, candidate in enumerate(response.candidates):
                    print(f"🔍 DEBUG: Candidate {i} type: {type(candidate)}")
                    print(f"🔍 DEBUG: Candidate {i} attributes: {dir(candidate)}")
                    
                    if hasattr(candidate, 'content'):
                        content = candidate.content
                        print(f"🔍 DEBUG: Candidate {i} content type: {type(content)}")
                        print(f"🔍 DEBUG: Candidate {i} content attributes: {dir(content)}")
                        
                        if hasattr(content, 'parts'):
                            parts = content.parts
                            print(f"🔍 DEBUG: Candidate {i} has {len(parts)} parts")
                            
                            for j, part in enumerate(parts):
                                print(f"🔍 DEBUG: Part {j} type: {type(part)}")
                                print(f"🔍 DEBUG: Part {j} attributes: {dir(part)}")
                                
                                # Check for text content
                                if hasattr(part, 'text') and part.text is not None:
                                    print(f"🔍 DEBUG: Part {j} has text: {part.text[:200]}...")
                                
                                # Check for inline_data
                                if hasattr(part, 'inline_data') and part.inline_data is not None:
                                    inline_data = part.inline_data
                                    print(f"🔍 DEBUG: Part {j} inline_data type: {type(inline_data)}")
                                    print(f"🔍 DEBUG: Part {j} inline_data attributes: {dir(inline_data)}")
                                    
                                    # Try to access the actual data
                                    if hasattr(inline_data, 'data'):
                                        print(f"🔍 DEBUG: Part {j} inline_data.data exists: {inline_data.data is not None}")
                                        if inline_data.data:
                                            print(f"🔍 DEBUG: Part {j} inline_data.data length: {len(inline_data.data)}")
                                            print(f"🔍 DEBUG: Part {j} inline_data.data type: {type(inline_data.data)}")
                                        else:
                                            print(f"🔍 DEBUG: Part {j} inline_data.data is empty/None")
                                    
                                    if hasattr(inline_data, 'bytes'):
                                        print(f"🔍 DEBUG: Part {j} inline_data.bytes exists: {inline_data.bytes is not None}")
                                        if inline_data.bytes:
                                            print(f"🔍 DEBUG: Part {j} inline_data.bytes length: {len(inline_data.bytes)}")
                                    
                                    if hasattr(inline_data, 'content'):
                                        print(f"🔍 DEBUG: Part {j} inline_data.content exists: {inline_data.content is not None}")
                                        if inline_data.content:
                                            print(f"🔍 DEBUG: Part {j} inline_data.content length: {len(inline_data.content)}")
                                
                                # Check for file_data
                                if hasattr(part, 'file_data') and part.file_data is not None:
                                    file_data = part.file_data
                                    print(f"🔍 DEBUG: Part {j} file_data type: {type(file_data)}")
                                    print(f"🔍 DEBUG: Part {j} file_data attributes: {dir(file_data)}")
                        else:
                            print(f"🔍 DEBUG: Candidate {i} content has no parts attribute")
                    else:
                        print(f"🔍 DEBUG: Candidate {i} has no content attribute")
            else:
                print("🔍 DEBUG: Response has no candidates attribute")
                print(f"🔍 DEBUG: Available attributes: {dir(response)}")
            
            if not response or not hasattr(response, 'candidates') or not response.candidates:
                print("❌ No response candidates received from Gemini")
                return None
            
            if not response.candidates[0].content or not response.candidates[0].content.parts:
                print("❌ No content parts in response")
                return None
            
        except Exception as e:
            print(f"❌ ERROR during API call: {e}")
            print(f"🔍 DEBUG: This might indicate the model doesn't support image generation")
            print(f"🔍 DEBUG: Trying alternative approach...")
            
            # Try alternative approach - maybe we need to use a different method
            try:
                print("🔍 DEBUG: Trying alternative image generation method...")
                # For now, let's create a placeholder and investigate the correct method
                print("🔍 DEBUG: Image generation not working with current approach")
                print("🔍 DEBUG: Need to investigate correct Gemini image generation method")
                return None
            except Exception as alt_e:
                print(f"❌ ERROR with alternative approach: {alt_e}")
                return None
        
        # Process the response
        print(f"\n🔍 DEBUG: Starting to process response parts...")
        print(f"🔍 DEBUG: Total parts to process: {len(response.candidates[0].content.parts)}")
        
        for i, part in enumerate(response.candidates[0].content.parts, 1):
            print(f"\n🔍 DEBUG: Processing part {i}/{len(response.candidates[0].content.parts)}")
            print(f"🔍 DEBUG: Part {i} type: {type(part)}")
            print(f"🔍 DEBUG: Part {i} attributes: {dir(part)}")
            print(f"🔍 DEBUG: Part {i} has text: {hasattr(part, 'text') and part.text is not None}")
            print(f"🔍 DEBUG: Part {i} has inline_data: {hasattr(part, 'inline_data') and part.inline_data is not None}")
            print(f"🔍 DEBUG: Part {i} has file_data: {hasattr(part, 'file_data') and part.file_data is not None}")
            
            if part.text is not None:
                print(f"📄 Text response: {part.text}")
            elif hasattr(part, 'inline_data') and part.inline_data is not None:
                # Check if inline_data actually contains data
                print(f"🔍 DEBUG: inline_data object: <binary data present>")
                print(f"🔍 DEBUG: inline_data type: {type(part.inline_data)}")
                print(f"🔍 DEBUG: inline_data attributes: {dir(part.inline_data)}")
                
                # Try different ways to access the data
                data_found = False
                image_data = None
                
                # Method 1: Check for .data attribute (THIS IS THE CORRECT ONE)
                if hasattr(part.inline_data, 'data') and part.inline_data.data:
                    print(f"🔍 DEBUG: Found data in .data attribute, length: {len(part.inline_data.data)}")
                    print(f"🔍 DEBUG: .data type: {type(part.inline_data.data)}")
                    data_found = True
                    image_data = part.inline_data.data
                    print(f"✅ SUCCESS: Using .data attribute - this is the correct path!")
                
                # Method 2: Check for .bytes attribute (fallback)
                elif hasattr(part.inline_data, 'bytes') and part.inline_data.bytes:
                    print(f"🔍 DEBUG: Found data in .bytes attribute, length: {len(part.inline_data.bytes)}")
                    print(f"🔍 DEBUG: .bytes type: {type(part.inline_data.bytes)}")
                    data_found = True
                    image_data = part.inline_data.bytes
                
                # Method 3: Check for .content attribute (fallback)
                elif hasattr(part.inline_data, 'content') and part.inline_data.content:
                    print(f"🔍 DEBUG: Found data in .content attribute, length: {len(part.inline_data.content)}")
                    print(f"🔍 DEBUG: .content type: {type(part.inline_data.content)}")
                    data_found = True
                    image_data = part.inline_data.content
                
                # Method 4: Try to access the object directly (fallback)
                elif part.inline_data:
                    print(f"🔍 DEBUG: inline_data object is truthy, trying to use it directly")
                    try:
                        if hasattr(part.inline_data, '__len__'):
                            print(f"🔍 DEBUG: inline_data has length: {len(part.inline_data)}")
                            print(f"🔍 DEBUG: inline_data type: {type(part.inline_data)}")
                            data_found = True
                            image_data = part.inline_data
                        else:
                            print(f"🔍 DEBUG: inline_data has no length method")
                    except Exception as e:
                        print(f"🔍 DEBUG: Error checking inline_data length: {e}")
                
                # Method 5: Try to convert to bytes if it's a different type (fallback)
                if not data_found and part.inline_data:
                    try:
                        print(f"🔍 DEBUG: Trying to convert inline_data to bytes...")
                        if hasattr(part.inline_data, 'encode'):
                            image_data = part.inline_data.encode('utf-8')
                            data_found = True
                            print(f"🔍 DEBUG: Successfully encoded to bytes, length: {len(image_data)}")
                        elif hasattr(part.inline_data, 'tobytes'):
                            image_data = part.inline_data.tobytes()
                            data_found = True
                            print(f"🔍 DEBUG: Successfully converted to bytes, length: {len(image_data)}")
                        else:
                            print(f"🔍 DEBUG: No conversion method available")
                    except Exception as e:
                        print(f"🔍 DEBUG: Error converting to bytes: {e}")
                
                # CRITICAL: Check if we found data in the .data attribute (the correct path)
                if not data_found and hasattr(part.inline_data, 'data'):
                    print(f"🔍 DEBUG: CRITICAL CHECK: inline_data.data exists but wasn't caught above")
                    print(f"🔍 DEBUG: inline_data.data value: {part.inline_data.data is not None}")
                    if part.inline_data.data:
                        print(f"🔍 DEBUG: inline_data.data length: {len(part.inline_data.data)}")
                        print(f"🔍 DEBUG: inline_data.data type: {type(part.inline_data.data)}")
                        data_found = True
                        image_data = part.inline_data.data
                        print(f"✅ SUCCESS: Found data in .data attribute during critical check!")
                    else:
                        print(f"🔍 DEBUG: inline_data.data is empty/None")
                
                if data_found:
                    print(f"✅ SUCCESS: Found image data in part {i}")
                    print(f"🔍 DEBUG: Image data type: {type(image_data)}")
                    print(f"🔍 DEBUG: Image data length: {len(image_data)}")
                    
                    # Save the image with clean naming convention (no timestamp)
                    filename = f"{keyword}_{video_id}.png"
                    filepath = os.path.join(PROMPTED_OUTPUT_DIR, filename)
                    
                    # Save image from bytes
                    try:
                        image = Image.open(io.BytesIO(image_data))
                        print(f"🔍 DEBUG: Image loaded from bytes, size: {image.size}")
                        image.save(filepath)
                        print(f"🔍 DEBUG: Image saved to: {filepath}")
                        
                        # Upload to Azure Blob Storage
                        print(f"🔄 Uploading image to Azure...")
                        blob_url = upload_to_azure(filepath, keyword, filename)
                        
                        # Save to database
                        if blob_url:
                            print(f"🔄 Saving inspiration to database...")
                            inspiration_name = f"{keyword}_{video_id}"
                            save_to_database(inspiration_name, blob_url, atoms)
                        
                        print(f"✅ Generated image: {filepath}")
                        return {
                            'local_path': filepath,
                            'blob_url': blob_url,
                            'filename': filename
                        }
                    except Exception as e:
                        print(f"❌ ERROR saving image: {e}")
                        print(f"🔍 DEBUG: Exception type: {type(e)}")
                        import traceback
                        traceback.print_exc()
                        continue
                else:
                    print(f"🔍 DEBUG: No image data found in inline_data")
                    print(f"🔍 DEBUG: inline_data.data exists: {hasattr(part.inline_data, 'data')}")
                    if hasattr(part.inline_data, 'data'):
                        print(f"🔍 DEBUG: inline_data.data value: <binary data present>")
                        print(f"🔍 DEBUG: inline_data.data type: {type(part.inline_data.data)}")
                        if part.inline_data.data:
                            print(f"🔍 DEBUG: inline_data.data length: {len(part.inline_data.data)}")
                        else:
                            print(f"🔍 DEBUG: inline_data.data is empty/None")
            elif hasattr(part, 'file_data') and part.file_data is not None:
                print(f"🔍 DEBUG: Found file_data in part {i}")
                print(f"🔍 DEBUG: file_data type: {type(part.file_data)}")
                print(f"🔍 DEBUG: file_data attributes: {dir(part.file_data)}")
                continue
            else:
                print(f"🔍 DEBUG: Part {i} has no recognizable data type")
                print(f"🔍 DEBUG: Part {i} is empty or unknown format")
        
        print(f"\n❌ No image generated after processing all parts")
        print(f"🔍 DEBUG: Processed {len(response.candidates[0].content.parts)} parts but found no image data")
        return None
        
    except Exception as e:
        print(f"❌ ERROR generating image: {e}")
        print(f"🔍 DEBUG: Exception type: {type(e)}")
        import traceback
        print(f"🔍 DEBUG: Full traceback:")
        traceback.print_exc()
        return None

def process_video(video_data, keyword, video_id):
    """Process a single video: download, extract frame, and clean up"""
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
            print(f"Available keys: {list(video_data.keys())}")
            if 'video' in video_data:
                print(f"Video keys: {list(video_data['video'].keys())}")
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
            # Extract the first frame
            screenshot_path = extract_first_frame(video_path, keyword, video_id)
            
            if screenshot_path:
                # Generate atomic components using Google AI
                print(f"Generating atomic components for {video_id}...")
                atoms = generate_prompt_from_image(screenshot_path, keyword, video_id)
                if atoms:
                    # Generate new image using AI with atomic components
                    print(f"Generating new image for {video_id}...")
                    ai_result = generate_image_with_ai(atoms, keyword, video_id, None)
                    
                    if ai_result and isinstance(ai_result, dict):
                        print(f"✓ Complete pipeline successful for {video_id}")
                        print(f"   📁 Local file: {ai_result['local_path']}")
                        if ai_result['blob_url']:
                            print(f"   ☁️ Blob URL: {ai_result['blob_url']}")
                        return ai_result
                    elif ai_result:
                        # Handle legacy return format (just filepath)
                        print(f"✓ Complete pipeline successful for {video_id} (legacy format)")
                        return {'local_path': ai_result, 'blob_url': None, 'filename': os.path.basename(ai_result)}
                    else:
                        print(f"⚠ AI image generation failed for {video_id}, but screenshot saved")
                        print(f"   📁 Screenshot saved: {screenshot_path}")
                        print(f"   ⚠️ No AI-generated image created")
                        print(f"   ⚠️ No database entry created (requires blob_link)")
                        
                        # Return fallback result with just the screenshot
                        return {
                            'local_path': screenshot_path, 
                            'blob_url': None, 
                            'filename': os.path.basename(screenshot_path),
                            'status': 'screenshot_only',
                            'message': 'AI image generation failed, only screenshot available'
                        }
                else:
                    print(f"⚠ Atomic component generation failed for {video_id}, but screenshot saved")
                    print(f"   📁 Screenshot saved: {screenshot_path}")
                    print(f"   ⚠️ No atomic components generated")
                    print(f"   ⚠️ No AI image generation attempted")
                    print(f"   ⚠️ No database entry created (requires atoms and blob_link)")
                    
                    # Return fallback result with just the screenshot
                    return {
                        'local_path': screenshot_path, 
                        'blob_url': None, 
                        'filename': os.path.basename(screenshot_path),
                        'status': 'screenshot_only',
                        'message': 'Atomic component generation failed, only screenshot available'
                    }
            else:
                print(f"Failed to extract frame from video {video_id}")
                return None
        else:
            print(f"Failed to download video {video_id}")
            return None
            
    except Exception as e:
        print(f"Error processing video {video_id}: {e}")
        return None

def search_and_download_videos(keyword):
    """Search for videos with a keyword and download up to MAX_VIDEOS_PER_KEYWORD videos"""
    print(f"\n=== Processing keyword: {keyword} ===")
    
    conn = http.client.HTTPSConnection("tiktok-api23.p.rapidapi.com", context=ssl_context)
    headers = {
        'x-rapidapi-key': "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a",
        'x-rapidapi-host': "tiktok-api23.p.rapidapi.com"
    }
    
    cursor = 0
    search_id = 0
    videos_downloaded = 0
    page = 0
    
    try:
        while videos_downloaded < MAX_VIDEOS_PER_KEYWORD and page < 20:  # Limit pages to avoid infinite loops
            page += 1
            print(f"Searching page {page} for keyword '{keyword}'...")
            
            url = f"/api/search/video?keyword={keyword.replace(' ', '%20')}&cursor={cursor}&search_id={search_id}"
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
                    if not periodic_db_health_check():
                        print("⚠️ Database connection test failed before processing videos")
                        print("🔍 Continuing with video processing, but database saves may fail")
                    
                    # Process videos with threading for better performance
                    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                        # Submit video processing tasks
                        future_to_video = {}
                        for i, item in enumerate(items):
                            if videos_downloaded >= MAX_VIDEOS_PER_KEYWORD:
                                break
                            
                            video_id = item.get('id', f"unknown_{i}")
                            future = executor.submit(process_video, item, keyword, video_id)
                            future_to_video[future] = video_id
                        
                        # Process completed tasks with progress tracking
                        completed = 0
                        for future in as_completed(future_to_video):
                            video_id = future_to_video[future]
                            
                            # Periodic database health check every 10 videos
                            if completed > 0 and completed % 10 == 0:
                                print(f"🔍 Performing periodic database health check...")
                                if not periodic_db_health_check():
                                    print("⚠️ Database health check failed, but continuing...")
                            
                            try:
                                result = future.result()
                                if result and isinstance(result, dict) and result.get('local_path'):
                                    # Check if we have a complete result with blob_url
                                    if result.get('blob_url'):
                                        videos_downloaded += 1
                                        completed += 1
                                        print(f"✓ Successfully processed video {video_id} ({videos_downloaded}/{MAX_VIDEOS_PER_KEYWORD})")
                                        print(f"   ☁️ Uploaded to Azure: {result['blob_url']}")
                                        print(f"   📁 File: {result['filename']}")
                                    else:
                                        # Partial result - screenshot only
                                        completed += 1
                                        print(f"⚠ Partially processed video {video_id} - screenshot only")
                                        print(f"   📁 Screenshot: {result['local_path']}")
                                        print(f"   ⚠️ Status: {result.get('status', 'unknown')}")
                                        print(f"   ⚠️ Message: {result.get('message', 'No message')}")
                                elif result:
                                    # Handle legacy format
                                    videos_downloaded += 1
                                    completed += 1
                                    print(f"✓ Successfully processed video {video_id} (legacy format) ({videos_downloaded}/{MAX_VIDEOS_PER_KEYWORD})")
                                else:
                                    print(f"✗ Failed to process video {video_id}")
                                
                                if videos_downloaded >= MAX_VIDEOS_PER_KEYWORD:
                                    break
                                    
                            except Exception as e:
                                print(f"✗ Error processing video {video_id}: {e}")
                                import traceback
                                traceback.print_exc()
                        
                        print(f"Page {page} completed: {completed}/{len(items)} items processed successfully")
                    
                    # Update cursor for next page
                    if 'cursor' in json_data:
                        cursor = json_data['cursor']
                    else:
                        print("No cursor found for next page")
                        break
                        
                    # Add delay to avoid rate limiting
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
    
    print(f"Completed keyword '{keyword}': Downloaded {videos_downloaded} videos")
    return videos_downloaded

def main():
    """Main function to process all keywords"""
    keywords = ["me core"]  # Add more keywords as needed
    
    print("=== TikTok Video Downloader ===")
    print(f"Target: {MAX_VIDEOS_PER_KEYWORD} videos per keyword")
    print(f"Keywords: {', '.join(keywords)}")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Max concurrent workers: {MAX_WORKERS}")
    print("=" * 50)
    
    # Ensure database connection is healthy before starting
    if not ensure_db_connection():
        print("⚠️ Database connection not available - some operations may fail")
        print("🔍 Continuing with video processing, but database saves will be skipped")
    
    total_videos = 0
    keyword_results = {}
    
    for i, keyword in enumerate(keywords, 1):
        print(f"\n[{i}/{len(keywords)}] Processing keyword: {keyword}")
        videos_count = search_and_download_videos(keyword)
        total_videos += videos_count
        keyword_results[keyword] = videos_count
        
        # Add delay between keywords to avoid rate limiting
        if i < len(keywords):  # Don't sleep after the last keyword
            print(f"Waiting 2 seconds before next keyword...")
            time.sleep(2)
    
    # Print summary
    print_summary(keyword_results, total_videos)
    
    # Close database connection
    if db_connection:
        db_connection.close()
        print("✅ Database connection closed")

def print_summary(keyword_results, total_videos):
    """Print a detailed summary of the download results"""
    print("\n" + "=" * 50)
    print("=== DOWNLOAD SUMMARY ===")
    print("=" * 50)
    
    for keyword, count in keyword_results.items():
        status = "✓ COMPLETE" if count >= MAX_VIDEOS_PER_KEYWORD else f"⚠ PARTIAL ({count}/{MAX_VIDEOS_PER_KEYWORD})"
        print(f"{keyword:15} : {status}")
    
    print("-" * 50)
    print(f"Total videos processed: {total_videos}")
    print(f"Expected total: {len(keyword_results) * MAX_VIDEOS_PER_KEYWORD}")
    print(f"Success rate: {(total_videos / (len(keyword_results) * MAX_VIDEOS_PER_KEYWORD) * 100):.1f}%")
    print(f"Screenshots saved to: {OUTPUT_DIR}")
    
    if total_videos > 0:
        print(f"\n🎉 Download completed successfully!")
        print(f"📁 Check {OUTPUT_DIR} for your inspiration screenshots")
    else:
        print(f"\n❌ No videos were downloaded. Check the logs above for errors.")

if __name__ == "__main__":
    main()

    