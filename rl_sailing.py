#!/usr/bin/env python3
"""
Reinforcement Learning Environment for Sailing Game

Gymnasium-compatible environment for training AI agents to sail.
Provides a standardized interface for reinforcement learning algorithms.

Features:
- Gymnasium-compatible observation and action spaces
- Normalized state and action representations
- Real-time visualization with Pygame
- Gamepad controller integration
- Polar diagram-based performance modeling
- Wind and physics simulation

Classes:
- SailboatEnv: Main gymnasium environment
- SailboatVisualizer: Real-time rendering
- GamePadController: Human controller interface

Observation Space (normalized):
- [x, y, heading, speed, wind_speed, wind_angle]
- All values normalized to [-1, 1]

Action Space (normalized):
- [sail_angle, rudder_angle]
- Both values normalized to [-1, 1]

Usage:
    env = SailboatEnv()
    obs, info = env.reset()
    
    for _ in range(1000):
        action = env.action_space.sample()
        obs, reward, done, truncated, info = env.step(action)
        env.render()
        
        if done:
            obs, info = env.reset()

Dependencies:
- gymnasium: RL environment interface
- stable-baselines3: RL algorithms
- pygame: Visualization
- hidapi: Gamepad support

Author: [Your Name]
License: [Your License]
"""

import gymnasium as gym
from gymnasium import spaces
import numpy as np
import pygame
import os
import pandas as pd
import pygame
import signal
import hid

from stable_baselines3 import PPO
from stable_baselines3.common.env_checker import check_env


import Libraries.polars as polars
from Libraries.log_helper import LOG
LOG.set_logging_level('INFO')

class GamePadController:
    def __init__(self):
        self.gamepad = None
        self.connect()
        self.reset()
        
    def connect(self):
        """Connect to first available Logitech controller"""
        substring_to_match = "Logitech Dual"
        for device in hid.enumerate():
            if substring_to_match in device['product_string']:
                vendor_id = device['vendor_id']
                product_id = device['product_id']
                self.gamepad = hid.Device(vendor_id, product_id, device['serial_number'])
                self.gamepad.nonblocking = True
                LOG.logger.info(f"Connected to gamepad: {device['product_string']}")
                return
        LOG.logger.warning(f"Could not find device with name {substring_to_match}")

    def reset(self):
        """Reset controller state"""
        self.joystick = np.array([0, 0, 0, 0])
        self.buttons = [0, 0, 0, 0]
        
    def read(self):
        """Read current controller state"""
        if not self.gamepad:
            return self.joystick, self.buttons
            
        report = self.gamepad.read(64)
        if report and len(report) == 8:
            # Convert first 4 values to joystick positions
            report_values = [int(x) for x in report[:4]]
            self.joystick = [1, -1, 1, -1] * (np.array(report_values) - 128)/128
            self.buttons = report[4:]
            
        return self.joystick, self.buttons
        
    def get_actions(self):
        """Convert joystick readings to normalized actions"""
        joystick, _ = self.read()
        if len(joystick) >= 4:
            # Use left stick Y for sail and right stick X for rudder
            return np.array([joystick[1], joystick[2]], dtype=np.float32)
        return np.array([0.0, 0.0], dtype=np.float32)
        
    def close(self):
        if self.gamepad:
            self.gamepad.close()
            self.gamepad = None

GAMEPAD_CONTROLLER = GamePadController()

# Register signal handlers
def signal_handler(signum, frame):
    LOG.logger.info("Quitting pygame")
    pygame.display.quit() 
    pygame.quit()
    GAMEPAD_CONTROLLER.close()
    LOG.logger.info("Exiting")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)  # Handle Ctrl+C
signal.signal(signal.SIGTERM, signal_handler) # Handle termination request

# Constants for boat visualization (from sailing_game.py)
BOAT_LENGTH_METERS = 10.5
BOAT_LENGTH_PIXELS = 60 * 2.0  # Scale factor of 2.0
PIXELS_PER_METER = BOAT_LENGTH_PIXELS / BOAT_LENGTH_METERS

# Boat outline and sail shapes from sailing_game.py
BOAT_OUTLINE_CENTERED = [1, -1] * np.array([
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
BOAT_OUTLINE = BOAT_OUTLINE_CENTERED - BOAT_OUTLINE_CENTERED.min(0)
BOAT_OUTLINE_METERS = BOAT_LENGTH_METERS * BOAT_OUTLINE
BOAT_OUTLINE_PIXELS = BOAT_OUTLINE_METERS * PIXELS_PER_METER
BOAT_SIZE_PIXELS = BOAT_OUTLINE_PIXELS.max(0)

boat_center = BOAT_OUTLINE_METERS.mean(0)

# Load the polars
POLARS_DIR = "/Users/viola/Dropbox/Data/Polars"
BOAT_FILE = "J105.xml"

def load_polar_data(polars_dir=POLARS_DIR, boat_file=BOAT_FILE, display=False):
    """
    Load and process polar data for the boat from a TimeZero file.
    
    Args:
        polars_dir (str): Directory containing polar data files
        boat_file (str): Name of the boat's polar data file
        
    Returns:
        tuple: (polar_spline, dfAll) where polar_spline is the interpolation function
               and dfAll contains the resampled polar data
    """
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

    # print(df_polars.pivot(index='twa', columns='tws', values='btv'))

    polar_spline = polars.polar_spline(df_polars)

    dfAll = polars.resample_polars(df_polars, np.linspace(0, 180, 30), np.linspace(0, 20, 10))
    if display:
        polars.plot_polars_entries(dfAll)
    
    return polar_spline, dfAll


class SailboatEnv(gym.Env):
    def __init__(self, controller=None):
        super(SailboatEnv, self).__init__()
        
        # Load polar data
        self.polar_spline, _ = load_polar_data()
        
        # Action space: [sail_angle, rudder_angle] normalized to [-1, 1]
        self.action_space = spaces.Box(
            low=np.array([-1.0, -1.0], dtype=np.float32),
            high=np.array([1.0, 1.0], dtype=np.float32), 
            dtype=np.float32
        )
        
        # Observation space: normalized values
        # [x, y, heading, speed, wind_speed, wind_angle]
        self.observation_space = spaces.Box(
            low=np.array([-1.0, -1.0, -1.0, -1.0, -1.0, -1.0], dtype=np.float32),
            high=np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0], dtype=np.float32),
            dtype=np.float32
        )
        
        # Store scaling factors for denormalization
        self.max_position = 100.0  # meters
        self.max_speed = 30.0  # knots
        self.max_wind_speed = 30.0  # knots
        
        # Constants from sailing_game.py
        self.BOAT_LENGTH_METERS = 10.5
        self.KNOTS_TO_MPS = 0.514444444
        
        # Initialize visualization
        self.viewer = None
        self.reset()
        
        if controller is None:
            self.use_controller = False
            self.controller = None
        else:
            self.use_controller = True
            self.controller = controller

    def _normalize_state(self, state):
        x, y, heading, speed, wind_speed, wind_angle = state
        return np.array([
            x / self.max_position,
            y / self.max_position,
            heading / np.pi,
            speed / self.max_speed,
            wind_speed / self.max_wind_speed,
            wind_angle / np.pi
        ], dtype=np.float32)

    def _denormalize_action(self, action):
        sail_angle, rudder_angle = action
        return np.array([
            sail_angle * (np.pi/4),  # Scale to [-π/4, π/4]
            rudder_angle * (np.pi/4)  # Scale to [-π/4, π/4]
        ], dtype=np.float32)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        # Initialize state with random heading
        random_heading = self.np_random.uniform(-np.pi, np.pi)
        raw_state = np.array([
            0.0,                    # x position
            0.0,                    # y position
            random_heading,         # heading
            0.0,                    # speed
            10.0,                  # wind speed (constant for now)
            np.pi/2                # wind angle (from north)
        ], dtype=np.float32)
        
        self.state = raw_state
        return self._normalize_state(raw_state), {}

    def step(self, action):
        # Override action with controller input if enabled
        if self.use_controller and self.controller:
            action = self.controller.get_actions()
            LOG.logger.info(f"Controller action: {action}")
            
        # Denormalize action
        action = self._denormalize_action(action)
        
        sail_angle, rudder_angle = action
        x, y, heading, speed, wind_speed, wind_angle = self.state

        # Update heading based on rudder - fix turning direction
        delta_angle = -np.power(np.abs(rudder_angle), 3) * np.sign(rudder_angle)  # Added negative sign
        delta_angle = 6 * np.sqrt(max(speed, 0.1)) * delta_angle / 10
        heading += (2 * np.pi/360) * delta_angle
        heading = ((heading + np.pi) % (2 * np.pi)) - np.pi

        # Calculate relative wind angle
        relative_wind_angle = wind_angle - heading  # Changed back to original order
        relative_wind_angle = (relative_wind_angle + np.pi) % (2*np.pi) - np.pi

        # Get target speed from polar diagram
        target_speed = self.polar_spline([[wind_speed, abs(np.degrees(relative_wind_angle))]])[0][0]
        
        # Apply sail efficiency
        sheet_factor = np.clip(1.0 - abs(sail_angle)/(np.pi/4), 0.0, 1.0)
        speed_factor = sheet_factor * target_speed
        
        # Update speed with momentum
        alpha = 0.994
        speed = alpha * speed + (1 - alpha) * speed_factor
        speed = np.clip(speed, 0.0, self.max_speed)

        # Convert speed to m/s and update position
        # Fix coordinate system to match visualization
        speed_mps = self.KNOTS_TO_MPS * speed
        x += speed_mps * np.cos(heading)  # Changed back to cos
        y += speed_mps * np.sin(heading)  # Changed back to sin
        
        x = np.clip(x, -self.max_position, self.max_position)
        y = np.clip(y, -self.max_position, self.max_position)

        # Update state
        self.state = np.array([x, y, heading, speed, wind_speed, wind_angle], dtype=np.float32)

        # Calculate reward
        reward = float(np.clip(speed_mps * np.sin(heading), -10, 10))  # Changed back to sin
        
        # Check if done
        done = bool(abs(x) > 0.95 * self.max_position or abs(y) > 0.95 * self.max_position)
        
        return self._normalize_state(self.state), reward, done, False, {}

    def render(self):
        if self.viewer is None:
            self.viewer = SailboatVisualizer(self)
        self.viewer.render()
        
    def close(self):
        if self.controller:
            self.controller.close()
        if self.viewer:
            self.viewer.close()

# %%


def train_model():
    # Instantiate the environment
    env = SailboatEnv()

    # Check the environment
    check_env(env)

    # Define and train the agent
    model = PPO("MlpPolicy", env, verbose=1)
    model.learn(total_timesteps=10000)

    # Save the trained model
    model.save("ppo_sailboat")
    return model

# train_model()

# %%


class SailboatVisualizer:
    def __init__(self, env):
        pygame.init()
        self.env = env
        self.screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption("Sailboat Simulation")
        self.clock = pygame.time.Clock()
        
        # Load boat outline and sail shapes from sailing_game.py
        self.BOAT_OUTLINE = BOAT_OUTLINE_PIXELS  # From sailing_game.py
        
        # Colors
        self.BLUE = (0, 0, 255)
        self.WHITE = (255, 255, 255)

    def draw_boat(self, x, y, heading):
        # Convert position to screen coordinates - fix coordinate transformation
        screen_x = 400 + x * PIXELS_PER_METER
        screen_y = 300 - y * PIXELS_PER_METER  # Negative because screen coordinates increase downward
        
        # Create rotated surfaces
        boat_surface = pygame.Surface(BOAT_SIZE_PIXELS, pygame.SRCALPHA)
        pygame.draw.polygon(boat_surface, self.BLUE, self.BOAT_OUTLINE)
        

        # Rotate and blit - fix angle conversion
        angle_deg = -np.degrees(heading)  # Negative because pygame rotates clockwise
        rotated = pygame.transform.rotate(boat_surface, angle_deg)
        rect = rotated.get_rect(center=(screen_x, screen_y))
        self.screen.blit(rotated, rect)

    def render(self):
        self.screen.fill(self.WHITE)
        x, y, heading, _, _, _ = self.env.state
        self.draw_boat(x, y, heading)
        pygame.display.flip()
        self.clock.tick(30)

    def close(self):
        pygame.quit()

# %%

if False:  # __name__ == "__main__":
    env = SailboatEnv()
    visualizer = SailboatVisualizer(env)
    model = PPO.load("ppo_sailboat")
    
    num_episodes = 1  # Number of episodes to run
    all_rewards = []  # List to store rewards for each episode
    
    for episode in range(num_episodes):
        print(f"Episode {episode + 1}")
        obs, _ = env.reset()
        episode_rewards = []  # Store rewards for current episode
        
        for step in range(1000):
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    visualizer.close()
                    exit()

            action, _states = model.predict(obs, deterministic=True)
            obs, reward, done, truncated, info = env.step(action)
            episode_rewards.append(reward)
            visualizer.render()

            if done or truncated:
                break
                
        all_rewards.append(sum(episode_rewards))  # Store total episode reward
    
    # Plot the rewards
    import matplotlib.pyplot as plt
    plt.figure(figsize=(10, 5))
    plt.plot(all_rewards)
    plt.title('Rewards per Episode')
    plt.xlabel('Episode')
    plt.ylabel('Total Reward')
    plt.show()
    
    visualizer.close()



# %%
# Example usage with controller
if True:  # __name__ == "__main__":
    env = SailboatEnv(controller=GAMEPAD_CONTROLLER)
    visualizer = SailboatVisualizer(env)
    obs, _ = env.reset()
    
    done = False
    while not done:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                done = True
                
        # Action will be overridden by controller input
        action = np.array([0.0, 0.0])
        obs, reward, done, truncated, info = env.step(action)
        visualizer.render()
        
    visualizer.close()
    env.close()
# %%
