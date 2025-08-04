# Quick Start Guide

Get the sailing game running in under 5 minutes!

## Option 1: Environment.yml (Recommended)

```bash
# Create environment from yml file
conda env create -f environment.yml

# Activate and test
conda activate sailing_game
python sailing_game.py --test
```

## Option 2: Automatic Setup Script

```bash
# Run the setup script
python setup.py
```

## Option 3: Manual Setup

```bash
# Create environment
conda create -n sailing_game python=3.11 -y
conda activate sailing_game

# Install dependencies
conda install pygame numpy pandas matplotlib scipy -y
pip install hidapi>=0.14.0
```

## Test the Game

```bash
# Activate environment
conda activate sailing_game

# Run in test mode (no controllers needed)
python sailing_game.py --test
```

**Expected Output:**
- Game window opens
- Automated boat races run through multiple scenarios
- Collision detection and penalties work
- Racing rules are tested automatically

You should see:
- A game window opening
- Automated boat races
- Collision detection and penalties
- Racing rules being tested

## What You'll See

The test mode runs through several racing scenarios:

1. **Clear Ahead-Astern**: Testing overtaking rules
2. **Port-Starboard**: Testing right-of-way rules  
3. **Windward-Leeward**: Testing windward boat obligations
4. **Start Line**: Testing proper starts and penalties

## Troubleshooting

**Game won't start?**
```bash
# Check if pygame works
python -c "import pygame; print('Pygame OK')"
```

**Missing hidapi?**
```bash
pip install hidapi
```

**Window doesn't appear?**
- Try running in test mode first
- Check if your system supports pygame windows

## Next Steps

- Read the full [README.md](README.md) for detailed instructions
- Try the full game mode with controllers
- Explore the code structure
- Contribute improvements!

---

**Ready to sail? ⛵** 