import pandas as pd
import os
import matplotlib
matplotlib.use('Agg')  # Headless backend
import matplotlib.pyplot as plt

def main():
    datasets = {
        "Dataset 1": "/home/Kdixter/Desktop/GIS_Simplified/dataset_1/raw_dataset_1.csv",
        "Dataset 2": "/home/Kdixter/Desktop/GIS_Simplified/dataset_2/raw_dataset_2.csv",
        "Dataset 3": "/home/Kdixter/Desktop/GIS_Simplified/dataset_3/raw_dataset_3.csv",
        "Dataset 4": "/home/Kdixter/Desktop/GIS_Simplified/dataset_4/raw_dataset_4.csv"
    }
    
    dfs = {}
    row_counts = {}
    
    for name, path in datasets.items():
        if os.path.exists(path):
            dfs[name] = pd.read_csv(path)
            row_counts[name] = len(dfs[name])
    
    sno_var = lambda df: 'S.No' if 'S.No' in df.columns else 'SNo'
    
    # Visualize sizes
    plt.figure(figsize=(8, 5))
    plt.bar(list(row_counts.keys()), list(row_counts.values()), color=['blue', 'green', 'orange', 'red'])
    plt.title("Total Number of Samples per Dataset")
    plt.ylabel("Number of Rows")
    plt.tight_layout()
    
    os.makedirs("/home/Kdixter/Desktop/GIS_Simplified/temp_results", exist_ok=True)
    plt.savefig("/home/Kdixter/Desktop/GIS_Simplified/temp_results/dataset_size_comparison.png")
    plt.close()

if __name__ == "__main__":
    main()
