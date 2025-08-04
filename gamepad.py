#!/usr/bin/env python3
"""
Gamepad Interface Module

Provides USB HID interface for Logitech Dual gamepad controllers.
Handles gamepad connection, input reading, and resource management.

Features:
- Automatic detection of Logitech Dual gamepads
- Real-time joystick and button state reading
- Button press/release detection
- Automatic resource cleanup on program exit
- Non-blocking input reading

Classes:
- GamePad: Individual gamepad device handler
- GamePadManager: Multi-device management

Supported Controllers:
- Logitech Dual Action (primary)
- Compatible with other USB HID gamepads

Usage:
    from gamepad import GAMEPAD_MANAGER, GamePad
    
    # Open all available gamepads
    gamepads = GAMEPAD_MANAGER.open_pads()
    
    # Read input from first gamepad
    joystick_values = gamepads[0].get_joystick()
    if gamepads[0].start_pressed():
        print("Start button pressed!")

Dependencies:
- hidapi: USB HID device access
- numpy: Array operations for joystick data

Author: [Your Name]
License: [Your License]
"""

import numpy as np
import hid
from typing import List, Tuple, Optional, Any
from numpy.typing import NDArray
from Libraries.log_helper import LOG
import atexit


class GamePad:
    """Class for handling Logitech gamepad input"""
    def __init__(self, gamepad: hid.Device) -> None:
        LOG.logger.info(f"Initializing GamePad with device {gamepad}")
        self.gamepad: hid.Device = gamepad
        self.joystick: NDArray[np.float64] = np.array([0, 0, 0, 0])
        self.button_was_down: List[int] = [0, 0, 0, 0]
        self.buttons: List[int] = [0, 0, 0, 0]
        self.press_and_release: List[int] = [0, 0, 0, 0]
        self.count: int = 0
        self.reset()

    def reset(self) -> None:
        """Reset all gamepad state variables"""
        LOG.logger.info("Resetting GamePad state")
        self.joystick = np.array([0, 0, 0, 0])
        self.button_was_down = [0, 0, 0, 0]
        self.buttons = [0, 0, 0, 0]
        self.press_and_release = [0, 0, 0, 0]
        self.count = 0

    def raw_read(self) -> Optional[List[int]]:
        """Read raw data from gamepad"""
        return self.gamepad.read(64)

    def read(self) -> Tuple[NDArray[np.float64], List[int], List[int], List[int]]:
        """Read and process gamepad input"""
        good = True
        while good:
            report = self.gamepad.read(64)
            self.count += 1
            good = report is not None and len(report) == 8
            if good:
                # Convert report values to integers before array operations
                report_values = [int(x) for x in report[:4]]
                # update, but otherwise use the old one
                self.joystick = [1, -1, 1, -1] * (np.array(report_values) - 128)/128
                self.buttons = report[4:]
                # Track button press and release states
                self.button_was_down = [b1 | b2 for b1, b2 in zip(self.button_was_down, self.buttons)]
                self.press_and_release = [b1 & ~b2 for b1, b2 in zip(self.button_was_down, self.buttons)]
                LOG.logger.debug(f"Read successful - joystick: {self.joystick}, buttons: {self.buttons}")
        return self.joystick, self.buttons, self.button_was_down, self.press_and_release

    def close(self) -> None:
        """Close the gamepad device"""
        LOG.logger.debug("Closing GamePad")
        self.gamepad.close()

    def get_joystick(self) -> NDArray[np.float64]:
        """Get current joystick values"""
        self.read()
        return self.joystick

    def start_pressed(self) -> bool:
        """Check if start button was pressed"""
        return self.button_pressed(1, 32)
        
    def back_pressed(self) -> bool:
        """Check if back button was pressed"""
        return self.button_pressed(1, 16)
    
    def button_pressed(self, byte_num: int, mask: int) -> bool:
        """Check if a specific button was pressed and released"""
        self.read()
        pressed_buttons = self.press_and_release[byte_num]
        LOG.logger.debug(f"Button press check - byte: {byte_num}, mask: {mask:08b}, pressed: {pressed_buttons:08b}")
        was_pressed = pressed_buttons & mask != 0
        if was_pressed:
            LOG.logger.info("Button was pressed - clearing press and release states")
            # clear the press and release
            self.button_was_down[byte_num] &= ~mask
            self.press_and_release[byte_num] &= ~mask
        return was_pressed
    
    def button_down(self, byte_num: int, mask: int) -> bool:
        """Check if a specific button is currently held down"""
        self.read()
        is_down = self.buttons[byte_num] & mask != 0
        LOG.logger.info(f"Button down check - byte: {byte_num}, mask: {mask:08b}, is_down: {is_down}")
        return is_down

    def __repr__(self) -> str:
        return f"GamePad({self.gamepad})"



class GamePadManager:
    """Class for managing multiple gamepads"""
    def __init__(self) -> None:
        self._gamepads: List[GamePad] = []
        
    def open_pads(self) -> List[GamePad]:
        """Find and open all Logitech gamepads"""
        LOG.logger.info("Opening gamepads")
        substring_to_match = "Logitech Dual"
        pads = {}
        
        for device in hid.enumerate():
            if substring_to_match in device['product_string']:
                LOG.logger.debug(f"Found device: 0x{device['vendor_id']:04x}:0x{device['product_id']:04x} {device['product_string']} {device['serial_number']}")
                vendor_id = device['vendor_id']
                product_id = device['product_id']
                gamepad = hid.Device(vendor_id, product_id, device['serial_number'])
                gamepad.nonblocking = True
                pads[device['serial_number']] = gamepad
                
        if len(pads) == 0:
            LOG.logger.warning(f"Could not find device(s) with name {substring_to_match}")
        else:
            LOG.logger.info(f"Found {len(pads)} gamepad(s)")
            self._gamepads = [GamePad(pads[k]) for k in sorted(pads.keys())]
            
        return self._gamepads
    
    def gamepads(self) -> List[GamePad]:
        """Get the list of gamepads"""
        return self._gamepads

    def close_pads(self) -> None:
        """Close all open gamepads"""
        LOG.logger.info("Closing all gamepads")
        for pad in self._gamepads:
            pad.close()
        self._gamepads = []

# Create a global GamePadManager instance
GAMEPAD_MANAGER: GamePadManager = GamePadManager()

# Register cleanup function with atexit
@atexit.register
def cleanup_gamepads() -> None:
    """Ensure gamepads are closed on program exit"""
    LOG.logger.info("Cleaning up gamepads on exit")
    GAMEPAD_MANAGER.close_pads() 