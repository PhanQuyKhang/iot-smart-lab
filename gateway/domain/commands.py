"""Transport-independent relay command validation."""
from .fan import number


def valid_command(method, params):
    if not isinstance(params, dict):
        return False
    if method == "setRelay":
        return type(params.get("channel")) is int and 1 <= params["channel"] <= 4 and type(params.get("state")) is bool
    if method != "setSafetyConfig":
        return False
    if type(params.get("revision")) is not int or not 0 <= params["revision"] < 2**32:
        return False
    keys = ("temperature_on", "temperature_off", "humidity_on", "humidity_off")
    if not all(number(params.get(k)) for k in keys):
        return False
    ton, toff, hon, hoff = (params[k] for k in keys)
    return (20 <= ton <= 50 and 10 <= toff <= 49 and ton - toff >= 1 and
            40 <= hon <= 95 and 20 <= hoff <= 94 and hon - hoff >= 2)

