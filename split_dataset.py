import pandas as pd
from sklearn.model_selection import train_test_split
import os

def split_data():
    input_file = "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv"
    
    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found!")
        return

    print(f"Reading {input_file}...")
    df = pd.read_csv(input_file)
    
    # Split the data (80% train, 20% test)
    # random_state ensures we get the same split every time we run it
    train_df, test_df = train_test_split(df, test_size=0.2, random_state=42)
    
    print(f"Saving train_data.csv ({len(train_df)} rows)...")
    train_df.to_csv("train_data.csv", index=False)
    
    print(f"Saving test_data.csv ({len(test_df)} rows)...")
    test_df.to_csv("test_data.csv", index=False)
    
    print("\nSuccess! You now have two separate files:")
    print("1. train_data.csv (Use this to train your models)")
    print("2. test_data.csv  (Use this to test your models)")

if __name__ == "__main__":
    split_data()
