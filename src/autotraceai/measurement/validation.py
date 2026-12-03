# this file belongs to time stamp validation if timestamps are duplicate, monotonic, nonmonotonic, uniform-nonuniform, any missing values, jitters etc.

import math
from numbers import Real
from typing import Sequence

# Sequence allows our function to accept different ordered collections, including lists and tuples.
def validate_timestamps(
    timestamps: Sequence[float]
) -> None:

    for index, timestamp in enumerate(timestamps):

        if (
            not isinstance(timestamp, Real)
            or isinstance(timestamp, bool)
        ):
            raise ValueError(
                f"Non-numeric timestamp at index {index}: "
                f"{timestamp}"
            )

        if not math.isfinite(timestamp):
            raise ValueError(
                f"Non-finite timestamp at index {index}: "
                f"{timestamp}"
            )

        if index > 0:
            previous_timestamp = timestamps[index - 1]

            if timestamp == previous_timestamp:
                raise ValueError(
                    f"Duplicate timestamp at index {index}: "
                    f"{timestamp}"
                )

            if timestamp < previous_timestamp:
                raise ValueError(
                    f"Non-monotonic timestamp at index {index}: "
                    f"{timestamp} follows {previous_timestamp}"
                )
