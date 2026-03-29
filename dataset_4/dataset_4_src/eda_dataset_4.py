import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os

def run_eda():
    dataset_no = 4
    path = f"/home/Kdixter/Desktop/GIS_Simplified/dataset_{dataset_no}/raw_dataset_{dataset_no}.csv"
    if not os.path.exists(path): return
        
    df = pd.read_csv(path)
    
    vis_dir = f"/home/Kdixter/Desktop/GIS_Simplified/dataset_{dataset_no}/dataset_{dataset_no}_visuals"
    sum_dir = f"/home/Kdixter/Desktop/GIS_Simplified/dataset_{dataset_no}/dataset_{dataset_no}_dataset_summary"
    os.makedirs(vis_dir, exist_ok=True)
    os.makedirs(sum_dir, exist_ok=True)
    
    if 'class' in df.columns:
        counts = df['class'].value_counts()
        plt.figure(figsize=(10, 6))
        if len(counts) > 20: counts = counts[:20]
        counts.plot(kind='bar', color='skyblue')
        plt.title(f"Class Distribution: Dataset {dataset_no}")
        plt.ylabel("Frequency")
        plt.xlabel("Class")
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        plt.savefig(f"{vis_dir}/class_distribution.png")
        plt.close()
    
    with open(f"{sum_dir}/summary.txt", "w") as f:
        f.write(f"=== EDA Summary for Dataset {dataset_no} ===\n")
        f.write(f"Total rows: {len(df)}\n")
        f.write(f"Total columns: {len(df.columns)}\n\n")
        
        if 'class' in df.columns and 'class description' in df.columns:
            f.write("Class Descriptions:\n")
            mapping = df.groupby('class')['class description'].unique().apply(list).to_dict()
            for cls, desc in mapping.items():
                f.write(f"- {cls}: {desc}\n")
        
        f.write("\nNull Analysis:\n")
        for col in df.columns:
            nulls = df[col].isnull().sum()
            f.write(f"- {col}: {nulls} missing\n")

if __name__ == '__main__':
    run_eda()
