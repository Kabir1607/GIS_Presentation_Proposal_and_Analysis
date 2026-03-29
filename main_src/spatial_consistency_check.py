import pandas as pd
import numpy as np
import os

def check_consistency():
    datasets = {
        "Dataset 1": "/home/Kdixter/Desktop/GIS_Simplified/dataset_1/raw_dataset_1.csv",
        "Dataset 2": "/home/Kdixter/Desktop/GIS_Simplified/dataset_2/raw_dataset_2.csv",
        "Dataset 3": "/home/Kdixter/Desktop/GIS_Simplified/dataset_3/raw_dataset_3.csv",
        "Dataset 4": "/home/Kdixter/Desktop/GIS_Simplified/dataset_4/raw_dataset_4.csv"
    }

    all_dfs = []
    
    print("--- Decimal Precision Check ---")
    for name, path in datasets.items():
        if os.path.exists(path):
            df = pd.read_csv(path)
            if 'lat' in df.columns and 'lon' in df.columns:
                # Store the string representation length of the fractional part to measure specificity
                lat_str = df['lat'].astype(str)
                decimals_lat = lat_str.apply(lambda x: len(x.split('.')[1]) if '.' in x else 0).max()
                lon_str = df['lon'].astype(str)
                decimals_lon = lon_str.apply(lambda x: len(x.split('.')[1]) if '.' in x else 0).max()
                
                print(f"{name}: Lat Max Decimals: {decimals_lat}, Lon Max Decimals: {decimals_lon}")
                
                # Keep relevant columns
                df = df[['lat', 'lon', 'class']].copy()
                df['source'] = name
                # Drop null classes
                df = df.dropna(subset=['class'])
                all_dfs.append(df)

    combined_df = pd.concat(all_dfs, ignore_index=True)
    
    print("\n--- Exact Match Disagreements (Infinite Precision) ---")
    grouped = combined_df.groupby(['lat', 'lon'])
    
    exact_conflicts = 0
    total_unique_points = len(grouped)
    for (lat, lon), group in grouped:
        unique_classes = group['class'].dropna().unique()
        if len(unique_classes) > 1:
            exact_conflicts += 1
            if exact_conflicts <= 5: # Just print 5 examples
                print(f"Conflict at Lat: {lat}, Lon: {lon} -> Classes found: {list(unique_classes)} from sources {group['source'].unique().tolist()}")

    print(f"Total Exact Match Conflicting Points: {exact_conflicts} out of {total_unique_points} unique coordinates.")
    
    print("\n--- Rounded Match Disagreements (5 Decimal Precision ~1.1m) ---")
    # A standard workaround for varying precision is rounding to 5 decimal places (which provides around 1.1 meters of accuracy, usually standard for Landsat/Sentinel).
    combined_df['lat_round'] = combined_df['lat'].round(5)
    combined_df['lon_round'] = combined_df['lon'].round(5)
    
    grouped_round = combined_df.groupby(['lat_round', 'lon_round'])
    round_conflicts = 0
    total_unique_points_round = len(grouped_round)
    
    for (lat, lon), group in grouped_round:
        unique_classes = group['class'].dropna().unique()
        if len(unique_classes) > 1:
            round_conflicts += 1

    print(f"Total Rounded Match Conflicting Points: {round_conflicts} out of {total_unique_points_round} unique coordinates.")

if __name__ == '__main__':
    check_consistency()
