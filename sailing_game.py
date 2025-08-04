#!/usr/bin/env python3
"""
Sailing Game - Main Game Module

A Python-based sailing simulation game with realistic physics and racing rules.
Built with Pygame for graphics and HIDAPI for controller input.

Features:
- Realistic sailing physics with wind effects and boat dynamics
- ISAF racing rules implementation with collision detection
- Gamepad support for Logitech Dual controllers
- Test mode for automated racing scenarios
- Reinforcement learning environment compatibility

Classes:
- Boat: Base boat class with physics and rendering
- GamepadBoat: Player-controlled boat with gamepad input
- RecordedBoat: Replay boat for recorded data
- Player: Manages boat state, penalties, and race progress
- BoatRace: Handles race timing, start sequences, and scoring
- RuleTest: Automated testing of racing scenarios

Usage:
    python sailing_game.py          # Full game mode (requires controllers)
    python sailing_game.py --test   # Test mode (no controllers needed)

Author: [Your Name]
License: [Your License]
"""

import random
import time
import math
import importlib
import itertools as it
import sys
import os
import copy

import numpy as np
import pandas as pd

import matplotlib.pyplot as plt
import pygame
import pygame.freetype

import Libraries.compass as compass
from Libraries.timed_log import TimedLog
from Libraries.log_helper import LOG

from gamepad import GAMEPAD_MANAGER, GamePad

LOG.set_logging_level('INFO')

from sailing import *

# Most of the game is done in meters (NED, north-east-down), but we need to convert to pixels for display

# NED has origin at bottom left, north increasing up, and east increasing to the right.
# Screen coordinates have origin at top left, with x increasing to the right, and y increasing down.

# Screen setup using sailing constants
SCREEN_BL = np.array([15, 30]) / SCALE              # Screen size in boat lengths
SCREEN_METERS = SCREEN_BL * BOAT_LENGTH_METERS       # Screen size in meters
SCREEN_PIXELS = SCREEN_METERS * PIXELS_PER_METER     # Screen size in pixels

# Screen size in pixels, and horizontal (east) comes first and then vertical (north)
SCREEN_SIZE_PIXELS = (int(east(SCREEN_PIXELS)), int(north(SCREEN_PIXELS)))  # Screen size in pixels

SCREEN_HEIGHT = north(SCREEN_METERS)

GAME_FPS = 60

LOG_DIRECTORY = "/Users/viola/Dropbox/Data/GameLogs"
GAME_LOG = TimedLog()

# Add imports for typing
from typing import List, Tuple, Dict, Optional, Union, Callable
import numpy as np
import numpy.typing as npt

# %%
# # Initializing PYGAME 

# Initialize Pygame
pygame.init()
SCREEN = pygame.display.set_mode(SCREEN_SIZE_PIXELS)

# Set the window title
pygame.display.set_caption("Boat Start Game")

# Set the clock for the game
clock = pygame.time.Clock()

class ScreenPrinter:
    """
    This class is used to print text on the screen in PYGAME.
    Simulates the print() function (vaguely).
    """
    def __init__(self, font_size: int = 24, font_name: str = 'Courier New', 
                 initial_location: Tuple[int, int] = (0, 0), align: str = 'left',
                 test_string: Optional[str] = None) -> None:
        self.font = pygame.freetype.SysFont(font_name, font_size)
        self.font_size = font_size
        self.initial_x = initial_location[0]
        self.initial_y = initial_location[1]
        self.current_x = self.initial_x
        self.current_y = self.initial_y
        self.align = align
        self.lines: List[Tuple[pygame.Surface, Tuple[int, int], Tuple[int, int, int]]] = []
        
        # Compute the width of the test string if provided
        self.test_string_width = 0
        if test_string:
            text_surface, _ = self.font.render(test_string, BLACK)
            self.test_string_width = text_surface.get_width()

    def print(self, s: str, color: Tuple[int, int, int] = BLACK) -> None:
        text_surface, _ = self.font.render(s, color)
        if self.align == 'right':
            pos = (self.current_x - text_surface.get_width(), self.current_y)
        elif self.align == 'center':
            pos = (self.current_x - text_surface.get_width() // 2, self.current_y)
        else:
            pos = (self.current_x, self.current_y)
        self.lines.append((text_surface, pos, color))
        # Move down by font size plus some padding
        self.current_y += int(self.font_size * 1.2)
    
    def draw(self, screen: pygame.Surface, box_color: Optional[Tuple[int, int, int]] = None) -> None:
        if not self.lines:
            return
            
        # Calculate box dimensions
        min_x = min(pos[0] for _, pos, _ in self.lines)
        max_x = max(pos[0] + surface.get_width() for surface, pos, _ in self.lines)
        min_y = min(pos[1] for _, pos, _ in self.lines)
        max_y = max(pos[1] + surface.get_height() for surface, pos, _ in self.lines)
        
        # Draw box with padding if color specified
        if box_color:
            padding = 10
            pygame.draw.rect(screen, box_color, 
                           (min_x - padding, 
                            min_y - padding,
                            max_x - min_x + 2*padding,
                            max_y - min_y + 2*padding),
                           2)  # 2 pixel border width
            
        # Draw all text
        for surface, pos, color in self.lines:
            screen.blit(surface, pos)
        
        self.lines = []  # Clear lines after drawing
    
    def reset(self) -> None:
        self.current_x = self.initial_x
        self.current_y = self.initial_y
        self.lines = []

    def print_centered(self, s: str, screen: pygame.Surface, color: Tuple[int, int, int] = BLACK) -> None:
        text_surface, _ = self.font.render(s, color)
        # Use the precomputed width of the test string for centering
        x_position = (screen.get_width() - self.test_string_width) // 2
        pos = (x_position, self.current_y)
        self.lines.append((text_surface, pos, color))
        self.current_y += int(self.font_size * 1.2)

# %% [markdown]
## Setup Controllers

GAMEPAD_MANAGER.open_pads()



# %%
# Note, sprites are PYGAME objects.  They operate in screen coordinates.  Players operate in NED.



# These sprites are used to draw the boat (and sails) on the screen.  They are also used for collision detection, 
# and rule violations.

class BoatSprite(pygame.sprite.Sprite):
    def __init__(self, position: npt.NDArray[np.float64], scale: float, 
                 color: Tuple[int, int, int]) -> None:
        super().__init__()
        self.color = color
        self.size = BOAT_SIZE_PIXELS * scale
        self.surface = pygame.Surface(self.size, pygame.SRCALPHA) # create a surface for the sprite
        pygame.draw.polygon(self.surface, self.color, scale * BOAT_OUTLINE_PIXELS)
        self.head_to_wind_image = self.surface.copy()  # Head to wind has no sails!
        # Draw the sails
        pygame.draw.polygon(self.surface, WHITE, scale * JIB)
        pygame.draw.polygon(self.surface, WHITE, scale * MAIN)
        self.port_image = self.surface
        self.stbd_image = pygame.transform.flip(self.surface, True, False) # flip the surface
        self.image = self.surface # set the image of the sprite to the surface
        # self.image.fill(color) # fill the surface with the color
        self.rect = self.surface.get_rect() # get the rect of the surface

    def place(self, position: npt.NDArray[np.float64], angle: float, 
              on_tack: str) -> None:
        if on_tack == PORT:
            self.image = pygame.transform.rotate(self.port_image, angle) # rotate the image
        if on_tack == STBD:
            self.image = pygame.transform.rotate(self.stbd_image, angle)
        if on_tack == TACKING:
            self.image = pygame.transform.rotate(self.head_to_wind_image, angle)
        self.rect = self.image.get_rect(center=position) # update the rect
        self.mask = pygame.mask.from_surface(self.image) # update the mask



class ContactSprite(pygame.sprite.Sprite):
    def __init__(self, position: npt.NDArray[np.float64], meters: float, 
                 color: Tuple[int, int, int]) -> None:
        super().__init__()
        self.color = color
        outline_meters = expanded_outline(BOAT_OUTLINE_METERS, meters)
        outline_pixels = outline_meters * PIXELS_PER_METER
        self.size = outline_pixels.max(0)
        self.surface = pygame.Surface(self.size, pygame.SRCALPHA) # create a surface for the sprite
        pygame.draw.polygon(self.surface, self.color, outline_pixels) # draw the rectangle on the surface
        self.image = self.surface # set the image of the sprite to the surface
        self.rect = self.surface.get_rect() # get the rect of the surface

    def place(self, position: npt.NDArray[np.float64], angle: float, 
              on_tack: str) -> None:
        self.image = pygame.transform.rotate(self.surface, angle) # rotate the image
        self.rect = self.image.get_rect(center=position) # update the rect
        self.mask = pygame.mask.from_surface(self.image) # update the mask        

class OverlapSprite(pygame.sprite.Sprite):
    def __init__(self, position, size, type=PORT):
        super().__init__()
        self.surface = pygame.Surface(size, pygame.SRCALPHA) # create a surface for the sprite
        width, height = size
        if type == PORT:
            # pygame.draw.rect(self.surface, RED, (0, height/2, width/2, height))  
            pygame.draw.rect(self.surface, RED, (0, 0, width/2, height))  
        elif type == STBD:
            pygame.draw.rect(self.surface, GREEN, (width/2, 0, width, height))
        elif type == BEHIND:
            pygame.draw.rect(self.surface, GREY, (0, 2 * height/3, width, height))
        else:
            assert False, "Unknown overlap type"
        self.rect = self.surface.get_rect() # get the rect of the surface
        self.rect.center = position # set the center of the rect
        self.image = self.surface # set the image of the sprite to the surface
        self.mask = pygame.mask.from_surface(self.surface) # create a mask from the surface

    def place(self, position, angle, on_tack):
        self.image = pygame.transform.rotate(self.surface, angle) # rotate the image
        self.rect = self.image.get_rect(center=position) # update the rect
        self.mask = pygame.mask.from_surface(self.image) # update the mask


#################################################################################
class Boat(RawBoat):
    def __init__(self, position: npt.NDArray[np.float64], direction: float,
                 boat_name: str = BOAT_NAME, screen_height: float = 0, 
                 color: Tuple[int, int, int] = BLUE) -> None:
        LOG.logger.info(f"Initializing boat {boat_name}")
        super().__init__(position, direction, boat_name)
        self.color = color
        self.screen_height = screen_height
        screen_pos = ned2screen(self.position, screen_height)
        self.sprite = BoatSprite(screen_pos, 1.0, color)

        # The contact sprite is larger than the boat sprite, so that we can detect collisions before they happen.
        self.contact_sprite = ContactSprite(screen_pos, 1.2, GREY)
        # The port and starboard sprites are used to detect overlaps.
        self.port_sprite = OverlapSprite(screen_pos, (10, 1) * BOAT_SIZE_PIXELS, type=PORT)
        self.starboard_sprite = OverlapSprite(screen_pos, (10, 1) * BOAT_SIZE_PIXELS, type=STBD)
        # The behind sprite is used to detect when a boat is clear behind
        self.behind_sprite = OverlapSprite(screen_pos, (3, 3) * BOAT_SIZE_PIXELS, type=BEHIND)
        self.sprites = [self.port_sprite, self.starboard_sprite, self.behind_sprite, self.contact_sprite, self.sprite]
        # We are only going to draw the boat.
        # self.sprite_group = pygame.sprite.Group([self.sprite])
        self.sprite_group = pygame.sprite.Group([self.contact_sprite, self.sprite])
        # self.sprite_group = pygame.sprite.Group([self.behind_sprite, self.port_sprite, self.starboard_sprite, self.sprite])        
        
    def draw(self, screen: pygame.Surface, on_tack: str) -> None:
        screen_pos = ned2screen(self.position, self.screen_height)
        screen_degrees = -1 * compass.sign_angle(math.degrees(self.direction))
        # print(f"Boat position: {self.position}, screen position: {screen_pos}, screen degrees: {screen_degrees}")
        for sprite in self.sprites:
            sprite.place(screen_pos, screen_degrees, on_tack)
        self.sprite_group.draw(screen)   

class GamepadBoat(Boat):
    def __init__(self, position: npt.NDArray[np.float64], direction: float,
                 gamepad: GamePad, tag: str, color: Tuple[int, int, int] = BLUE) -> None:
        super().__init__(position=position, direction=direction, color=color, screen_height=SCREEN_HEIGHT)
        self.gamepad = gamepad
        self.tag = tag

    def step(self, time: float, wind: Tuple[float, float]) -> None:
        self.joystick = self.gamepad.get_joystick()
        (jlx, jly, jrx, jry) = self.joystick
        self.dynamics(rudder=jrx, sheet_on=jly, wind=wind)
        message = dict(
            time = time,
            joystick = self.joystick,
            rudder = self.rudder,
            sheet_on = self.sheet_on,
            delta_angle = self.delta_angle,
            position=self.position, 
            direction=self.direction, 
            speed=self.speed, 
            type="boat")
        GAME_LOG.log_message(message, tag=self.tag)

class RecordedBoat(Boat):
    def __init__(self, position, direction, log, tag, polars = None, color=BLUE):
        super().__init__(position, direction, polars, color)
        self.log = log
        self.tag = tag

    def step(self, time, wind):
        recorded = self.log.read_message(tag=self.tag)
        if recorded is not None:
            self.set_state(recorded)


# %%
# The wind is assumed to come from the north, and the start line is assumed to run east-west (though it can be rotated).
# The pin is on the west, and the committee boat is on the east.

class StartLineSprite(pygame.sprite.Sprite):
    def __init__(self, position, size, direction, color=BLACK):
        """
        Note, direction is in degrees, and points perpendicular to the line!!
        """
        super().__init__()
        self.surface = pygame.Surface(size, pygame.SRCALPHA) # create a surface for the sprite
        pygame.draw.rect(self.surface, color, [0, 0] + size)
        self.image = pygame.transform.rotate(self.surface, direction) # rotate the image
        self.rect = self.image.get_rect(center = position) # set the center
        self.mask = pygame.mask.from_surface(self.image) # update the mask
        self.sprite_group = pygame.sprite.Group([self])

class StartBoatSprite(pygame.sprite.Sprite):
    def __init__(self, position, color):
        super().__init__()
        self.color = color
        self.surface = pygame.Surface(BOAT_SIZE_PIXELS, pygame.SRCALPHA) # create a surface for the sprite
        pygame.draw.polygon(self.surface, self.color, BOAT_OUTLINE_PIXELS) # draw the rectangle on the surface
        self.image = self.surface # set the image of the sprite to the surface
        self.rect = self.image.get_rect(center=position) # update the rect
        self.mask = pygame.mask.from_surface(self.image) # update the mask

class StartPinSprite(pygame.sprite.Sprite):
    def __init__(self, position, color):
        super().__init__()
        self.color = color
        self.size = np.array((BOAT_LENGTH_PIXELS, BOAT_LENGTH_PIXELS)) / 5
        self.surface = pygame.Surface(self.size, pygame.SRCALPHA) # create a surface for the sprite
        pygame.draw.circle(self.surface, self.color, self.size/2, self.size[0]/2) # draw the circle on the surface
        self.image = self.surface # set the image of the sprite to the surface
        self.rect = self.image.get_rect(center=position) # update the rect
        self.mask = pygame.mask.from_surface(self.image) # update the mask

class StartLine():
    def __init__(self, position_bl, length_bl, direction, color=BLACK):
        """
        Note, direction is in degrees, and points perpendicular to the line!!
        """
        super().__init__()
        self.color = color
        self.pos_ned = bl2ned(position_bl)
        self.direction = direction
        direction_rad = math.radians(direction)
        self.length = BOAT_LENGTH_METERS * length_bl
        self.boat_end = self.pos_ned + self.length/2 * np.array([np.sin(direction_rad), np.cos(direction_rad)])
        self.pin_end = self.pos_ned - self.length/2 * np.array([np.sin(direction_rad), np.cos(direction_rad)])

        size_screen = [PIXELS_PER_METER * self.length, 5]
        pos_screen = ned2screen(self.pos_ned, SCREEN_HEIGHT)

        self.start_sprite = StartLineSprite(pos_screen, size_screen, self.direction, color=self.color)
        self.boat_sprite = StartBoatSprite(ned2screen(self.boat_end, SCREEN_HEIGHT), color=self.color)
        self.pin_sprite = StartPinSprite(ned2screen(self.pin_end, SCREEN_HEIGHT), color=self.color)

        self.sprite_group = pygame.sprite.Group([self.start_sprite, self.boat_sprite, self.pin_sprite])

    def draw(self, screen):
        self.sprite_group.draw(screen)

    def test(self, boat):
        """Returns the state of the boat WRT to the line"""
        p = boat.position - self.boat_end
        line = self.pin_end - self.boat_end
        # normalize the line
        line_hat = line / np.linalg.norm(line)
        # vector that points along the start line
        self.distance_to_line = - np.cross(line_hat, p)
        self.distance_along_line = np.dot(line_hat, p) / np.dot(line_hat, line)
        self.hit_line = False
        self.hit_boat = False
        self.hit_pin = False
        # if distance to line is < 1, then do a sprite collision
        if abs(self.distance_to_line) < BOAT_LENGTH_METERS/2:
            self.hit_line = collide(self.start_sprite, boat.sprite)
            if self.distance_along_line > -0.1 and self.distance_along_line < 0.1:
                self.hit_boat = collide(self.boat_sprite, boat.sprite)
            if self.distance_along_line > 0.9 and self.distance_along_line < 1.1:
                self.hit_pin = collide(self.pin_sprite, boat.sprite)


        self.below_line = self.distance_to_line > 0 and not self.hit_line
        self.between_boat_and_pin = self.distance_along_line > 0 and self.distance_along_line < 1
        self.crossing_line = self.hit_line and self.between_boat_and_pin
        self.over_line = self.distance_to_line < 0 and not self.hit_line
        # LOG.logger.info(f"d: {self.distance_to_line}, h: {self.hit_line}, b: {self.below_line}, c: {self.crossing_line}, o: {self.over_line}")
        return self.below_line, self.crossing_line, self.over_line, self.hit_boat, self.hit_pin

    def draw(self, screen):
        self.sprite_group.draw(screen)


# %%

# Players are different from boats in that they must obey the rules and avoid other Players.  Boats are simpler, 
# they follow the dynamics of wind, etc.  Some boats are controlled by people, some by AI, some are following a recorded path.
class Player:
    BELOW = "below"
    OVER = "OVER!!"
    CROSSING = "crossing"
    STARTED = "started"
    FINISHED = "finished"
    def __init__(self, name: str, boat: Union[GamepadBoat, RecordedBoat], 
                 start_line: StartLine, finish_line: StartLine) -> None:
        self.name = name
        self.boat = boat
        self.start_line = start_line
        self.finish_line = finish_line
        self.start_state = "Before Start"
        self.start_internals = None
        self.on_tack = None
        self.last_tack_time = None
        self.on_gybe = None
        self.last_gybe_time = None
        self.log_message = []
        self.penalty_turns = 0  # Track accumulated turn angles
        self.last_heading = None  # Store previous heading to calculate turn rate
        self.is_turning = False  # Flag to track if actively turning

    def draw(self, screen: pygame.Surface) -> None:
        self.boat.draw(screen, self.on_tack) 

    def update_tack(self, current_time: Optional[float] = None) -> str:
        """
        Compute the tack of the boat.
        
        This is a bit more complex than it seems. We need to know if we are actively tacking,
        because you are not on the new tack until you are close hauled.
        
        Note, this does not happen when you are jibing.
        """
        direction = self.boat.direction
        compass_angle = compass.sign_angle(math.degrees(direction))
        current_tack = PORT if compass_angle > 0 else STBD
        
        # first time, just grab the on_tack
        if self.on_tack == None:
            self.on_tack = current_tack
        # if on_tack has changed, need to wait until close hauled to change
        elif self.on_tack != current_tack:
            if abs(compass_angle) > 90: # going downwind
                if abs(compass_angle) < 170:
                    self.on_tack = current_tack
                    LOG.logger.info(f"Gybing {self.name} to {self.on_tack} at {current_time}")
                    self.last_gybe_time = current_time
                else:
                    self.on_tack = GYBING
            else: # going upwind
                if abs(compass_angle) >= 35:  # completed the tack
                    self.on_tack = current_tack  
                    self.last_tack_time = current_time
                    LOG.logger.info(f"Tacking {self.name} to {self.on_tack} at {current_time}")
                else:
                    self.on_tack = TACKING  # Still in the process of tacking
        return self.on_tack
    

    def update_penalty(self, time: float) -> None:
        """Observes the sailing, and determines if a penalty should be removed"""
        if self.penalty_turns == 0:
            return
        # Check if last tack and gybe were within the last 5 seconds.
        if (self.last_tack_time is not None and 
            self.last_gybe_time is not None and
            time - self.last_tack_time < 5 and
            time - self.last_gybe_time < 5):
            LOG.logger.info(f"Removing penalty turn")
            LOG.logger.info(f"Time: {time}, tack: {self.last_tack_time}, gybe: {self.last_gybe_time}")
            self.penalty_turns -= 1
            self.last_tack_time = None
            self.last_gybe_time = None    
    
    def update(self, time: float) -> None:
        self.update_tack(time)
        self.update_penalty(time)
    

    def step(self, wind: Tuple[float, float], time: float, after_start: bool) -> None:
        self.boat.step(time, wind)
        self.update(time)  # Computes tacks and gybes
        (below_line, crossing_line, over_line, hit_boat, hit_pin) = self.start_line.test(self.boat)
        self.start_internals = (below_line, crossing_line, over_line, hit_boat, hit_pin)
        if after_start:
            # if self.name == "boat01":
            #     if below_line:
            #         LOG.logger.info(f"{self.name} is below line")
            #     if crossing_line:
            #         LOG.logger.info(f"{self.name} is crossing line")
            #     if over_line:
            #         LOG.logger.info(f"{self.name} is over line")
            #     if hit_boat:
            #         LOG.logger.info(f"{self.name} is hit boat")
            #     if hit_pin:
            #         LOG.logger.info(f"{self.name} is hit pin")

            if below_line and self.start_state != self.STARTED:
                self.start_state = self.BELOW
            elif crossing_line and self.start_state == self.BELOW:
                self.start_state = self.CROSSING
            elif over_line and self.start_state == self.CROSSING:
                self.start_state = self.STARTED
            elif (crossing_line or over_line) and self.start_state not in [self.STARTED, self.CROSSING]:
                self.start_state = self.OVER
        
        if self.start_state == self.STARTED:
            (below_line, crossing_line, over_line, hit_boat, hit_pin) = self.finish_line.test(self.boat)
            if crossing_line:
                self.start_state = self.FINISHED
            
    def penalty(self, num_turns: int) -> None:
        self.penalty_turns = num_turns
        LOG.logger.info(f"Current penalty turns: {self.penalty_turns}")


# Then define the close() function with type hints
def close(player1: Player, player2: Player, boatlengths: float = 3) -> bool:
    """Are the two boats within N boat lengths of each other?  Use the center of the boats and circular test."""
    return np.linalg.norm(player1.boat.position - player2.boat.position) < boatlengths * BOAT_LENGTH_METERS

def collide(sprite1: pygame.sprite.Sprite, sprite2: pygame.sprite.Sprite) -> bool:
    return pygame.sprite.collide_mask(sprite1, sprite2) is not None

def rotation_matrix(theta: float) -> npt.NDArray[np.float64]:
    return np.array([[math.cos(theta), math.sin(theta)], 
                     [-1 * math.sin(theta), math.cos(theta)]])
# %%

def compute_interaction(player1: Player, player2: Player) -> Optional[Dict[str, Union[bool, float]]]:
    if close(player1, player2, 2):
        interaction = dict(
            # is_collide = collide(player1.boat.sprite, player2.boat.sprite),
            is_collide = collide(player1.boat.contact_sprite, player2.boat.contact_sprite),
            # does player2 have overlap in player1, eg player 2 is to port of player 1 with overlap.
            boat2_has_overlap_to_port = collide(player1.boat.port_sprite, player2.boat.sprite),
            boat2_has_overlap_to_stbd = collide(player1.boat.starboard_sprite, player2.boat.sprite),

            # does player1 have overlap in player2
            boat1_has_overlap_to_port = collide(player2.boat.port_sprite, player1.boat.sprite),
            boat1_has_overlap_to_stbd = collide(player2.boat.starboard_sprite, player1.boat.sprite),
        )
        # if there is no overlap, then check if which is behind
        if (not interaction["boat2_has_overlap_to_port"] and not interaction["boat2_has_overlap_to_stbd"]
            and not interaction["boat1_has_overlap_to_port"] and not interaction["boat1_has_overlap_to_stbd"]):
            interaction['boat1_behind_boat2'] = collide(player2.boat.behind_sprite, player1.boat.sprite)
            interaction['boat2_behind_boat1'] = collide(player1.boat.behind_sprite, player2.boat.sprite)
        else:
            interaction['boat1_behind_boat2'] = False
            interaction['boat2_behind_boat1'] = False

        return interaction
    return None


BOAT1_KEEP_CLEAR = (True, False)
BOAT2_KEEP_CLEAR = (False, True)
NO_RULE = (False, False)

class BoatPair:
    def __init__(self, player1: Player, player2: Player) -> None:
        self.player1 = player1
        self.player2 = player2
        self.keep_clear = NO_RULE
        self.rules_functions = { f"rule_{k}":v for (k, v) in zip(range(10, 18), [rule_10, rule_11, rule_12, rule_13, rule_14, rule_15, rule_16])}
        self.rules = { k:NO_RULE for k in self.rules_functions.keys()}
        # Add collision tracking
        self.in_collision = False

    def test(self) -> None:
        self.interaction = compute_interaction(self.player1, self.player2)
        if self.interaction is not None:
            self.collide = self.interaction["is_collide"]
            # Check for new collision
            if self.collide and not self.in_collision:
                LOG.logger.info(f"Collision between {self.player1.boat.tag} and {self.player2.boat.tag}")
                self.in_collision = True
                # Apply penalty based on who is keep clear
                for name, rule in self.rules.items():
                    if rule == BOAT1_KEEP_CLEAR:
                        LOG.logger.info(f"Penalty for {self.player1.boat.tag}")
                        self.player1.penalty(1)
                        break
                    elif rule == BOAT2_KEEP_CLEAR:
                        LOG.logger.info(f"Penalty for {self.player2.boat.tag}")
                        self.player2.penalty(1)
                        break
        else:
            self.collide = False
            
        # Reset collision state when boats separate
        if not self.collide:
            self.in_collision = False

        if self.interaction is not None:
            for name, rule in self.rules_functions.items():
                 self.rules[name] = rule(self.player1, self.player2, self.interaction)
        else:
            for name, rule in self.rules_functions.items():
                 self.rules[name] = NO_RULE

def rule_10(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """ON OPPOSITE TACKS
    When boats are on opposite tacks, a port-tack boat shall keep clear
    of a starboard-tack boat."""
    if player1.on_tack == PORT and player2.on_tack == STBD:
        return BOAT1_KEEP_CLEAR
    if player1.on_tack == STBD and player2.on_tack == PORT:
        return BOAT2_KEEP_CLEAR
    return NO_RULE

def rule_11(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """ON THE SAME TACK, OVERLAPPED
    When boats are on the same tack and overlapped, a windward boat
    shall keep clear of a leeward boat."""
    # if both boats are on port, and player1 is overlapped to leeward of player2, then player2 must keep clear
    if player1.on_tack == PORT and player2.on_tack == PORT:
        if interaction['boat1_has_overlap_to_stbd']:
            return BOAT2_KEEP_CLEAR
        if interaction['boat2_has_overlap_to_stbd']:
            return BOAT1_KEEP_CLEAR

    # if both boats are on stbd, and player1 is overlapped to leeward of player2, then player2 must keep clear
    if player1.on_tack == STBD and player2.on_tack == STBD:
        if interaction['boat1_has_overlap_to_port']:
            return BOAT2_KEEP_CLEAR
        if interaction['boat2_has_overlap_to_port']:
            return BOAT1_KEEP_CLEAR
    return NO_RULE

def rule_12(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """ON THE SAME TACK, NOT OVERLAPPED
    When boats are on the same tack and not overlapped, a boat clear
    astern shall keep clear of a boat clear ahead."""
    if player1.on_tack == player2.on_tack:
        if interaction['boat1_behind_boat2']:
            # Only apply rule if lead boat is not tacking
            if not player2.on_tack == TACKING:
                return BOAT1_KEEP_CLEAR
        if interaction['boat2_behind_boat1']:
            if not player1.on_tack == TACKING:
                return BOAT2_KEEP_CLEAR
    return NO_RULE

def rule_13(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """
    WHILE TACKING
    After a boat passes head to wind, she shall keep clear of other boats
    until she is on a close-hauled course. During that time rules 10, 11
    and 12 do not apply. If two boats are subject to this rule at the same
    time, the one on the other's port side or the one astern shall keep
    clear.
    """
    # I need to implement a finite state machine that detects tacking, and the delays the of the
    # rules 10, 11, 12 until the boat is on a close-hauled course.
    return NO_RULE

def rule_14(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """Avoiding Contact"""
    return NO_RULE

def rule_15(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """
    ACQUIRING RIGHT OF WAY
    When a boat acquires right of way, she shall initially give the other
    boat room to keep clear, unless she acquires right of way because of
    the other boat's actions.
    """
    return NO_RULE

def rule_16(player1: Player, player2: Player, interaction: Dict[str, Union[bool, float]]) -> Tuple[bool, bool]:
    """
    CHANGING COURSE
    16.1 When a right-of-way boat changes course, she shall give the other
    boat room to keep clear.
    """
    return NO_RULE


# %%
# Convert seconds to mins:seconds
def time_string(seconds: float) -> str:
    return f"{time.strftime('%M:%S', time.gmtime(seconds))}.{int((seconds % 1) * 10):01d}"


# %%

class BoatRace:
    def __init__(self, start_line: StartLine, finish_line: StartLine, 
                 players: List[Player], current_time: float,
                 start_sequence_length: float) -> None:
        self.start_line = start_line
        self.finish_line = finish_line
        self.start_sequence_length = start_sequence_length
        self.players = players
        self.pair = None
        self.p1 = None
        self.p2 = None
        self.start_time = None
        self.pair = BoatPair(self.players[0], self.players[1])
        self.p1, self.p2 = self.players[0], self.players[1]
        self.start_time = self.start_sequence_length + current_time

    def seconds_to_start(self, time: float) -> float:
        return self.start_time - time

    def time_left(self, time: float) -> str:
        seconds = self.seconds_to_start(time)
        return time_string(seconds if seconds > 0 else -seconds)
    
    def started(self, time: float) -> bool:
        return self.seconds_to_start(time) < 1

    def draw_and_update(self, screen: pygame.Surface, wind: Tuple[float, float], 
                       time: float) -> None:
        self.start_line.draw(screen)
        self.finish_line.draw(screen)
        for player in self.players:
            player.draw(screen)
            player.step(wind, time, self.started(time))



# %% [markdown]
# # The Game Object
# 
# I can't help but feel that a bunch of information should be stored "globally" and shared
# across all our objects.
# 
# - Current time.
# - The logs we are writing
# - The state we are reading (for replay)
# - The time decaying state:
#     - Overlaps
#     - Collisions
#     - Course changes
#     - Rules
# 
# 
# ## Temporal Logic
# 
# There are a lot of time dependent behaviors that need to be modeled.
# 
# If two boats collide, then we should suspend collision computations until they are clear of each other.
# 
# If a boat establishes overlap it should take a 1-2 seconds for the other boat to be "keep clear".  Other rules are similar.
# 
# A starboard boat needs to hold course to allow the port boat to avoid.

# %% [markdown]
# # The Game

# %%


GAME_LOG = TimedLog()


# %%

from abc import ABC, abstractmethod

class RaceConstructor(ABC):
    @abstractmethod
    def new_race(self, current_time: float, race_count: int) -> BoatRace:
        """Create and return a new race instance"""
        pass

class GamepadRace(RaceConstructor):
    def __init__(self, 
                 start_line=StartLine((5, 7.5), 5, 5, BLACK),
                 finish_line=StartLine((7.0, 7.5), 16, direction=0, color=RED),
                 boat_positions=[[45, [1, 3]], [45, [1, 12]]],
                 colors=[BLUE, YELLOW],
                 time_to_start=60):
        self.start_line = start_line
        self.finish_line = finish_line 
        self.boat_positions = boat_positions
        self.colors = colors
        self.time_to_start = time_to_start

    def new_race(self, current_time: float, race_count: int) -> BoatRace:
        # Create the boats and players, gamepad driven for now.  Ignoring the race_count for now.
        GAME_LOG.save(LOG_DIRECTORY, True)
        players: List[Player] = []
        for color, pad, (dir, position), id in zip(self.colors, GAMEPAD_MANAGER.gamepads(), self.boat_positions, it.count()):
            # convert id to string for tag, zero pad to 3 digits
            tag: str = f"boat{id:02d}"
            boat: GamepadBoat = GamepadBoat(bl2ned(position), dir, tag=tag, gamepad=pad, color=color)
            player: Player = Player(tag, boat, self.start_line, self.finish_line)
            players.append(player)
        return BoatRace(self.start_line, self.finish_line, players, current_time, self.time_to_start)


# %%

class KeyHandler:
    def __init__(self):
        self.handlers = {}
        
    def on_key(self, key, handler):
        """Register a handler function for a specific key"""
        self.handlers[key] = handler
        
    def update(self):
        """Check all registered keys and execute their handlers when pressed"""
        keys = pygame.key.get_pressed()
        for key, handler in self.handlers.items():
            if keys[key]:
                # Wait for key release to prevent multiple triggers
                while pygame.key.get_pressed()[key]:
                    pygame.event.pump()
                handler()

def run_game(race_constructor: RaceConstructor, start_time: float = 0.0) -> None:
    # Initialize printers with correct positions
    screen_height: int = SCREEN_SIZE_PIXELS[1]
    screen_width: int = SCREEN_SIZE_PIXELS[0]
    left_printer: ScreenPrinter = ScreenPrinter(initial_location=(10, screen_height - 200))
    right_printer: ScreenPrinter = ScreenPrinter(initial_location=(screen_width - 10, screen_height - 200), align='right')
    center_printer: ScreenPrinter = ScreenPrinter(initial_location=(screen_width // 2, 10), align='center')
    time_printer: ScreenPrinter = ScreenPrinter(initial_location=(screen_width // 2, screen_height // 2), align='center', 
                                 font_size=96, test_string="00:00.0")
    fps_printer: ScreenPrinter = ScreenPrinter(initial_location=(screen_width // 2, screen_height - 30), align='center')
    
    wind: Tuple[float, float] = (10, 0)
    frame_count: int = 0

    start_time: float = time.time()
    pause_start_time: Optional[float] = None
    total_pause_time: float = 0
    current_time: float = 0
    race_count: int = 0
    race: BoatRace = race_constructor.new_race(current_time, race_count)

    GAME_LOG.reset()

    # Set up key handlers
    key_handler: KeyHandler = KeyHandler()
    
    game_paused: bool = False
    
    def toggle_pause() -> None:
        nonlocal game_paused, pause_start_time, total_pause_time
        game_paused = not game_paused
        if game_paused:
            pause_start_time = time.time()
        else:
            # Add the duration of this pause to total pause time
            if pause_start_time is not None:
                total_pause_time += time.time() - pause_start_time
                pause_start_time = None
    
    def next_race() -> None:
        nonlocal race, game_paused, race_count
        race_count += 1
        race = race_constructor.new_race(current_time, race_count)
        game_paused = False
        
    def previous_race() -> None:    
        nonlocal race, game_paused, race_count
        if race_count > 0:
            race_count -= 1
            race = race_constructor.new_race(current_time, race_count)
            game_paused = False
    
    # Register key handlers
    key_handler.on_key(pygame.K_RIGHT, next_race)
    key_handler.on_key(pygame.K_LEFT, previous_race)
    key_handler.on_key(pygame.K_SPACE, toggle_pause)

    # Game loop
    done: bool = False
    while not done:
        key_handler.update()
        
        if game_paused:
            pygame.event.pump()
            continue
        
        # Calculate current time accounting for pauses
        current_time = time.time() - start_time - total_pause_time
        GAME_LOG.log_sync(current_time)
        
        # Reset all printers
        left_printer.reset()
        right_printer.reset()
        center_printer.reset()
        time_printer.reset()
        fps_printer.reset()
        
        SCREEN.fill(WHITE)

        # Time display (large, centered, and in light grey)
        time_string: str = race.time_left(current_time)
        time_printer.print_centered(time_string, SCREEN, color=(200, 200, 200))
        time_printer.draw(SCREEN)  # Draw time first to appear behind other elements

        for pad in GAMEPAD_MANAGER.gamepads():
            if pad.start_pressed():
                next_race()
            if pad.back_pressed():
                done = True
        
        for player in race.players:
            if player.start_state == Player.FINISHED:
                toggle_pause()
                next_race()

        for event in pygame.event.get():
            if event.type == pygame.MOUSEBUTTONDOWN:
                done = True

        race.draw_and_update(SCREEN, wind, current_time)
        race.pair.test()
        
        # FPS at bottom center
        fps_printer.print(f"FPS: {clock.get_fps():.1f}")
        
        # Blue boat info
        left_printer.print(f"Start: {race.p1.start_state}")
        # left_printer.print(f"Start internals: {race.p1.start_internals}")
        left_printer.print(f"Tack: {race.p1.on_tack}")
        if race.p1.penalty_turns > 0:
            left_printer.print(f"Penalty!! turns: {race.p1.penalty_turns:.0f}°")

        # Yellow boat info
        right_printer.print(f"Start: {race.p2.start_state}")
        #right_printer.print(f"Start internals: {race.p2.start_internals}")
        right_printer.print(f"Tack: {race.p2.on_tack}")
        if race.p2.penalty_turns > 0:
            right_printer.print(f"Penalty!! turns: {race.p2.penalty_turns:.0f}°")
                
        # Handle rules and collisions
        rights: str = NO_RULE
        for k, v in race.pair.rules.items():
            if v != NO_RULE:
                rights = v
                if v == BOAT1_KEEP_CLEAR:
                    center_printer.print(f"Blue keep clear!, {k}")
                if v == BOAT2_KEEP_CLEAR:
                    center_printer.print(f"Yellow keep clear!, {k}")

        if race.pair.collide:
            if rights == BOAT1_KEEP_CLEAR:
                center_printer.print("Blue COLLISION!")
            if rights == BOAT2_KEEP_CLEAR:
                center_printer.print("Yellow COLLISION!")
        
        # Draw the text with colored boxes
        left_printer.draw(SCREEN, BLUE)
        right_printer.draw(SCREEN, YELLOW)
        center_printer.draw(SCREEN)
        fps_printer.draw(SCREEN)

        # Update the screen
        pygame.display.flip()

        clock.tick(GAME_FPS)
        frame_count += 1


class RuleTest:
    def __init__(self, name, boat1_pos, boat1_heading, boat1_speed, 
                 boat2_pos, boat2_heading, boat2_speed, expected_rule,
                 time_to_start: float = 60, joystick_position: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)):
        self.name = name
        self.boat1_pos = bl2ned(boat1_pos)
        self.boat1_heading = boat1_heading
        self.boat1_speed = boat1_speed
        self.boat2_pos = bl2ned(boat2_pos)
        self.boat2_heading = boat2_heading
        self.boat2_speed = boat2_speed
        self.expected_rule = expected_rule
        self.time_to_start = time_to_start
        self.joystick_position = joystick_position
        
# Define test cases
TEST_BOAT_SPEED = 3
RULE_TESTS = [
    RuleTest(
        "Clear Ahead-Astern",
        boat1_pos=[5, 7], boat1_heading=45, boat1_speed=TEST_BOAT_SPEED,  # Ahead
        boat2_pos=[4, 6], boat2_heading=45, boat2_speed=TEST_BOAT_SPEED * 1.5,  # Astern but faster
        expected_rule=BOAT2_KEEP_CLEAR,
        time_to_start=30,  # Shorter time for this test
        joystick_position=(0.0, 0.0, 0.0, 0.0)
    ),
    RuleTest(
        "Port-Starboard",
        boat1_pos=[3, 6], boat1_heading=45, boat1_speed=TEST_BOAT_SPEED,  # Port tack
        boat2_pos=[3, 8], boat2_heading=-45, boat2_speed=TEST_BOAT_SPEED,  # Starboard tack
        expected_rule=BOAT1_KEEP_CLEAR,
        time_to_start=20,  # Medium time for this test
        joystick_position=(0.0, 0.0, 0.0, 0.0)
    ),
    RuleTest(
        "Windward-Leeward Port",
        boat1_pos=[3, 6], boat1_heading=55, boat1_speed=TEST_BOAT_SPEED,  # Leeward
        boat2_pos=[3, 7], boat2_heading=40, boat2_speed=TEST_BOAT_SPEED,  # Windward
        expected_rule=BOAT2_KEEP_CLEAR,
        time_to_start=60,  # Full time for this test
        joystick_position=(0.0, 0.0, 0.0, 0.0)
    ),
    RuleTest(
        "Both not over!",
        boat1_pos=[3, 6], boat1_heading=45, boat1_speed=TEST_BOAT_SPEED,  # Leeward
        boat2_pos=[3, 7], boat2_heading=45, boat2_speed=TEST_BOAT_SPEED,  # Windward
        expected_rule=NO_RULE,
        time_to_start=5,  # Full time for this test
        joystick_position=(0.0, 0.0, 0.0, 0.0)
    ),
    RuleTest(
        "Both over!",
        boat1_pos=[3, 6], boat1_heading=45, boat1_speed=TEST_BOAT_SPEED,  # Leeward
        boat2_pos=[3, 7], boat2_heading=45, boat2_speed=TEST_BOAT_SPEED,  # Windward
        expected_rule=NO_RULE,
        time_to_start=8,  # Full time for this test
        joystick_position=(0.0, 0.0, 0.0, 0.0)
    ),
    RuleTest(
        "Blue over!",
        boat1_pos=[3.5, 6], boat1_heading=45, boat1_speed=TEST_BOAT_SPEED,  # Leeward
        boat2_pos=[3, 7], boat2_heading=45, boat2_speed=TEST_BOAT_SPEED,  # Windward
        expected_rule=NO_RULE,
        time_to_start=5  # Full time for this test
    ),
]

class DummyGamePad(GamePad):
    """A dummy gamepad that always returns neutral positions"""
    def __init__(self, joystick_position: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)):
        self.name = "DummyPad"
        self.joystick_position = joystick_position
        
    def get_joystick(self) -> Tuple[float, float, float, float]:
        return self.joystick_position
    
    def start_pressed(self) -> bool:
        return False
        
    def back_pressed(self) -> bool:
        return False

class TestRace(RaceConstructor):
    def __init__(self):
        self.start_line = StartLine((5, 7.5), 5, 5, BLACK)
        self.finish_line = StartLine((7.0, 7.5), 16, direction=0, color=RED)
        
    def new_race(self, current_time, race_count):
        """Create a race with boats in test positions"""
        GAME_LOG.save(LOG_DIRECTORY, True)
        
        # Get current test case
        test_number = race_count % len(RULE_TESTS)
        test = RULE_TESTS[test_number]
        LOG.logger.info(f"Running test case {test_number}: {test.name}")

        # Use real gamepads if available, otherwise use dummy ones
        real_gamepads = GAMEPAD_MANAGER.gamepads()
        if len(real_gamepads) >= 2:
            LOG.logger.info("Using real gamepads")
            gamepads = real_gamepads[:2]
        else:
            LOG.logger.info("Using dummy gamepads")
            if hasattr(test, 'joystick_position'):
                gamepads = [DummyGamePad(test.joystick_position), DummyGamePad(test.joystick_position)]
            else:
                gamepads = [DummyGamePad(), DummyGamePad()]
        
        # Create boats with test positions and states
        LOG.logger.info(f"Creating boat1 at position {test.boat1_pos}, heading {test.boat1_heading}, speed {test.boat1_speed}")
        boat1 = GamepadBoat(test.boat1_pos, test.boat1_heading, tag="Blue", 
                           gamepad=gamepads[0], color=BLUE)
        boat1.speed = test.boat1_speed
        
        LOG.logger.info(f"Creating boat2 at position {test.boat2_pos}, heading {test.boat2_heading}, speed {test.boat2_speed}")
        boat2 = GamepadBoat(test.boat2_pos, test.boat2_heading, tag="Yellow", 
                           gamepad=gamepads[1], color=YELLOW)
        boat2.speed = test.boat2_speed
        
        players = [
            Player("Blue", boat1, self.start_line, self.finish_line),
            Player("Yellow", boat2, self.start_line, self.finish_line)
        ]
        
        LOG.logger.info(f"Expected rule: {test.expected_rule}")
        return BoatRace(self.start_line, self.finish_line, players, current_time, test.time_to_start)


def run_test_mode():
    """Run the game in test mode"""
    LOG.logger.info("Starting test mode")
    test_race = TestRace()
    
    def next_test(current_time):
        test_race.next_test()
        return test_race.new_race(current_time)
    
    run_game(test_race, test_mode=True, next_test_func=next_test)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--test', '-t', action='store_true', help='Run in test mode')
    parser.add_argument('--time_to_start', '-s', type=float, default=60, help='Time to start the game at (in seconds)')
    args = parser.parse_args()
    
    if args.test:
        testmode_race = TestRace()
        run_game(testmode_race)
    else:
        gamepad_race = GamepadRace(time_to_start=args.time_to_start)
        run_game(gamepad_race)

