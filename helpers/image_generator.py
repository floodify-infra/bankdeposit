import dotenv
dotenv.load_dotenv()

import requests
import json
import os
import urllib3
import time
from pathlib import Path

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class ImageGenerator:
    def __init__(self):
        self.api_key = os.getenv("MJ_API_KEY")
        self.base_url = "https://cl.imagineapi.dev"
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        # Create directories for saving images
        self.images_dir = "generated_images"
        os.makedirs(self.images_dir, exist_ok=True)

    def generate_image(self, prompt):
        """Generate an image using ImagineAPI - this should return 4 images"""
        data = {"prompt": prompt}

        try:
            response = requests.post(
                f"{self.base_url}/items/images/",
                json=data,
                headers=self.headers,
                verify=True,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                response_data = response.json()
                return response_data['data']['id']
            else:
                print(f"❌ Error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Request failed: {e}")
            return None

    def check_image_status(self, job_id):
        """Check the status of an image generation job"""
        try:
            response = requests.get(
                f"{self.base_url}/items/images/{job_id}",
                headers=self.headers,
                verify=True,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()['data']
            else:
                return None
                
        except Exception as e:
            return None

    def wait_for_completion(self, job_id, max_wait_time=300):
        """Wait for image generation to complete"""
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            status_data = self.check_image_status(job_id)
            
            if status_data:
                status = status_data['status']
                
                if status == 'completed':
                    return status_data
                elif status == 'failed':
                    return None
                elif status == 'pending':
                    pass
                else:
                    pass
            
            time.sleep(10)  # Wait 10 seconds before checking again
        
        return None

    def download_image(self, url, filename):
        """Download and save an image"""
        try:
            response = requests.get(url, verify=True, timeout=30)
            if response.status_code == 200:
                filepath = os.path.join(self.images_dir, filename)
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                return filepath
            else:
                return None
        except Exception as e:
            return None

    def generate_images_from_prompt(self, prompt):
        """Generate 4 images from a prompt and return their filepaths"""
        # Generate the images
        job_id = self.generate_image(prompt)
        if not job_id:
            return None
        
        # Wait for completion
        result = self.wait_for_completion(job_id)
        if not result:
            return None
        
        # Check for images in upscaled_urls
        if 'upscaled_urls' in result and result['upscaled_urls']:
            image_urls = result['upscaled_urls']
            filepaths = []
            
            # Download each image
            for i, image_url in enumerate(image_urls, 1):
                image_filename = f"prompt_{int(time.time())}_{i}.jpg"
                filepath = self.download_image(image_url, image_filename)
                if filepath:
                    filepaths.append(filepath)
            
            return filepaths if len(filepaths) == 4 else None
        
        return None

def generate_images(prompt):
    """
    Generate 4 images from a prompt and return their filepaths.
    
    Args:
        prompt (str): The prompt to generate images from
        
    Returns:
        list: List of 4 filepaths to the generated images, or None if failed
    """
    generator = ImageGenerator()
    return generator.generate_images_from_prompt(prompt)
