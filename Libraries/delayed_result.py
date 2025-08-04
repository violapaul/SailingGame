

from collections import deque
from typing import Optional, Tuple

class DelayedResult:
    """Consumes a stream of inputs with timestamps, and returns the most recent result that's at least K seconds old."""
    def __init__(self, k: int):
        self.delay = k
        self.buffer = deque()

    def clean(self, timestamp: int) -> None:
        # Remove inputs older than K seconds, but keep at least 1.  
        # Therefore the fist result 
        while len(self.buffer) > 1 and self.buffer[0][0] < timestamp - self.delay:
            self.buffer.popleft()

    def add_result(self, timestamp: int, input: any) -> None:
        # Add the new input
        self.buffer.append((timestamp, input))
        self.clean(timestamp)

    def get_recent_result(self, timestamp: int) -> Optional[any]:
        # If there's no result old enough, return None
        self.clean(timestamp)

        # Otherwise, return the most recent result that's at least K seconds old
        return self.buffer[0][0]
