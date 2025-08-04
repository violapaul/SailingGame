import unittest
import sys
import os
import pickle
from .time_utils import time_to_filename, filename_to_time
from datetime import datetime, timezone, timedelta
from .log_helper import LOG
import pandas as pd

"""
This is all meant as a poor mans ROSBAG.  Various parts of the system can log dicts to a TimedLog.
The TimedLog can then be played back.  The type key can be "time_sync" or "data".  The "time_sync"
type is used to synchronize the playback.  The "data" type is used for data.  The "data" type dicts
also have a "tag" key.  The "tag" key is used to identify sending and/or receiver of the data.
"""

class TimedLog():
    """
    A class for logging data.  Messages are dicts and come from various sources.
    Time is represented by adding a time stamp using log_sync.
    When you read back you get a time stamp and a list of messages.
    """
    def __init__(self, initial_time=0):
        LOG.logger.debug(f"Creating new TimedLog with initial_time={initial_time}")
        self.reset(initial_time)
    
    def reset(self, initial_time=0):
        LOG.logger.debug(f"Resetting TimedLog with initial_time={initial_time}")
        self.log_creation_time = datetime.now().timestamp()
        self.log = []
        self.log_sync(initial_time)

    # Recording methods ##############################################################
    def log_message(self, dict_message, tag, type="data"):
        # check that dict_message is a dict and has a type key
        assert isinstance(dict_message, dict), "Message must be a dict"
        dict_message["type"] = type
        dict_message["tag"] = tag
        LOG.logger.debug(f"Logging message with tag={tag}, type={type}")
        self.log.append(dict_message)

    def log_sync(self, time):
        LOG.logger.debug(f"Logging time sync at time={time}")
        # create a serialized timestamp in utc
        self.log.append({"type": "time_sync", "time": time, "tag": None})

    # playback methods ###############################################################
    def initialize_playback(self, target_time=None):
        "Initialize playback either at the first time, or a particular time."
        LOG.logger.info(f"Initializing playback with target_time={target_time}")
        self.offset = 0
        self.rest_log = self.log
        # set to the smallest float
        self.current_time = - sys.float_info.max
        return self.sync_to_time(target_time)
    
    def sync_to_time(self, target_time=None):        
        LOG.logger.info(f"Syncing to time={target_time}, current_time={self.current_time}")
        # keep reading until we get to the first/next time_sync message
        if target_time is not None and target_time < self.current_time:
            LOG.logger.info("Target time is before current time")
            return True
        sync_time = None
        for message in self.log[self.offset:]:
            if message["type"] == "time_sync":
                ts_time = message["time"]
                if target_time is None:
                    sync_time = ts_time
                    break
                elif ts_time >= target_time:
                    sync_time = ts_time
                    break
            self.offset += 1
        if sync_time is not None:
            self.current_time = sync_time
            LOG.logger.info(f"Found sync time={sync_time}")
            self.proces_messages()
            return True
        else:
            LOG.logger.info("No sync time found")
            return False

    def log_time(self):
        return self.current_time

    def proces_messages(self):
        "Process all the messages up to the next time_sync message."
        LOG.logger.info("Processing messages")
        self.current_messages = {}
        for message in self.log[self.offset+1:]:
            # Keep reading until we get to the next time_sync message or the end
            if message["type"] == "time_sync":
                break
            else:
                self.current_messages[message["tag"]] = message
                self.offset += 1
        LOG.logger.info(f"Processed {len(self.current_messages)} messages")

    def read_message(self, tag):
        "Read a message with a particular tag."
        message = self.current_messages.get(tag, None)
        LOG.logger.info(f"Reading message with tag={tag}, found={message is not None}")
        return message
        
    def save(self, directory, reset=True):
        "Save the log to a file."
        times = [message["time"] for message in self.log if message["type"] == "time_sync"]
        time_range = int(round(max(times) - min(times)))
        # create the filename from the time
        filename = f"log_{time_to_filename(datetime.fromtimestamp(self.log_creation_time))}_{time_range:04d}"
        # If files already exist, throw an error
        path = os.path.join(directory, filename)
        LOG.logger.info(f"Saving log to {path}")
        if os.path.exists(path):
            LOG.logger.error(f"File {path} already exists")
            raise ValueError(f"File {path} already exists")
        # store pickle
        with open(path, "wb") as f:
            pickle.dump(self.log, f)
        if reset:
            self.reset()
        return filename
    
    @staticmethod
    def load(directory, filename):
        "Load a log from a file."
        LOG.logger.info(f"Loading log from {os.path.join(directory, filename)}")
        new_log = TimedLog()
        path = os.path.join(directory, filename)
        if not os.path.exists(path):
            LOG.logger.error(f"File {path} does not exist")
            raise ValueError(f"File {path} does not exist")
        with open(path, "rb") as f:
            log = pickle.load(f)
            new_log.log = log
            return new_log

    def to_dataframe(self):
        "Convert the log to a pandas dataframe."
        rows = []
        current_row = {}
        for message in self.log:
            if message["type"] == "time_sync":
                rows.append(current_row)
                current_row = {}
                current_row["time"] = message["time"]
                current_row["timestamp"] = message["timestamp"]
            else:
                tag = message["tag"]
                for key, value in message.items():
                    if key != "tag":
                        current_row[f"{tag}_{key}"] = value
        return pd.DataFrame(rows)


    
class TaggedLog():
    """Wrap a TimedLog to provide a tag for each message."""
    def __init__(self, timed_log, tag):
        self.timed_log = timed_log
        self.tag = tag

    def log_message(self, dict_message):
        self.timed_log.log_message(dict_message, tag=self.tag)

    def read_message(self):
        return self.timed_log.read_message(self.tag)

# TODO
    # save the messages to a file
    # read the messages from a file
    # 


class TestTimedLog(unittest.TestCase):
    def setUp(self):
        self.datalog = TimedLog()

    def test_base(self):
        self.setUp()
        self.datalog.log_message({"value": 42}, tag="test")
        result = self.datalog.initialize_playback()
        self.assertEqual(self.datalog.log_time(), 0)
        message = self.datalog.read_message("test")
        self.assertEqual(message["value"], 42)

    def test_sync_to_new_time(self):
        self.setUp()
        self.datalog.log_sync(10)
        self.datalog.log_message({"value": 42}, tag="test")
        result = self.datalog.initialize_playback(target_time=7)        
        self.assertEqual(self.datalog.log_time(), 10)
        message = self.datalog.read_message("test")
        self.assertEqual(message["value"], 42)

    def test_message_tags(self):
        self.setUp()
        self.datalog.log_message({"value": 1}, tag="test1")
        self.datalog.log_message({"value": 2}, tag="test2")
        self.datalog.log_sync(10)
        self.datalog.log_message({"value": 37}, tag="test3")
        result = self.datalog.initialize_playback()
        self.assertEqual(self.datalog.log_time(), 0)
        message = self.datalog.read_message("test1")
        self.assertEqual(message["value"], 1)
        message = self.datalog.read_message("test2")
        self.assertEqual(message["value"], 2)
        message = self.datalog.read_message("test3")
        self.assertIsNone(message)

    def test_message_tags2(self):
        self.setUp()
        self.datalog.log_message({"value": 1}, tag="test1")
        self.datalog.log_message({"value": 2}, tag="test2")
        self.datalog.log_sync(10)
        self.datalog.log_message({"value": 37}, tag="test3")
        result = self.datalog.initialize_playback()
        self.assertEqual(self.datalog.log_time(), 0)
        is_sync = self.datalog.sync_to_time(7)
        self.assertTrue(is_sync)
        self.assertEqual(self.datalog.log_time(), 10)
        message = self.datalog.read_message("test1")
        self.assertIsNone(message)
        message = self.datalog.read_message("test2")
        self.assertIsNone(message)
        message = self.datalog.read_message("test3")
        self.assertEqual(message["value"], 37)

    def test_message_save_load(self):
        self.setUp()
        self.datalog.log_message({"value": 1}, tag="test1")
        self.datalog.log_message({"value": 2}, tag="test2")
        self.datalog.log_sync(10)
        self.datalog.log_message({"value": 37}, tag="test3")
        dir = "/tmp"
        filename = self.datalog.save(dir)
        path = os.path.join(dir, filename)
        self.assertTrue(os.path.exists(path))
        new_datalog = TimedLog.load(dir, filename)

        result = new_datalog.initialize_playback()
        self.assertEqual(new_datalog.log_time(), 0)
        is_sync = new_datalog.sync_to_time(7)
        self.assertTrue(is_sync)
        self.assertEqual(new_datalog.log_time(), 10)
        message = new_datalog.read_message("test1")
        self.assertIsNone(message)
        message = new_datalog.read_message("test2")
        self.assertIsNone(message)
        message = new_datalog.read_message("test3")
        self.assertEqual(message["value"], 37)        


    def test_read_past_the_end(self):
        self.setUp()
        self.datalog.log_message({"value": 1}, tag="test1")
        self.datalog.log_message({"value": 2}, tag="test2")
        self.datalog.log_sync(10)
        self.datalog.log_message({"value": 37}, tag="test3")
        result = self.datalog.initialize_playback()
        self.assertEqual(self.datalog.log_time(), 0)
        sync_time = self.datalog.sync_to_time(20)
        self.assertFalse(sync_time)


if False:
    tdl = TestTimedLog()
    tdl.setUp()
    tdl.test_base()
    tdl.test_sync_to_new_time()
    tdl.test_message_tags()
    tdl.test_message_tags2()
    tdl.test_message_save_load()
    tdl.test_read_past_the_end()
else:
    if __name__ == '__main__':
        unittest.main()

