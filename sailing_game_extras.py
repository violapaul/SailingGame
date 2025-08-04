
#!/usr/bin/env python3
"""
Sailing Game Extras - Helper Functions and Utilities

Additional utilities and helper functions for the sailing game.
Includes data logging, replay functionality, and testing utilities.

Features:
- Data logging and replay system
- Boat visualization with sails
- Race scenario creation
- Testing utilities for game components
- Log file management and playback

Classes:
- DataLog: Logging and replay system
- TestDataLog: Unit testing for logging

Functions:
- new_race(): Create race scenarios with boats and players
- Various visualization and testing utilities

Usage:
    # Create a new race scenario
    race = new_race(current_time)
    
    # Initialize data logging
    log = DataLog()
    log.log_message({"type": "boat_position", "data": {...}})
    
    # Replay logged data
    saved_log.initialize_playback()
    saved_log.sync_to_time(10.5)  # Jump to 10.5 seconds

Dependencies:
- pygame: Graphics and visualization
- matplotlib: Plotting and visualization
- numpy: Numerical operations

Author: [Your Name]
License: [Your License]
"""

# %%
## Display boat with sails.

# Display the boat outline, with the sails.  Note, the sails sit in the outline of the boat, which supports
# collision testing.  

plt.plot(np.array(MAIN)[:, 0], np.array(MAIN)[:, 1])
plt.plot(np.array(JIB)[:, 0], np.array(JIB)[:, 1])
plt.plot(np.array(BOAT_OUTLINE_PIXELS)[:, 0], np.array(BOAT_OUTLINE_PIXELS)[:, 1])
# ensure equal aspect ratio
plt.gca().set_aspect('equal', adjustable='box')


# %%
# show all the files in a directory
os.listdir("/Users/viola/BigData/GameLogs")



# %%

new_log = TimedLog.load
new_log.load( 'log_20230620_160058-7_0006')


# %%
new_log.log_creation_time

# %%
saved_log.initialize_playback()

saved_log.sync_to_time(0)

# %% [markdown]
# # Logged Game Playback

# %%
# start_line = dict(position=(5, 7.5), length=5, direction=0, color=BLACK)


start_line = StartLine((5, 7.5), 5, 5, BLACK)
finish_line = StartLine((7.0, 7.5), 16, direction=0, color=RED)

boat_positions = [[45, [1, 3]], [-45, [1, 12]]]
colors = [BLUE, YELLOW]

saved_log.initialize_playback()

def new_race(current_time):
    # Create the boats and players, gamepad driven for now.
    players = []
    for color, pad, (dir, position), id in zip(colors, GAME_PADS, boat_positions, it.count()):
        # convert id to string for tag, zero pad to 3 digits
        tag = f"boat{id:02d}"
        boat = RecordedBoat(bl2ned(position), dir, log=saved_log, tag=tag, polars=polar_spline, color=color) 
        player = Player(boat, start_line, finish_line)
        players.append(player)
    return BoatRace(start_line, finish_line, players, current_time, 60)

sp = ScreenPrinter()
wind = (10, 0)

frame_count = 0

start_time = time.time()
current_time = time.time() - start_time
race = new_race(current_time)

GAME_LOG = TimedLog()

# Game loop
done = False
# if True:
while not done:
    # Let's use real-time, but it could be fake.
    current_time = time.time() - start_time
    GAME_LOG.log_sync(current_time)
    saved_log.sync_to_time(current_time)
    sp.reset()
    SCREEN.fill(WHITE)

    for pad in GAME_PADS:
        if pad.start_pressed():
            race = new_race(current_time)
    
    for player in race.players:
        if player.start_state == Player.FINISHED:
            race = new_race(current_time)

    for event in pygame.event.get():
        if event.type == pygame.MOUSEBUTTONDOWN:
            done = True

    race.draw_and_update(SCREEN, wind, current_time)
    race.pair.test()

    rights = NO_RULE
    sp.print(f"Time: {race.time_left(current_time)}")
    sp.print(f"FPS: {clock.get_fps():.1f}")
    sp.print(f"Blue: turns: {race.p1.num_turns}, start: {race.p1.start_state}")
    sp.print(f"Yellow: turns: {race.p2.num_turns}, start: {race.p2.start_state}")
    for k, v in race.pair.rules.items():
        if v != NO_RULE:
            rights = v
            if v == BOAT1_KEEP_CLEAR:
                sp.print(f"Blue keep clear!, {k}")
            if v == BOAT2_KEEP_CLEAR:
                sp.print(f"Yellow keep clear!, {k}")
    if race.pair.collide == True:
        sp.print("COLLISION!")
        if rights == BOAT1_KEEP_CLEAR:
            race.p1.penalty(2)
        if rights == BOAT2_KEEP_CLEAR:
            race.p2.penalty(2)
        done = False
    else:
        sp.print("")
        sp.print(f"Blue {race.p1.on_tack} Yellow {race.p2.on_tack}")
        if race.pair.interaction is not None:
            for k, v in race.pair.interaction.items():
                if v == True: 
                    sp.print(f"{k}: {v}")

    for player in race.players:
        sp.print(f"{start_line.test(player.boat)}")

    # Update the screen
    pygame.display.flip()

    clock.tick(GAME_FPS)
    frame_count += 1


# %%
import pandas as pd

if True:
    log = GAME_LOG.log
    rows = []
    current_row = {}
    for message in log:
        if message["type"] == "time_sync":
            rows.append(current_row)
            current_row = {}
            current_row["time"] = message["time"]
        else:
            tag = message["tag"]
            for key, value in message.items():
                if key != "tag":
                    current_row[f"{tag}_{key}"] = value
    df = pd.DataFrame(rows)
df

# %%
plt.figure()
# plt.plot(df.iloc[50:]["timestamp"])
plt.plot(df["time"], df["boat00_speed"])
plt.plot(df["time"], df["boat01_speed"])
plt.plot(df["time"], df["boat01_delta_angle"])

# %% [markdown]
# # Logging
# 
# I would like to be able to play back a game to see if some change the game I made fixes a bug or issue.
# 
# The log should record the controller inputs, but it should follow the boat trajectory (actual position) by 
# default.  This will ensure the relationships to the line/boats are the same.
# 
# This essentialy means that we override the new state that is returned by drive()
# 
# There are several levels that the logs can live at.  Boat? Player? Game?  Or all?
# 
# - Boat only.  This would allow us to replay a game.  In fact you could play 1 boat against a recording.
# - Boat/Player/Game.  One advantage of this is you could run some unit tests I suppose.  Checking that 
#   the rules/collisions are done right.
# 
# ## Challenges
# 
# - We can log the data from the boat, but the current code makes it hard to drive the simulator from these
#   logs.
# 
# - What about time?  The game currently runs its own clock (one tick per loop), but the boat logs have their own time.
#   I don't think it is possible to drop one, but it seems sort of risky to just step one ahead.
#   - Once you move to log playback, the time should come from the log.
#   - We could add a log call, .time_sync(time).  This would add a message 
# 
# 
# ## Reference Points
# 
# - ROS.  This is message passing.  Log the messages.
#     - To do this we would need to rewrite everything with message passing.
#     - Note, I don't want to rerun everything, just the boat positions.
# 
# http://wiki.ros.org/ROS/Tutorials/Recording%20and%20playing%20back%20data
# 

# %%


# %%
class DataLog():
    def __init__(self):
        self.log = []

    def log_message(self, dict_message):
        # check that dict_message is a dict and has a type key
        assert isinstance(dict_message, dict), "Message must be a dict"
        assert "type" in dict_message, "Message must have a type key"
        self.log_message.append(dict_message)

    def time_sync(self, time):
        self.log_message(dict(type="time_sync", time=time))

    def initialize_playback(self, target_time=None):
        self.offset = 0
        for message in self.log:
            self.offset += 1
            if message["type"] == "time_sync":
                sync_time = message["time"]
                if target_time is None:
                    return sync_time
                elif sync_time >= target_time:
                    return sync_time
                
    def read_messages(self):
        new_offset = self.offset
        sync_message = self.log[self.offset]
        assert sync_message["type"] == "time_sync", "First message must be time_sync"
        current_time = sync_message["time"]
        for message in self.log[self.offset:]:
            # Keep reading until we get to the next time_sync message
            if message["type"] == "time_sync":
                self.offset = new_offset+1
                return current_time, self.log[self.offset:new_offset]
            else:
                new_offset += 1
        return self.current_time, self.log[self.offset:new_offset]

import unittest

class TestDataLog(unittest.TestCase):
    def setUp(self):
        self.datalog = DataLog()

    def test_log_message(self):
        self.setUp()
        message = {"type": "data", "value": 42}
        self.datalog.log_message(message)
        self.assertEqual(self.datalog.log, [message])

    def test_time_sync(self):
        self.setUp()
        self.datalog.time_sync(10)
        self.assertEqual(self.datalog.log, [{"type": "time_sync", "time": 10}])

    def test_initialize_playback_without_target_time(self):
        self.setUp()
        self.datalog.log = [
            {"type": "time_sync", "time": 5},
            {"type": "data", "value": 42},
            {"type": "time_sync", "time": 10},
            {"type": "data", "value": 37}
        ]
        result = self.datalog.initialize_playback()
        self.assertEqual(result, 5)

    def test_initialize_playback_with_target_time(self):
        self.setUp()
        self.datalog.log = [
            {"type": "time_sync", "time": 5},
            {"type": "data", "value": 42},
            {"type": "time_sync", "time": 10},
            {"type": "data", "value": 37}
        ]
        result = self.datalog.initialize_playback(target_time=7)
        self.assertEqual(result, 5)

    def test_read_messages(self):
        self.setUp()
        self.datalog.log = [
            {"type": "time_sync", "time": 5},
            {"type": "data", "value": 42},
            {"type": "time_sync", "time": 10},
            {"type": "data", "value": 37},
            {"type": "data", "value": 18},
            {"type": "time_sync", "time": 15}
        ]
        current_time, messages = self.datalog.read_messages()
        self.assertEqual(current_time, 5)
        self.assertEqual(messages, [{"type": "data", "value": 42}])

tdl = TestDataLog()
tdl.setUp()
tdl.test_log_message()
tdl.test_time_sync()
tdl.test_initialize_playback_without_target_time()
tdl.test_initialize_playback_with_target_time()
tdl.test_read_messages()


# %% [markdown]
# # Quit Game

# %%
import sys

pygame.display.quit()
pygame.quit()
exit()

# %%
xx = np.linspace(-1, 1, 100)
yy = np.power(np.abs(xx), 3) * np.sign(xx)

plt.plot(xx, yy)


# %%


# %%
math.log(2) / math.log(60 * 3)

# %% [markdown]
# # Thoughts on boat speed
# 
# ## Simple exponential decay
# 
# A quick way to determine how the boat speeds up over time
# My experience is that it takes 10 seconds to get from 3 kts to 6 kts
# so that is a factor of 2 (our sim runs at 60 Hz).
# if math.pow(xx, 60 * 10) == 2 then xx is
# 
# `math.pow(2, 1/(60*10))`
# 
# ## Hull speed
# 
# The real speed curve is more related to reaching the hull speed, which becomes harder as we go faster.
# if the force on the boat is basically constant, then acceleration is constant, and speed would be unlimited
# but the resistance of the water increases with speed, so the acceleration decreases
# 
# There are different ways to calculate the power required for a boat to move through water 
# at a certain speed. One of them is based on **Crouch's formula**², which uses a coefficient called the **hull factor** that depends on the type and shape of the boat. The formula is:
# 
# $$Power = \left(\frac{Speed}{Hull Factor}\right)^2 \times Weight$$
# 
# where Power is in horsepower, Speed is in miles per hour, Hull Factor is a dimensionless number, and Weight is in pounds.
# 
# 
# Source: Conversation with Bing, 5/11/2023
# (1) Crouch's Calculator - ContinuousWave. https://continuouswave.com/calculators/crouchCalc.php.
# (2) Boat Speed Calculator. https://www.boatsafe.com/boat-speed-calculator/.
# (3) Calculate your boat top speed with this formula – TheBoatDB. https://blog.theboatdb.com/calculate-boat-top-speed-with-this-formula.
# 

# %% [markdown]
# ## J105 hull factor
# 
# A J105 takes about 10 horsepower to go 6.5 kts (the engine is 15 hp, but there are engine and prop inefficiencies)

# %%
# conversion from kts to miles per hour
kts_to_miles_per_hour = 1.15078

# if 15 = math.pow(6.5 * kts_to_miles_per_hour / hull_factor, 2) * 7750
# then hull_factor is
hull_factor = 6.5 * kts_to_miles_per_hour / math.sqrt(10 / 7750)

math.pow(6.5 * kts_to_miles_per_hour / hull_factor, 2) * 7750



# %%
hull_factor

# %%
tt = time.time()

# %%
time.time() - tt

# %% [markdown]
# # Done

# %%
from datetime import datetime
str(datetime.now().astimezone())



# %%
datetime.now().astimezone().timestamp() - datetime.now().timestamp()


# %%
for i, j in zip(range(10), it.count()):
    print(i, j)

# %%



below