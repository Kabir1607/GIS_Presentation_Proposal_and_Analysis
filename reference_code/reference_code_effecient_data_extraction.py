import ee
import pandas as pd
import math
import os
import time

# 1. Initialize with your specific project
def initialize_ee():
    try:
        # Uses your default local credentials but routes compute to your project
        ee.Initialize(project='gis-hub-464402')
        print("Earth Engine Initialized Successfully.")
    except Exception as e:
        print("Authentication required. Run 'earthengine authenticate' in terminal.")
        raise e

# 2. The Core Extraction Logic (Server-Side)
# Replace the contents of this function with your specific Sentinel-2/Landsat/AEF logic
def extract_point_data(feature):
    """
    This function runs ON GOOGLE'S SERVERS. 
    It takes a single point feature and extracts all required bands/indices.
    """
    geom = feature.geometry()
    
    # Example: Filter Sentinel-2 for the point's geometry
    s2_collection = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED") \
        .filterBounds(geom) \
        .filterDate('2023-01-01', '2023-12-31') \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))
    
    # Create a median composite
    median_image = s2_collection.median()
    
    # Sample the image at the specific point
    sampled_data = median_image.sample(
        region=geom,
        scale=10, 
        geometries=True
    ).first()
    
    # Return the feature with the newly extracted properties added
    # copyProperties ensures we keep original CSV columns (like 'Class' or 'Year')
    return ee.Feature(sampled_data).copyProperties(feature)

# 3. Batch Submission Manager
def submit_batch_tasks(file_paths, chunk_size=2500, drive_folder="GEE_Extractions"):
    """
    Reads multiple datasets, chunks them, and submits parallel export tasks to GEE.
    """
    all_tasks = []
    
    for i, file_path in enumerate(file_paths):
        dataset_name = os.path.basename(file_path).split('.')[0]
        print(f"\n--- Processing {dataset_name} ---")
        
        # Load the dataset
        df = pd.read_csv(file_path)
        total_rows = len(df)
        num_chunks = math.ceil(total_rows / chunk_size)
        
        print(f"Loaded {total_rows} points. Splitting into {num_chunks} chunks...")
        
        for chunk_idx in range(num_chunks):
            start_idx = chunk_idx * chunk_size
            end_idx = min(start_idx + chunk_size, total_rows)
            df_chunk = df.iloc[start_idx:end_idx]
            
            # Convert pandas chunk to Earth Engine FeatureCollection
            features = []
            for index, row in df_chunk.iterrows():
                # Assuming your CSV has 'longitude' and 'latitude' columns
                point = ee.Geometry.Point([row['longitude'], row['latitude']])
                # Convert row to dict to store original data (class labels, IDs, etc.)
                row_dict = row.to_dict()
                features.append(ee.Feature(point, row_dict))
                
            ee_fc = ee.FeatureCollection(features)
            
            # Map the extraction function over the collection
            extracted_fc = ee_fc.map(extract_point_data)
            
            # Configure the parallel Export Task
            task_name = f"{dataset_name}_chunk_{chunk_idx+1}_of_{num_chunks}"
            
            task = ee.batch.Export.table.toDrive(
                collection=extracted_fc,
                description=task_name,
                folder=drive_folder,
                fileFormat='CSV'
            )
            
            # START THE TASK (Fire and Forget)
            task.start()
            all_tasks.append(task)
            print(f"  -> Submitted Task: {task_name} ({len(df_chunk)} points)")
            
            # Brief pause to avoid hitting GEE API submission rate limits
            time.sleep(1) 

    return all_tasks

# 4. Monitor Progress
def monitor_tasks(tasks):
    """Provides a quick summary of the tasks submitted."""
    print("\n=== TASK QUEUE STATUS ===")
    for task in tasks:
        status = task.status()
        print(f"Task: {status['description']} | State: {status['state']}")
    
    print("\nYou can safely close this script. The tasks are running on Google's servers.")
    print("Monitor them live at: https://code.earthengine.google.com/tasks")

if __name__ == "__main__":
    initialize_ee()
    
    # Define your 4 raw dataset paths
    datasets = [
        "data/dataset_1_raw.csv",
        "data/dataset_2_raw.csv",
        "data/dataset_3_raw.csv",
        "data/dataset_4_raw.csv"
    ]
    
    # Execute the submission
    # Using 2500 chunk size to avoid memory limits
    submitted_tasks = submit_batch_tasks(datasets, chunk_size=2500)
    
    # Check initial status
    monitor_tasks(submitted_tasks)