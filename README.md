# Sailing Game

A Python-based sailing simulation game with realistic physics, racing rules, and gamepad support. Built with Pygame for graphics and HIDAPI for controller input.

## Features

- **Realistic Sailing Physics**: Wind effects, boat dynamics, and polar diagrams
- **Racing Rules**: Implementation of ISAF racing rules with collision detection
- **Gamepad Support**: Logitech Dual gamepad support for boat control
- **Test Mode**: Automated testing of racing scenarios without controllers
- **Visualization**: Real-time boat positions, wind indicators, and race course
- **Reinforcement Learning**: Gym-compatible environment for AI training

## Screenshots

![Sailing Game Classes](classes_sailing_game.png)
![Package Dependencies](packages_sailing_game.png)

## Installation

### Prerequisites

- Python 3.11+
- Conda or Miniconda
- macOS/Linux (tested on macOS ARM64)

### Quick Setup

1. **Clone the repository:**
   ```bash
   git clone <your-repo-url>
   cd SailingGame
   ```

2. **Create and activate the environment:**
   ```bash
   conda create -n sailing_game python=3.11 -y
   conda activate sailing_game
   ```

3. **Install dependencies:**
   ```bash
   # Core game dependencies
   conda install pygame numpy pandas matplotlib scipy -y
   
   # Controller support
   pip install hidapi
   ```

### Alternative: Using environment.yml (Recommended)

```bash
# Create environment from yml file (includes all dependencies)
conda env create -f environment.yml

# Activate the environment
conda activate sailing_game
```

### Alternative: Using requirements.txt

```bash
conda create -n sailing_game python=3.11 -y
conda activate sailing_game
pip install -r requirements.txt
```

## Usage

### Test Mode (No Controllers Required)

Run the game in test mode to see automated racing scenarios:

```bash
python sailing_game.py --test
```

This will:
- Run through predefined racing scenarios
- Test collision detection and penalty systems
- Demonstrate sailing rules implementation
- Show boat physics and wind effects

### Full Game Mode (Requires Controllers)

For the full interactive experience, you'll need 2 Logitech Dual gamepads:

```bash
python sailing_game.py
```

### Command Line Options

- `--test` or `-t`: Run in test mode (no controllers needed)
- `--time_to_start` or `-s`: Set countdown time (default: 60 seconds)

## Game Controls

### Gamepad Controls (Logitech Dual)
- **Left Stick**: Sail trim adjustment
- **Right Stick**: Rudder control
- **Start Button**: Restart race
- **Back Button**: Previous race

### Keyboard Controls
- **Space**: Pause/Unpause
- **N**: Next race
- **P**: Previous race
- **Q**: Quit

## Racing Rules

The game implements ISAF racing rules including:

- **Rule 10**: Port-Starboard
- **Rule 11**: Windward-Leeward
- **Rule 12**: Clear Ahead-Astern
- **Rule 13**: While Tacking
- **Rule 14**: Avoiding Contact
- **Rule 15**: Acquiring Right of Way
- **Rule 16**: Changing Course

## Development

### Project Structure

```
SailingGame/
├── sailing_game.py          # Main game entry point
├── sailing.py              # Core sailing physics
├── gamepad.py              # Controller interface
├── rl_sailing.py           # Reinforcement learning environment
├── Libraries/              # Shared utility modules
├── README.md               # This file
└── requirements.txt        # Python dependencies
```

### Key Components

- **Boat Physics**: Realistic wind effects and boat dynamics
- **Collision Detection**: Sprite-based collision system
- **Rule Engine**: Automated racing rule enforcement
- **Visualization**: Pygame-based graphics and UI
- **Logging**: Comprehensive game state logging

### Adding New Features

1. **New Racing Scenarios**: Modify `sailing_game_extras.py`
2. **Physics Updates**: Edit `sailing.py` for boat behavior
3. **UI Changes**: Update `sailing_game.py` for graphics
4. **Controller Support**: Extend `gamepad.py` for new devices

## Testing

The game has been thoroughly tested with:
- ✅ **Fresh conda environment** creation
- ✅ **All dependencies** installation
- ✅ **Test mode** without controllers
- ✅ **Multiple racing scenarios** automated testing
- ✅ **Collision detection** and penalty systems
- ✅ **Physics engine** and boat dynamics

## Troubleshooting

### Common Issues

**"No module named 'pygame'"**
```bash
conda install pygame -y
```

**"No module named 'hid'"**
```bash
pip install hidapi>=0.14.0
```

**"module 'hid' has no attribute 'Device'"**
```bash
# This is fixed in the current version - use hid.device (lowercase)
# The code has been updated to use the correct hidapi 0.14.0+ API
```

**"Could not find device(s) with name Logitech Dual"**
- Use test mode: `python sailing_game.py --test`
- Or connect Logitech Dual gamepads

**Game window doesn't appear**
- Check if pygame is properly installed
- Try running in test mode first

### Performance Issues

- Reduce screen resolution in `sailing_game.py`
- Lower FPS setting (default: 60)
- Close other applications

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly (especially in test mode)
5. Submit a pull request

## License

[Add your license here]

## Acknowledgments

- Pygame community for the excellent game framework
- ISAF for racing rules documentation
- Sailing community for physics insights

---

**Happy Sailing! ⛵**
