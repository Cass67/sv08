# Widen Klipper's host->MCU scheduling margins so a short host stall does not
# starve the MCU ("Timer too close"). See ../timing_margin_README.md
import logging
import toolhead
from . import motion_queuing


class TimingMargin:
    def __init__(self, config):
        start = config.getfloat("buffer_time_start", 0.5, minval=0.25, maxval=1.0)
        low = config.getfloat("bgflush_low_time", 0.4, minval=0.2, maxval=1.0)
        high = config.getfloat("bgflush_high_time", 0.8, above=low, maxval=2.0)
        toolhead.BUFFER_TIME_START = start
        motion_queuing.BGFLUSH_LOW_TIME = low
        motion_queuing.BGFLUSH_HIGH_TIME = high
        self.status = {"buffer_time_start": start, "bgflush_low_time": low,
                       "bgflush_high_time": high}
        logging.info("timing_margin: %s", self.status)

    def get_status(self, eventtime):
        return self.status


def load_config(config):
    return TimingMargin(config)
