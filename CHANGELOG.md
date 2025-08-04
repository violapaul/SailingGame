# Changelog

All notable changes to the Sailing Game project will be documented in this file.

## [1.0.0] - 2025-08-04

### Added
- Initial release of Sailing Game
- Realistic sailing physics with wind effects and polar diagrams
- ISAF racing rules implementation with collision detection
- Gamepad support for Logitech Dual controllers
- Test mode for automated racing scenarios
- Reinforcement learning environment compatibility
- Comprehensive documentation and setup scripts

### Features
- **Core Game Engine**: Complete sailing simulation with Pygame graphics
- **Physics Engine**: Realistic boat dynamics, wind effects, and performance modeling
- **Racing Rules**: Implementation of ISAF rules 10-16 with penalty systems
- **Controller Support**: USB HID interface for Logitech Dual gamepads
- **Test Mode**: Automated testing of racing scenarios without controllers
- **RL Environment**: Gymnasium-compatible environment for AI training

### Technical Details
- **Python 3.11+** compatibility
- **Conda environment** with mixed conda/pip dependencies
- **hidapi 0.14.0+** for controller support (correct API)
- **Pygame 2.6+** for graphics and input
- **NumPy/SciPy** for physics calculations
- **Pandas/Matplotlib** for data handling and visualization

### Documentation
- Comprehensive README with installation and usage instructions
- Quick start guide for immediate testing
- Environment.yml for easy conda setup
- Requirements.txt for pip-based installation
- Racing rules reference documentation

### Testing
- ✅ Fresh conda environment creation
- ✅ All dependencies installation
- ✅ Test mode without controllers
- ✅ Multiple racing scenarios automated testing
- ✅ Collision detection and penalty systems
- ✅ Physics engine and boat dynamics

### Known Issues
- NumPy 2.0 deprecation warnings (non-critical)
- Requires macOS/Linux (tested on macOS ARM64)
- Controller support limited to Logitech Dual gamepads

---

**Happy Sailing! ⛵** 