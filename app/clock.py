"""Keep the radio/API timestamps in Unix seconds on both RP2 and ESP32."""
import time


def _epoch_offset():
    year = time.gmtime(0)[0]
    if year == 2000:
        return 946684800
    if year == 1970:
        return 0
    raise ValueError("Unsupported system epoch: {}".format(year))


def unix_time():
    return int(time.time()) + _epoch_offset()


def unix_gmtime(timestamp):
    return time.gmtime(int(timestamp) - _epoch_offset())
