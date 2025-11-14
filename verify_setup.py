import os
import sys

print("Current directory:", os.getcwd())
print("\nChecking structure...")

required_files = [
    'app.py',
    'config.py',
    'models/__init__.py',
    'models/model_loader.py',
    'inference/__init__.py',
    'inference/preprocessor.py',
    'inference/segmentation.py',
    'inference/postprocessor.py',
    'ui/__init__.py',
    'ui/canvas_tools.py',
    'ui/display_utils.py',
    'utils/__init__.py',
    'utils/image_utils.py',
]

missing = []
for f in required_files:
    if os.path.exists(f):
        print(f"✓ {f}")
    else:
        print(f"✗ {f} - MISSING!")
        missing.append(f)

if missing:
    print(f"\n⚠ {len(missing)} files missing!")
else:
    print("\n✓ All files present!")