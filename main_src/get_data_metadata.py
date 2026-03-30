import ee
import os
import json
import re

def clean_html(raw_text):
    """Strips HTML tags and fixes common web text artifacts."""
    if not isinstance(raw_text, str):
        return raw_text
    
    # Remove HTML tags (like <p>, <ul>, <a>)
    clean_text = re.sub(r'<.*?>', ' ', raw_text) 
    
    # Fix common HTML character codes
    clean_text = clean_text.replace('&quot;', '"').replace('&#39;', "'").replace('&mu;m', 'µm')
    
    # Clean up excess whitespace
    return " ".join(clean_text.split())

def get_all_metadata_json():
    print("Starting Earth Engine Initialization...")
    try:
        ee.Initialize(project='gis-hub-464402')
        print("Earth Engine initialized successfully!")
    except Exception as e:
        print(f"Failed to initialize. Please authenticate first. Error: {e}")
        return

    # Define your Fedora file paths
    base_dir = "/home/Kdixter/Desktop/GIS_Simplified"
    input_file = os.path.join(base_dir, "satelites_and_data_used.txt")
    output_file = os.path.join(base_dir, "GEE_Satelites_metadata.json")

    if not os.path.exists(input_file):
        print(f"Error: Could not find {input_file}")
        return
        
    with open(input_file, 'r') as f:
        datasets = [line.strip() for line in f if line.strip()]
        
    print(f"Found {len(datasets)} datasets. Fetching and formatting...")

    # Create a master dictionary to hold all satellite data
    metadata_catalog = {}

    for dataset_id in datasets:
        print(f"Fetching metadata for: {dataset_id}...")
        
        try:
            # Pull the raw dictionary from Google's servers
            asset_info = ee.data.getAsset(dataset_id)
            
            # If there is a description, run it through our HTML scrubber
            if 'properties' in asset_info and 'description' in asset_info['properties']:
                raw_desc = asset_info['properties']['description']
                asset_info['properties']['description'] = clean_html(raw_desc)
            
            # Add this satellite's clean dictionary to our master catalog
            metadata_catalog[dataset_id] = asset_info
                
        except Exception as e:
            # Log any errors (like missing datasets) directly into the JSON
            metadata_catalog[dataset_id] = {"status": "Error", "message": str(e)}
        
    # Write the entire catalog to a beautifully formatted JSON file
    with open(output_file, 'w') as out:
        # indent=4 is the magic parameter that makes the JSON easily readable
        json.dump(metadata_catalog, out, indent=4)
        
    print(f"\nDone! Clean, structured JSON saved to {output_file}")

if __name__ == '__main__':
    get_all_metadata_json()