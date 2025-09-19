#!/usr/bin/env python3
"""
Generate overlays from inspirations using Gemini AI
This script:
1. Iterates through inspirations table with new 8-atom schema
2. Uses Gemini Flash 2.5 to generate change prompts
3. Downloads reference images from blob links
4. Uses Gemini Flash Lite 2.5 to create overlays
5. Saves results to static/inspiration_overlays
"""

import os
import sys
import json
import time
import random
import requests
import google.generativeai as genai
from google import genai as genai_client
from PIL import Image
import io
import pymysql
import shutil
from config import GOOGLE_API_KEY
import logging
from dotenv import load_dotenv
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from queue import Queue
import uuid

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('generate_overlays.log'),
        logging.StreamHandler()
    ]
)

# Database Configuration - Set defaults if environment variables are not available
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "bankdeposit")
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_SSL = os.getenv("MYSQL_SSL", "/Users/joe/desktop/ssl_certificate.pem")

# Azure Configuration
AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
AZURE_BLOB_CONTAINER = os.getenv("AZURE_BLOB_CONTAINER")

# Configure Gemini
genai.configure(api_key=GOOGLE_API_KEY)

# Initialize Azure client if available
azure_client = None
if AZURE_STORAGE_CONNECTION_STRING and AZURE_BLOB_CONTAINER:
    try:
        from azure.storage.blob import BlobServiceClient
        azure_client = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
        # Test connection
        azure_client.get_container_client(AZURE_BLOB_CONTAINER).get_container_properties()
        logging.info("Azure Blob Storage initialized")
    except Exception as e:
        logging.warning(f"Azure initialization failed: {e}")
        azure_client = None
else:
    logging.info("Azure environment variables not found - blob uploads will be skipped")

# Output directory
OUTPUT_DIR = "static/inspiration_overlays"

# Multithreading configuration
OVERLAYS_PER_INSPIRATION = 100
MAX_WORKERS = 10  # Number of concurrent threads
RATE_LIMIT_DELAY = 1  # Delay between API calls in seconds

# New 8-atom schema configuration
ALL_ATOMS = ['subject', 'setting', 'palette', 'motion', 'perspective', 'texture', 'lighting', 'mood']
ATOM_PRIORITY = ['subject', 'setting', 'motion', 'perspective', 'texture', 'lighting', 'palette', 'mood']

def create_output_directory():
    """Create the output directory if it doesn't exist"""
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        logging.info(f"Created output directory: {OUTPUT_DIR}")

def get_database_connection():
    """Initialize database connection"""
    try:
        # Create database connection with SSL
        db_connection = pymysql.connect(
            host=MYSQL_HOST,
            database=MYSQL_DATABASE,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            ssl={'ca': MYSQL_SSL} if os.path.exists(MYSQL_SSL) else None
        )
        logging.info("Database connection established")
        return db_connection
    except Exception as e:
        logging.error(f"Database connection failed: {e}")
        logging.info("Falling back to local image processing mode")
        return None

def get_inspirations():
    """Fetch all inspirations from the database with new 8-atom schema or fall back to local images"""
    db_connection = get_database_connection()
    if not db_connection:
        logging.info("Database connection not available, using local images")
        return get_local_inspirations()
    
    try:
        cursor = db_connection.cursor(pymysql.cursors.DictCursor)
        query = """
        SELECT id, name, subject_atom, setting_atom, palette_atom, motion_atom, 
               perspective_atom, texture_atom, lighting_atom, mood_atom, 
               model, blob_link, constant
        FROM inspirations
        WHERE blob_link IS NOT NULL AND blob_link != ''
        """
        cursor.execute(query)
        inspirations = cursor.fetchall()
        logging.info(f"Found {len(inspirations)} inspirations with blob links")
        return inspirations
    except Exception as e:
        logging.error(f"Error fetching inspirations: {e}")
        logging.info("Falling back to local images")
        return get_local_inspirations()
    finally:
        if db_connection:
            cursor.close()
            db_connection.close()

def get_local_inspirations():
    """Get inspirations from local image files when database is not available"""
    inspirations_dir = "static/inspirations"
    if not os.path.exists(inspirations_dir):
        logging.error(f"Inspirations directory not found: {inspirations_dir}")
        return []
    
    # Get all image files
    image_files = [f for f in os.listdir(inspirations_dir) 
                   if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
    
    inspirations = []
    for i, image_file in enumerate(image_files):
        # Parse filename to extract information
        # Format: "me core_7274247994839616773_frame1.jpg"
        parts = image_file.replace('.jpg', '').split('_')
        
        inspiration_data = {
            'id': i + 1,
            'name': image_file,
            'subject_atom': parts[0] if len(parts) > 0 else 'Unknown',
            'setting_atom': parts[1] if len(parts) > 1 else 'Unknown',
            'palette_atom': parts[2] if len(parts) > 2 else 'Unknown',
            'motion_atom': parts[3] if len(parts) > 3 else 'Unknown',
            'perspective_atom': 'Unknown',  # New atom
            'texture_atom': 'Unknown',      # New atom
            'lighting_atom': 'Unknown',     # New atom
            'mood_atom': 'Unknown',         # New atom
            'model': 'local',
            'blob_link': os.path.join(inspirations_dir, image_file),
            'constant': ''  # No constant for local files
        }
        inspirations.append(inspiration_data)
    
    logging.info(f"Found {len(inspirations)} local inspiration images")
    return inspirations

def download_image_from_blob(blob_link, inspiration_id):
    """Download image from blob link or copy local file"""
    try:
        # Create a temporary filename
        temp_filename = f"temp_inspiration_{inspiration_id}.jpg"
        temp_path = os.path.join(OUTPUT_DIR, temp_filename)
        
        # Check if it's a local file or blob link
        if os.path.exists(blob_link):
            # It's a local file, copy it
            import shutil
            shutil.copy2(blob_link, temp_path)
            logging.info(f"Copied local image for inspiration {inspiration_id}")
        else:
            # It's a blob link, download it
            response = requests.get(blob_link, timeout=30)
            response.raise_for_status()
            
            # Save the image
            with open(temp_path, 'wb') as f:
                f.write(response.content)
            
            logging.info(f"Downloaded image for inspiration {inspiration_id}")
        
        return temp_path
    except Exception as e:
        logging.error(f"Error processing image for inspiration {inspiration_id}: {e}")
        return None

def generate_change_prompt(inspiration_data, overlay_num=0):
    """Use Gemini Flash 2.5 to generate a unique change prompt with consistent 3-atom changes
    
    The distribution logic:
    - <3 atoms available: change all available atoms
    - 3+ atoms available: always change exactly 3 atoms
    
    This ensures consistent, substantial changes across all atomic components.
    """
    try:
        # Get all available atoms from the new schema
        atoms = {
            'subject': inspiration_data.get('subject_atom', 'Unknown'),
            'setting': inspiration_data.get('setting_atom', 'Unknown'),
            'palette': inspiration_data.get('palette_atom', 'Unknown'),
            'motion': inspiration_data.get('motion_atom', 'Unknown'),
            'perspective': inspiration_data.get('perspective_atom', 'Unknown'),
            'texture': inspiration_data.get('texture_atom', 'Unknown'),
            'lighting': inspiration_data.get('lighting_atom', 'Unknown'),
            'mood': inspiration_data.get('mood_atom', 'Unknown')
        }
        
        # Filter out 'Unknown' atoms
        valid_atoms = {k: v for k, v in atoms.items() if v != 'Unknown'}
        
        if not valid_atoms:
            # Fallback if no valid atoms
            valid_atoms = {
                'subject': 'person', 'setting': 'indoor', 'palette': 'colorful', 
                'motion': 'static', 'perspective': 'medium shot', 'texture': 'smooth', 
                'lighting': 'natural', 'mood': 'neutral'
            }
        
        # Get the constant atom that should never be changed
        constant_atom = inspiration_data.get('constant', '').strip()
        
        # Filter out atoms that should be excluded due to constant overlap
        valid_atoms = {}
        for k, v in atoms.items():
            if v != 'Unknown':
                # Check if this atom should be excluded due to constant overlap
                should_exclude = False
                
                if constant_atom and constant_atom.lower() != 'unknown':
                    # Check if this atom key matches the constant atom key
                    if k.lower() == constant_atom.lower():
                        should_exclude = True
                        logging.info(f"Excluding {k} '{v}' - atom key matches constant '{constant_atom}'")
                    
                    # Also check if the atom value contains information about the constant
                    else:
                        constant_lower = constant_atom.lower().strip()
                        atom_lower = v.lower().strip()
                        
                        # Direct exact match (case-insensitive) - atom value matches constant
                        if constant_lower == atom_lower:
                            should_exclude = True
                            logging.info(f"Excluding {k} '{v}' - exact match with constant '{constant_atom}'")
                        
                        # Check if constant is contained within the atom value
                        elif constant_lower in atom_lower:
                            should_exclude = True
                            logging.info(f"Excluding {k} '{v}' - contains constant '{constant_atom}'")
                        
                        # Check if atom value is contained within the constant
                        elif atom_lower in constant_lower:
                            should_exclude = True
                            logging.info(f"Excluding {k} '{v}' - contained within constant '{constant_atom}'")
                        
                        # Check for significant word overlap (more than 2 common words)
                        else:
                            import re
                            constant_words = set(re.findall(r'\b\w+\b', constant_lower))
                            atom_words = set(re.findall(r'\b\w+\b', atom_lower))
                            
                            # Remove common stop words that might cause false exclusions
                            stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'can', 'this', 'that', 'these', 'those'}
                            constant_words = constant_words - stop_words
                            atom_words = atom_words - stop_words
                            
                            if len(constant_words) > 0 and len(atom_words) > 0:
                                overlap = constant_words & atom_words
                                # Exclude only if there's substantial overlap (more than 2 significant words)
                                if len(overlap) > 2:
                                    should_exclude = True
                                    logging.info(f"Excluding {k} '{v}' - significant word overlap with constant '{constant_atom}': {overlap}")
                
                if not should_exclude:
                    valid_atoms[k] = v
        
        if not valid_atoms:
            # Fallback if no valid atoms
            valid_atoms = {
                'subject': 'person', 'setting': 'indoor', 'palette': 'colorful', 
                'motion': 'static', 'perspective': 'medium shot', 'texture': 'smooth', 
                'lighting': 'natural', 'mood': 'neutral'
            }
        
        # Calculate how many atoms we can change using 3-(N-1) uniform distribution
        total_atoms = len(valid_atoms)
        
        # Use the new atom priority system for the 8-atom schema
        available_atoms_sorted = [atom for atom in ATOM_PRIORITY if atom in valid_atoms]
        
        if total_atoms < 3:
            # If fewer than 3 atoms available, change all available atoms
            num_atoms_to_change = total_atoms - 1
        else:
            # For 3+ atoms, always change exactly 3 atoms
            num_atoms_to_change = int(random.uniform(3, total_atoms - 1))
        
        # Select atoms to change uniformly across all available atoms
        # No special preference for certain atoms - truly random selection
        atoms_to_change = random.sample(available_atoms_sorted, num_atoms_to_change)
        
        # Double-check: ensure constant atom is never selected for change
        if constant_atom and constant_atom.lower() != 'unknown':
            # The constant atom is the atom key (e.g., 'subject', 'setting', etc.)
            constant_key = constant_atom.lower().strip()
            
            # If constant atom was somehow included, remove it and replace with another
            if constant_key in atoms_to_change:
                logging.warning(f"Constant atom '{constant_atom}' was selected for change! Removing it and replacing with another atom.")
                atoms_to_change.remove(constant_key)
                # Find another atom to replace it
                remaining_atoms = [k for k in valid_atoms.keys() if k not in atoms_to_change]
                if remaining_atoms:
                    replacement = random.choice(remaining_atoms)
                    atoms_to_change.append(replacement)
                    logging.info(f"Replaced constant atom '{constant_atom}' with: {replacement}")
                else:
                    logging.error(f"No replacement atoms available after removing constant '{constant_atom}'")
        
        # Log which atoms are being changed and which were excluded
        if constant_atom:
            excluded_atoms = {k: v for k, v in atoms.items() if k not in valid_atoms and v != 'Unknown'}
            if excluded_atoms:
                logging.info(f"Inspiration {inspiration_data.get('id', 'Unknown')}: Excluded atoms containing constant '{constant_atom}': {excluded_atoms}")
        
        logging.info(f"Inspiration {inspiration_data.get('id', 'Unknown')}: Using consistent 3-atom change strategy")
        logging.info(f"Inspiration {inspiration_data.get('id', 'Unknown')}: Changing {num_atoms_to_change} atoms: {atoms_to_change} from available: {list(valid_atoms.keys())}")
        if constant_atom:
            logging.info(f"Inspiration {inspiration_data.get('id', 'Unknown')}: Constant atom '{constant_atom}' is protected and will not be changed")
        
        # Create specific instructions for the selected atoms
        change_instructions = []
        for atom in atoms_to_change:
            if atom == 'subject':
                change_instructions.append(f"Change the subject to a completely different person, object, or focal point")
            elif atom == 'setting':
                change_instructions.append(f"Change the setting to a completely different environment or location")
            elif atom == 'palette':
                change_instructions.append(f"Change the palette to a completely different color scheme")
            elif atom == 'motion':
                change_instructions.append(f"Change the motion to a completely different movement style")
            elif atom == 'perspective':
                change_instructions.append(f"Change the perspective to a completely different camera angle or viewpoint")
            elif atom == 'texture':
                change_instructions.append(f"Change the texture to completely different surface qualities")
            elif atom == 'lighting':
                change_instructions.append(f"Change the lighting to a completely different lighting setup or atmosphere")
            elif atom == 'mood':
                change_instructions.append(f"Change the mood to a completely different emotional atmosphere")
        
        change_text = " and ".join(change_instructions)
        
        # Create the prompt for Gemini with randomized variation
        prompt = f"""
        You are an AI image generation expert. Create a very short, direct change prompt.
        
        Current elements:
        Subject: {inspiration_data.get('subject_atom', 'Unknown')}
        Setting: {inspiration_data.get('setting_atom', 'Unknown')}
        Palette: {inspiration_data.get('palette_atom', 'Unknown')}
        Motion: {inspiration_data.get('motion_atom', 'Unknown')}
        Perspective: {inspiration_data.get('perspective_atom', 'Unknown')}
        Texture: {inspiration_data.get('texture_atom', 'Unknown')}
        Lighting: {inspiration_data.get('lighting_atom', 'Unknown')}
        Mood: {inspiration_data.get('mood_atom', 'Unknown')}
        
        Change request: {change_text}
        
        Create a very short change prompt (max 2-3 sentences) that:
        1. Starts with "Change the..."
        2. Is creative and interesting (but doesn't need to be extreme)
        3. Is completely different from previous variations
        4. Changes all the requested elements in a cohesive way
        
        Keep the prompt brief and direct. Focus only on what to change, not what to preserve.
        Make the changes interesting and varied while maintaining visual coherence.
        """
        
        # Use Gemini Flash 2.5 (gemini-1.5-flash)
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content(prompt)
        
        if response.text:
            change_prompt = response.text.strip()
            logging.info(f"Generated change prompt: {change_prompt}")
            return change_prompt
        else:
            logging.error("No response from Gemini")
            return None
            
    except Exception as e:
        logging.error(f"Error generating change prompt: {e}")
        return None

def create_overlay_with_gemini(change_prompt, reference_image_path, inspiration_id, overlay_num=0):
    """Use Gemini Flash 2.5 to create an overlay image based on change prompt and reference image"""
    try:
        # Load the reference image as PIL Image object
        reference_image = Image.open(reference_image_path)
        
        # Create the prompt for image generation
        image_prompt = f"""
        Create a new image based on this reference image and the following change request:
        
        {change_prompt}
        
        The new image should:
        1. Maintain the same composition and style as the reference
        2. Apply the requested changes creatively
        3. Have the same aspect ratio and quality
        4. Be suitable for social media content
        5. Contain NO TEXT, NO WORDS, NO LETTERS, NO NUMBERS, NO SYMBOLS, NO WRITING of any kind
        """
        
        # Use the correct Gemini API approach from find_inspirations.py
        # Create a client for image generation
        client = genai_client.Client(api_key=GOOGLE_API_KEY)
        logging.info(f"Created Gemini client for image generation for inspiration {inspiration_id}")
        
        # Prepare contents for Gemini - pass PIL Image object directly
        contents = [image_prompt, reference_image]
        
        # Use the client to generate content with the IMAGE GENERATION model
        response = client.models.generate_content(
            model="gemini-2.5-flash-image-preview",  # This model supports image generation
            contents=contents
        )
        
        logging.info(f"Received response from Gemini for inspiration {inspiration_id}")
        
        # Process the response to find image data
        if hasattr(response, 'candidates') and response.candidates:
            for i, part in enumerate(response.candidates[0].content.parts, 1):
                logging.info(f"Processing part {i} for inspiration {inspiration_id}")
                
                if hasattr(part, 'inline_data') and part.inline_data is not None:
                    # Check if inline_data actually contains data
                    data_found = False
                    
                    # Method 1: Check for .data attribute
                    if hasattr(part.inline_data, 'data') and part.inline_data.data:
                        logging.info(f"Found data in .data attribute for inspiration {inspiration_id}, length: {len(part.inline_data.data)}")
                        data_found = True
                        image_data = part.inline_data.data
                    
                    # Method 2: Check for .bytes attribute
                    elif hasattr(part.inline_data, 'bytes') and part.inline_data.bytes:
                        logging.info(f"Found data in .bytes attribute for inspiration {inspiration_id}, length: {len(part.inline_data.bytes)}")
                        data_found = True
                        image_data = part.inline_data.bytes
                    
                    # Method 3: Check for .content attribute
                    elif hasattr(part.inline_data, 'content') and part.inline_data.content:
                        logging.info(f"Found data in .content attribute for inspiration {inspiration_id}, length: {len(part.inline_data.content)}")
                        data_found = True
                        image_data = part.inline_data.content
                    
                    if data_found:
                        # Save the generated image with overlay number
                        timestamp = int(time.time())
                        output_filename = f"overlay_{inspiration_id}_{overlay_num:03d}_{timestamp}.png"
                        output_path = os.path.join(OUTPUT_DIR, output_filename)
                        
                        try:
                            # Save image from bytes
                            image = Image.open(io.BytesIO(image_data))
                            image.save(output_path)
                            
                            # Get image dimensions
                            width, height = image.size
                            
                            # Upload to Azure Blob Storage
                            blob_url = upload_overlay_to_azure(output_path, inspiration_id, output_filename)
                            
                            # Insert into overlays table
                            if blob_url:
                                overlay_id = insert_overlay_to_database(
                                    name=output_filename,
                                    prompt=change_prompt,
                                    inspiration_id=inspiration_id,
                                    ext="png",
                                    duration=60.0,
                                    width=width,
                                    height=height,
                                    blob_url=blob_url
                                )
                                
                                # Insert overlay tag if overlay was successfully created
                                if overlay_id:
                                    insert_overlay_tag(overlay_id, 5673)
                            
                            logging.info(f"Created image overlay for inspiration {inspiration_id}: {output_filename}")
                            return output_path
                        except Exception as e:
                            logging.error(f"Error saving image for inspiration {inspiration_id}: {e}")
                            continue
                    else:
                        logging.info(f"No image data found in inline_data for inspiration {inspiration_id}")
        
        # If no image found, save as metadata
        timestamp = int(time.time())
        output_filename = f"overlay_{inspiration_id}_{overlay_num:03d}_{timestamp}.txt"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        with open(output_path, 'w') as f:
            f.write(f"Change Prompt: {change_prompt}\n")
            f.write(f"Response Type: {type(response)}\n")
            f.write(f"Reference Image: {reference_image_path}\n")
            f.write(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            
            # Add response information
            if hasattr(response, 'candidates') and response.candidates:
                f.write(f"Response Candidates: {len(response.candidates)}\n")
                if response.candidates[0].content.parts:
                    f.write(f"Response Parts: {len(response.candidates[0].content.parts)}\n")
                    for i, part in enumerate(response.candidates[0].content.parts):
                        f.write(f"\nPart {i}:\n")
                        f.write(f"  Type: {type(part)}\n")
                        f.write(f"  Has inline_data: {hasattr(part, 'inline_data')}\n")
                        if hasattr(part, 'inline_data') and part.inline_data:
                            f.write(f"  Inline data type: {type(part.inline_data)}\n")
                            if hasattr(part.inline_data, 'data'):
                                f.write(f"  Inline data size: {len(part.inline_data.data) if part.inline_data.data else 'Empty'}\n")
        
        logging.info(f"Created metadata overlay for inspiration {inspiration_id}")
        return output_path
            
    except Exception as e:
        logging.error(f"Error creating overlay for inspiration {inspiration_id}: {e}")
        # Save error information
        timestamp = int(time.time())
        output_filename = f"overlay_{inspiration_id}_{overlay_num:03d}_{timestamp}_error.txt"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        with open(output_path, 'w') as f:
            f.write(f"Change Prompt: {change_prompt}\n")
            f.write(f"Error: {str(e)}\n")
            f.write(f"Reference Image: {reference_image_path}\n")
            f.write(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        logging.info(f"Created error overlay for inspiration {inspiration_id}")
        return output_path

def upload_overlay_to_azure(file_path, inspiration_id, filename):
    """Upload overlay file to Azure Blob Storage in the correct path structure"""
    if not azure_client:
        logging.warning("Azure not available - skipping blob upload")
        return None
    
    try:
        # Create blob path: static/reactive_overlays/inspiration_{inspiration_id}/{filename}
        blob_path = f"static/reactive_overlays/inspiration_{inspiration_id}/{filename}"
        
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
        logging.info(f"Uploaded overlay to Azure: {blob_url}")
        return blob_url
        
    except Exception as e:
        logging.error(f"Error uploading overlay to Azure: {e}")
        return None

def insert_overlay_to_database(name, prompt, inspiration_id, ext, duration, width, height, blob_url):
    """Insert overlay into the overlays table and return the overlay ID"""
    try:
        # Get database connection
        db_connection = get_database_connection()
        if not db_connection:
            logging.warning("Database not available - skipping database insert")
            return None
        
        cursor = db_connection.cursor()
        
        # Insert into overlays table with all required fields
        sql = """
        INSERT INTO overlays (name, prompt, inspiration_id, ext, duration, width, height, is_image, uploaded) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
        """
        data = (
            name,
            prompt,
            inspiration_id,
            ext,
            duration,
            width,
            height,
            1,  # is_image = 1 for image overlays
        )
        cursor.execute(sql, data)
        
        # Get the inserted overlay ID
        overlay_id = cursor.lastrowid
        
        # Commit the transaction
        db_connection.commit()
        cursor.close()
        db_connection.close()
        
        logging.info(f"Inserted overlay '{name}' into database for inspiration {inspiration_id} with ID {overlay_id}")
        return overlay_id
        
    except Exception as e:
        logging.error(f"Error inserting overlay into database: {e}")
        if 'db_connection' in locals() and db_connection:
            db_connection.rollback()
            db_connection.close()
        return None

def cleanup_temp_files(temp_image_path):
    """Clean up temporary files"""
    try:
        if temp_image_path and os.path.exists(temp_image_path):
            os.remove(temp_image_path)
            logging.info(f"Cleaned up temporary file: {temp_image_path}")
    except Exception as e:
        logging.error(f"Error cleaning up temporary file: {e}")

def get_existing_overlays_count(inspiration_id):
    """Get the count of existing overlays for a given inspiration"""
    try:
        # Get database connection
        db_connection = get_database_connection()
        if not db_connection:
            logging.warning("Database not available - assuming 0 existing overlays")
            return 0
        
        cursor = db_connection.cursor()
        
        # Count existing overlays for this inspiration
        sql = "SELECT COUNT(*) FROM overlays WHERE inspiration_id = %s"
        cursor.execute(sql, (inspiration_id,))
        count = cursor.fetchone()[0]
        
        cursor.close()
        db_connection.close()
        
        logging.info(f"Found {count} existing overlays for inspiration {inspiration_id}")
        return count
        
    except Exception as e:
        logging.error(f"Error checking existing overlays count for inspiration {inspiration_id}: {e}")
        return 0

def insert_overlay_tag(overlay_id, tag_id=5673):
    """Insert overlay tag into overlay_tags table"""
    try:
        # Get database connection
        db_connection = get_database_connection()
        if not db_connection:
            logging.warning("Database not available - skipping overlay tag insert")
            return False
        
        cursor = db_connection.cursor()
        
        # Insert into overlay_tags table
        sql = "INSERT INTO overlay_tags (overlay_id, tag_id) VALUES (%s, %s)"
        cursor.execute(sql, (overlay_id, tag_id))
        
        # Commit the transaction
        db_connection.commit()
        cursor.close()
        db_connection.close()
        
        logging.info(f"Inserted overlay tag for overlay {overlay_id} with tag_id {tag_id}")
        return True
        
    except Exception as e:
        logging.error(f"Error inserting overlay tag for overlay {overlay_id}: {e}")
        if 'db_connection' in locals() and db_connection:
            db_connection.rollback()
            db_connection.close()
        return False

def process_inspiration(inspiration_data):
    """Process a single inspiration to create multiple overlays"""
    inspiration_id = inspiration_data['id']
    
    # Check how many overlays already exist for this inspiration
    existing_count = get_existing_overlays_count(inspiration_id)
    overlays_needed = max(0, OVERLAYS_PER_INSPIRATION - existing_count)
    
    if overlays_needed == 0:
        logging.info(f"Inspiration {inspiration_id}: Already has {existing_count} overlays, no more needed")
        return True
    
    logging.info(f"Processing inspiration {inspiration_id}: {inspiration_data.get('name', 'Unknown')} - Generating {overlays_needed} overlays (already has {existing_count})")
    
    try:
        # Step 1: Download reference image once
        blob_link = inspiration_data.get('blob_link')
        if not blob_link:
            logging.error(f"No blob link for inspiration {inspiration_id}")
            return False
        
        temp_image_path = download_image_from_blob(blob_link, inspiration_id)
        if not temp_image_path:
            logging.error(f"Failed to download image for inspiration {inspiration_id}")
            return False
        
        # Step 2: Generate multiple overlays using ThreadPoolExecutor
        successful_overlays = 0
        failed_overlays = 0
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Submit overlay generation tasks
            future_to_overlay = {}
            
            for overlay_num in range(overlays_needed):
                # Generate unique change prompt for each overlay
                change_prompt = generate_change_prompt(inspiration_data, overlay_num)
                if not change_prompt:
                    failed_overlays += 1
                    continue
                
                # Submit task
                future = executor.submit(
                    create_overlay_with_gemini, 
                    change_prompt, 
                    temp_image_path, 
                    inspiration_id,
                    overlay_num
                )
                future_to_overlay[future] = overlay_num
            
            # Process completed tasks with progress tracking
            completed = 0
            for future in as_completed(future_to_overlay):
                overlay_num = future_to_overlay[future]
                completed += 1
                
                try:
                    result = future.result()
                    if result:
                        successful_overlays += 1
                        if completed % 10 == 0:  # Log every 10th completion
                            logging.info(f"Inspiration {inspiration_id}: {completed}/{overlays_needed} overlays completed ({successful_overlays} successful, {failed_overlays} failed)")
                    else:
                        failed_overlays += 1
                except Exception as e:
                    failed_overlays += 1
                    logging.error(f"Error in overlay {overlay_num + 1} for inspiration {inspiration_id}: {e}")
                
                # Rate limiting
                time.sleep(RATE_LIMIT_DELAY)
        
        # Step 3: Clean up temporary files
        cleanup_temp_files(temp_image_path)
        
        logging.info(f"Completed inspiration {inspiration_id}: {successful_overlays} successful, {failed_overlays} failed overlays")
        return successful_overlays > 0
        
    except Exception as e:
        logging.error(f"Error processing inspiration {inspiration_id}: {e}")
        return False

def main():
    """Main function to process all inspirations with multithreading"""
    logging.info("Starting overlay generation process with multithreading")
    logging.info(f"Configuration: {OVERLAYS_PER_INSPIRATION} overlays per inspiration, {MAX_WORKERS} max workers")
    
    # Create output directory
    create_output_directory()
    
    # Get all inspirations
    inspirations = get_inspirations()
    if not inspirations:
        logging.error("No inspirations found to process")
        return
    
    # Process each inspiration
    total_inspirations = len(inspirations)
    successful_inspirations = 0
    failed_inspirations = 0
    total_overlays_created = 0
    
    # Calculate total overlays needed (accounting for existing ones)
    total_overlays_needed = 0
    logging.info("Inspiration overlay status:")
    for inspiration in inspirations:
        existing_count = get_existing_overlays_count(inspiration['id'])
        overlays_needed = max(0, OVERLAYS_PER_INSPIRATION - existing_count)
        total_overlays_needed += overlays_needed
        status = "✓ COMPLETE" if overlays_needed == 0 else f"⚠ NEEDS {overlays_needed}"
        logging.info(f"  Inspiration {inspiration['id']}: {existing_count}/{OVERLAYS_PER_INSPIRATION} overlays - {status}")
    
    logging.info(f"Processing {total_inspirations} inspirations to create {total_overlays_needed} total overlays needed")
    
    for i, inspiration in enumerate(inspirations, 1):
        logging.info(f"Processing inspiration {i}/{total_inspirations}: {inspiration.get('name', 'Unknown')}")
        
        try:
            if process_inspiration(inspiration):
                successful_inspirations += 1
                # Count how many overlays were actually created for this inspiration
                existing_count = get_existing_overlays_count(inspiration['id'])
                overlays_created = max(0, OVERLAYS_PER_INSPIRATION - existing_count)
                total_overlays_created += overlays_created
            else:
                failed_inspirations += 1
            
            # Progress update
            progress = (i / total_inspirations) * 100
            logging.info(f"Progress: {progress:.1f}% ({i}/{total_inspirations})")
            
            # Add a small delay between inspirations to avoid overwhelming the system
            time.sleep(1)
            
        except Exception as e:
            logging.error(f"Unexpected error processing inspiration {inspiration['id']}: {e}")
            failed_inspirations += 1
    
    # Summary
    logging.info("=" * 60)
    logging.info("PROCESSING COMPLETE")
    logging.info("=" * 60)
    logging.info(f"Total Inspirations: {total_inspirations}")
    logging.info(f"Successful Inspirations: {successful_inspirations}")
    logging.info(f"Failed Inspirations: {failed_inspirations}")
    logging.info(f"Total Overlays Needed: {total_overlays_needed}")
    logging.info(f"Total Overlays Created: {total_overlays_created}")
    logging.info(f"Results saved to: {OUTPUT_DIR}")
    logging.info("=" * 60)

if __name__ == "__main__":
    main()
