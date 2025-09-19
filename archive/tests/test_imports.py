# Test imports only
try:
    import google.genai as genai
    print("✓ google.generativeai import successful")
except ImportError as e:
    print(f"✗ google.generativeai import failed: {e}")

try:
    from PIL import Image
    print("✓ PIL.Image import successful")
except ImportError as e:
    print(f"✗ PIL.Image import failed: {e}")

try:
    from io import BytesIO
    print("✓ io.BytesIO import successful")
except ImportError as e:
    print(f"✗ io.BytesIO import failed: {e}")

print("\nAll imports tested!")
