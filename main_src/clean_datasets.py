import pandas as pd
import os

def clean_datasets():
    datasets = {
        "1": "/home/Kdixter/Desktop/GIS_Simplified/dataset_1/raw_dataset_1.csv",
        "2": "/home/Kdixter/Desktop/GIS_Simplified/dataset_2/raw_dataset_2.csv",
        "3": "/home/Kdixter/Desktop/GIS_Simplified/dataset_3/raw_dataset_3.csv",
        "4": "/home/Kdixter/Desktop/GIS_Simplified/dataset_4/raw_dataset_4.csv"
    }

    print("--- Precision Analysis (30m Landsat) ---")
    conflict_lat_raw = 28.2880645
    conflict_lon_raw = 95.1805157
    
    for i, path in datasets.items():
        if not os.path.exists(path):
            continue
            
        df = pd.read_csv(path)
        if 'lat' not in df.columns or 'lon' not in df.columns or 'class' not in df.columns:
            continue
            
        print(f"\nEvaluating Dataset {i}:")
        
        # Test 5 decimals (approx 1.1m precision)
        df_5 = df.copy()
        df_5['lat'] = df_5['lat'].round(5)
        df_5['lon'] = df_5['lon'].round(5)
        ghosts_5 = len(df_5) - len(df_5.drop_duplicates(subset=['lat', 'lon', 'class']))
        
        # Test 4 decimals (approx 11.1m precision, best for 30m Landsat pixels)
        df_4 = df.copy()
        df_4['lat'] = df_4['lat'].round(4)
        df_4['lon'] = df_4['lon'].round(4)
        ghosts_4 = len(df_4) - len(df_4.drop_duplicates(subset=['lat', 'lon', 'class']))
        
        print(f"  - 5 Decimals (1.1m): Removes {ghosts_5} duplicate ghost points.")
        print(f"  - 4 Decimals (11.1m): Removes {ghosts_4} duplicate ghost points.")

        # APPLYING THE 4 DECIMAL CHANGES (Since Landsat is 30m, 11m separation is safe and prevents over-precision)
        df['lat'] = df['lat'].round(4)
        df['lon'] = df['lon'].round(4)
        
        # Drop the conflict point
        conflict_mask = (df['lat'] == round(conflict_lat_raw, 4)) & (df['lon'] == round(conflict_lon_raw, 4))
        dropped_conflicts = conflict_mask.sum()
        df = df[~conflict_mask].copy()
        
        # Drop duplicates based on the 4 decimal resolution
        df = df.drop_duplicates(subset=['lat', 'lon', 'class'], keep='first')
        
        df.to_csv(path, index=False)
        print(f"  -> Applied: Dropped {dropped_conflicts} conflict rows. Saved cleaned version overwriting original.")

if __name__ == '__main__':
    clean_datasets()
