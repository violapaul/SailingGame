#!/usr/bin/env python3
"""
Sailing Physics Engine

Core sailing physics and boat dynamics for the sailing game.
Implements realistic wind effects, boat motion, and coordinate transformations.

Features:
- Realistic boat physics with wind effects and polar diagrams
- Coordinate system conversions (NED, screen, boat lengths)
- Boat visualization with sails and hull geometry
- Wind and current modeling
- Performance calculations based on polar data

Classes:
- RawBoat: Base boat class with physics engine
- BoatSprite: Pygame sprite for boat visualization

Constants:
- SCALE: Display scaling factor
- BOAT_LENGTH_METERS: Physical boat length (10.5m)
- PIXELS_PER_METER: Display scaling
- KNOTS_TO_MPS: Speed conversion factor

Coordinate Systems:
- NED: North-East-Down (physics calculations)
- Screen: Pygame coordinates (display)
- Boat Lengths: Relative positioning

Author: [Your Name]
License: [Your License]
"""

import numpy as np
import math
import pygame
import os
import pandas as pd
from typing import Tuple, List, Dict, Union, Optional, Any, Callable
import numpy.typing as npt
NDArray = npt.NDArray[np.float64]

import Libraries.polars as polars
import Libraries.compass as compass


from Libraries.log_helper import LOG

# Coordinate system conversions, we generally use NED coordinates (which is really north-east-down,
# but we use it as north-east only!). 
def north(ned: NDArray) -> float:
    return ned[0]

def east(ned: NDArray) -> float:
    return ned[1]

# Constants for boat visualization and physics
SCALE: float = 2.0
BOAT_LENGTH_METERS: float = 10.5 
BOAT_LENGTH_PIXELS: float = 60 * SCALE
PIXELS_PER_METER: float = BOAT_LENGTH_PIXELS / BOAT_LENGTH_METERS
KNOTS_TO_MPS: float = 0.514444444

STBD: str = 'stbd'
PORT: str = 'port'
TACKING: str = 'tacking'
GYBING: str = 'gybing'
BEHIND: str = 'behind'

# Colors
BLACK: Tuple[int, int, int] = (0, 0, 0)
WHITE: Tuple[int, int, int] = (255, 255, 255)
RED: Tuple[int, int, int] = (255, 0, 0)
GREEN: Tuple[int, int, int] = (0, 255, 0)
YELLOW: Tuple[int, int, int] = (255, 216, 1)
GREY: Tuple[int, int, int] = (128, 128, 128)
BLUE: Tuple[int, int, int] = (0, 0, 255)

# Boat outline geometry
BOAT_OUTLINE_CENTERED: NDArray = [1, -1] * np.array([
    [ 2.10198727e-18, -4.66243153e-01],
    [ 1.10514795e-01, -4.66243153e-01],
    [ 1.47410654e-01, -1.90822394e-01],
    [ 1.54061625e-01,  7.60289751e-03],
    [ 1.25198640e-01,  2.02315955e-01],
    [ 6.51117286e-02,  3.81620964e-01],
    [ 1.99418999e-18,  5.31768883e-01],
    [ 1.99418999e-18,  5.31768883e-01],
    [-6.51117286e-02,  3.81620964e-01],
    [-1.25198640e-01,  2.02315955e-01],
    [-1.54061625e-01,  7.60289751e-03],
    [-1.47410654e-01, -1.90822394e-01],
    [-1.10514795e-01, -4.66243153e-01],
    [ 1.88639271e-18, -4.66243153e-01]])

# Move coordinates to positive quadrant
BOAT_OUTLINE: NDArray = BOAT_OUTLINE_CENTERED - BOAT_OUTLINE_CENTERED.min(0)
BOAT_OUTLINE_METERS: NDArray = BOAT_LENGTH_METERS * BOAT_OUTLINE
BOAT_OUTLINE_PIXELS: NDArray = BOAT_OUTLINE_METERS * PIXELS_PER_METER
BOAT_SIZE_PIXELS: NDArray = BOAT_OUTLINE_PIXELS.max(0)


## Display the sails
# 
# In order to display the "tack" of the boat, it is handy to show the sails. One reasonable picture
# for the sails can be generated using a NACA airfoil generator.  (Honestly I forgot which number I
# used).
# 
# Here is an example.   http://airfoiltools.com/airfoil/naca4digit?MNaca4DigitForm%5Bcamber%5D=5&MNaca4DigitForm%5Bposition%5D=40&MNaca4DigitForm%5Bthick%5D=2&MNaca4DigitForm%5BnumPoints%5D=81&MNaca4DigitForm%5BcosSpace%5D=0&MNaca4DigitForm%5BcosSpace%5D=1&MNaca4DigitForm%5BcloseTe%5D=0&yt0=Plot
# 

#  Positions for points on an "airfoil" that looks vaguely like a sail.

AIRFOIL: NDArray = np.fliplr(np.array([
  [1.000135,  0.000507],
  [0.976008,  0.008267],
  [0.905777,  0.029095],
  [0.795826,  0.056564],
  [0.656425,  0.082547],
  [0.500979,  0.099814],
  [0.344140,  0.103300],
  [0.201530,  0.084811],
  [0.089902,  0.051992],
  [0.020679,  0.019589],
  [0.000000,  0.000000],
  [0.028265, -0.000611],
  [0.101081,  0.015282],
  [0.210685,  0.037595],
  [0.346843,  0.053728],
  [0.499021,  0.055741],
  [0.652592,  0.048665],
  [0.791959,  0.034479],
  [0.903240,  0.017781],
  [0.975049,  0.004519],
  [0.999865, -0.000507]
  ]))

# rotation matrix for airfoil
rot_rad: float = np.radians(16)
AIRFOIL_ROT: NDArray = np.array([[np.cos(rot_rad), -np.sin(rot_rad)], 
                                [np.sin(rot_rad), np.cos(rot_rad)]])
JIB: NDArray = AIRFOIL.dot(AIRFOIL_ROT)

rot_rad: float = np.radians(12)
AIRFOIL_ROT: NDArray = np.array([[np.cos(rot_rad), -np.sin(rot_rad)], 
                                [np.sin(rot_rad), np.cos(rot_rad)]])
MAIN: NDArray = AIRFOIL.dot(AIRFOIL_ROT)

boat_center: NDArray = BOAT_OUTLINE_METERS.mean(0)
MAIN = PIXELS_PER_METER * (MAIN * 6 + boat_center + np.array([0, -2]))
JIB = PIXELS_PER_METER * (JIB * 3.1 + boat_center + np.array([0, -5.1]))

def expanded_outline(outline: NDArray, meters: float) -> NDArray:
    """Create a new outline that is expanded by meters in length and width."""
    # Get current dimensions of boat outline
    dims = (outline.max(0) - outline.min(0))
    scale = (dims + meters) / dims  # Scale width less since boat is longer

    expanded = outline * scale  # Use element-wise multiplication instead of matrix multiplication
    expanded = expanded - expanded.min(0)
    LOG.logger.debug(f"Expanded boat width: {expanded[:,0].max()}, length: {expanded[:,1].max()}")
    
    return expanded

# Generate sail shapes
def generate_sails() -> Tuple[NDArray, NDArray]:
    """Generate jib and main sail shapes"""
    # Rotation matrix for jib
    rot_rad: float = np.radians(16)
    airfoil_rot = np.array([[np.cos(rot_rad), -np.sin(rot_rad)], 
                           [np.sin(rot_rad), np.cos(rot_rad)]])
    jib = AIRFOIL.dot(airfoil_rot)

    # Rotation matrix for main
    rot_rad: float = np.radians(12)
    airfoil_rot = np.array([[np.cos(rot_rad), -np.sin(rot_rad)], 
                           [np.sin(rot_rad), np.cos(rot_rad)]])
    main = AIRFOIL.dot(airfoil_rot)

    # Scale and position sails
    boat_center = BOAT_OUTLINE_METERS.mean(0)
    main = PIXELS_PER_METER * (main * 6 + boat_center + np.array([0, -2]))
    jib = PIXELS_PER_METER * (jib * 3.1 + boat_center + np.array([0, -5.1]))

    return jib, main

# Coordinate system conversions
def ned2screen(ned: NDArray, screen_height: int) -> NDArray:
    """Convert NED (North-East-Down) coordinates to screen coordinates"""
    return PIXELS_PER_METER * np.array((ned[1], screen_height-ned[0]))

def screen2ned(screen: NDArray, screen_height: int) -> NDArray:
    """Convert screen coordinates to NED coordinates"""
    return np.array((screen_height-screen[1], screen[0])) / PIXELS_PER_METER

def bl2ned(ned_in_boatlengths: Union[List[float], NDArray]) -> NDArray:
    """Convert boat lengths to meters in NED coordinates"""
    return BOAT_LENGTH_METERS * np.asarray(ned_in_boatlengths)

def bl2screen(ned_in_boatlengths: Union[List[float], NDArray], screen_height: int) -> NDArray:
    """Convert boat lengths to screen coordinates"""
    ned = bl2ned(ned_in_boatlengths)
    return PIXELS_PER_METER * np.array((ned[1], screen_height-ned[0]))


class BoatSprite(pygame.sprite.Sprite):
    """A sprite class for rendering boats with sails"""
    def __init__(self, position: Tuple[float, float], scale: float, color: Tuple[int, int, int]):
        super().__init__()
        self.color: Tuple[int, int, int] = color
        self.size: NDArray = BOAT_SIZE_PIXELS * scale
        self.surface: pygame.Surface = pygame.Surface(self.size, pygame.SRCALPHA)
        pygame.draw.polygon(self.surface, self.color, scale * BOAT_OUTLINE_PIXELS)
        
        # Generate head to wind image (no sails)
        self.head_to_wind_image: pygame.Surface = self.surface.copy()
        
        # Generate sail shapes
        jib, main = generate_sails()
        pygame.draw.polygon(self.surface, WHITE, scale * jib)
        pygame.draw.polygon(self.surface, WHITE, scale * main)
        
        # Store port and starboard images
        self.port_image: pygame.Surface = self.surface
        self.stbd_image: pygame.Surface = pygame.transform.flip(self.surface, True, False)
        self.image: pygame.Surface = self.surface
        self.rect: pygame.Rect = self.surface.get_rect()
        self.mask: pygame.mask.Mask

    def place(self, position: Tuple[float, float], angle: float, tack: str) -> None:
        """Update sprite position and orientation"""
        if tack == 'port':
            self.image = pygame.transform.rotate(self.port_image, angle)
        elif tack == 'stbd':
            self.image = pygame.transform.rotate(self.stbd_image, angle)
        else:  # tacking
            self.image = pygame.transform.rotate(self.head_to_wind_image, angle)
            
        self.rect = self.image.get_rect(center=position)
        self.mask = pygame.mask.from_surface(self.image)



POLARS_DIR: str = "/Users/viola/Dropbox/Data/Polars"
POLAR_CACHE: Dict[str, Callable[[List[List[float]]], NDArray]] = {}

def load_polar_data(boat_name: str, polars_dir: str = POLARS_DIR, display: bool = False) -> Callable[[List[List[float]]], NDArray]:
    """
    Load and process polar data for the boat from a TimeZero file.
    
    Args:
        polars_dir (str): Directory containing polar data files
        boat_file (str): Name of the boat's polar data file
        
    Returns:
        tuple: (polar_spline, dfAll) where polar_spline is the interpolation function
               and dfAll contains the resampled polar data
    """
    boat_file = boat_name + ".xml"
    if boat_file in POLAR_CACHE:
        return POLAR_CACHE[boat_file]

    boat_name, df_polars = polars.read_timezero_file(os.path.join(polars_dir, boat_file))

    # remove all the rows where tws is greater than 20
    df_polars = df_polars[df_polars.tws <= 20]
    
    # make sure you can't sail upwind!
    new_rows = [{'tws': tws, 'twa': 0, 'btv': 0} for tws in df_polars.tws.unique()]
    df_polars = pd.concat([df_polars, pd.DataFrame(new_rows)], ignore_index=True)
    
    # sort rows by tws, then twa
    df_polars = df_polars.sort_values(['tws', 'twa'])

    # fix the btv for twa = 180, linearly extrapolate from 160 and 170
    df_polars.loc[df_polars.twa == 180, 'btv'] = df_polars.loc[df_polars.twa == 170, 'btv'].values + \
                                          (df_polars.loc[df_polars.twa == 170, 'btv'].values -
                                           df_polars.loc[df_polars.twa == 160, 'btv'].values)

    polar_spline = polars.polar_spline(df_polars)

    dfAll = polars.resample_polars(df_polars, np.linspace(0, 180, 30), np.linspace(0, 20, 10))
    if display:
        print(df_polars.pivot(index='twa', columns='tws', values='btv'))
        polars.plot_polars_entries(dfAll)

    POLAR_CACHE[boat_file] = polar_spline
    return polar_spline

BOAT_NAME: str = "J105"

class RawBoat:
    """Base class for boat physics and state management"""
    def __init__(self, position: NDArray, direction: float, boat_name: str = BOAT_NAME):
        self.speed: float = 0
        self.position: NDArray = position
        self.polars: Optional[Callable[[List[List[float]]], NDArray]] = load_polar_data(boat_name=boat_name)
        self.direction: float = math.radians(direction)
        self.rudder: float = 0.0
        self.sheet_on: float = 0.0
        self.delta_angle: float = 0.0
        self.target_speed: float = 0.0
        self.graphical_speed: float = 0.0
        

    def dynamics(self, rudder: float, sheet_on: float, wind: Tuple[float, float]) -> None:
        """Update boat state based on controls and wind"""
  
        # Non-linear rudder response
        delta_angle = np.power(np.abs(rudder), 3) * np.sign(rudder)
        delta_angle = 6 * np.sqrt(self.speed) * delta_angle / 10

        # Update heading
        self.direction += (2 * math.pi/360) * delta_angle
        self.direction = self.direction % (2 * math.pi)
        

        # Calculate target speed from polars if available
        if self.polars:
            signed_angle = compass.sign_angle(np.degrees(self.direction) - wind[1])
            target_speed = self.polars([[wind[0], abs(signed_angle)]])[0][0]
        else:
            target_speed = 6

        # Apply sail controls
        sheet_on = min(0, sheet_on)
        speed_factor = (1 + sheet_on/1.5) * target_speed
        
        # Update speed with momentum
        alpha: float = 0.994
        self.speed = alpha * self.speed + (1 - alpha) * speed_factor
        
        # Update position
        self.graphical_speed = 2 * KNOTS_TO_MPS * self.speed / 60
        self.position = self.position + self.graphical_speed * np.array([
            math.cos(self.direction), 
            math.sin(self.direction)
        ])
        # LOG.logger.info(f"R: {rudder}, S: {sheet_on}, D: {delta_angle}, H: {self.direction}")
        
        
      # supports logging
        self.rudder = rudder
        self.sheet_on = sheet_on
        self.delta_angle = delta_angle        
                

    def state(self) -> Dict[str, Union[float, NDArray]]:
        """Return current boat state"""
        return {
            'direction': self.direction,
            'position': self.position,
            'speed': self.speed
        }

    def set_state(self, state: Dict[str, Union[float, NDArray]]) -> None:
        """Set boat state"""
        self.direction = state['direction']
        self.position = state['position']
        self.speed = state['speed'] 


     
        


