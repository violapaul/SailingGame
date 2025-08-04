#!/usr/bin/env python3
"""
Setup script for Sailing Game
"""

import subprocess
import sys
import os

def run_command(command, description):
    """Run a command and handle errors"""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed: {e}")
        print(f"Error output: {e.stderr}")
        return False

def check_conda():
    """Check if conda is available"""
    try:
        subprocess.run(["conda", "--version"], check=True, capture_output=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False

def main():
    print("🚤 Sailing Game Setup")
    print("=" * 50)
    
    # Check if conda is available
    if not check_conda():
        print("❌ Conda not found. Please install Miniconda or Anaconda first.")
        print("Download from: https://docs.conda.io/en/latest/miniconda.html")
        sys.exit(1)
    
    # Create environment
    if not run_command("conda create -n sailing_game python=3.11 -y", "Creating conda environment"):
        sys.exit(1)
    
    # Install conda packages
    conda_packages = "pygame numpy pandas matplotlib scipy"
    if not run_command(f"conda install -n sailing_game {conda_packages} -y", "Installing conda packages"):
        sys.exit(1)
    
    # Install pip packages
    if not run_command("conda run -n sailing_game pip install hidapi", "Installing hidapi"):
        sys.exit(1)
    
    # Test installation
    print("🧪 Testing installation...")
    test_script = """
import pygame
import hid
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import scipy
print("✅ All dependencies installed successfully!")
"""
    
    if run_command(f'conda run -n sailing_game python -c "{test_script}"', "Testing dependencies"):
        print("\n🎉 Setup completed successfully!")
        print("\nTo run the game:")
        print("1. Activate environment: conda activate sailing_game")
        print("2. Run test mode: python sailing_game.py --test")
        print("3. Run full game: python sailing_game.py")
    else:
        print("❌ Setup failed. Please check the error messages above.")

if __name__ == "__main__":
    main() 