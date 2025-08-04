
import numpy as np
import math

# ANGLE HACKING #######################################################################

# Angles need special treatment, beyond what is needed for general signals.

def sign_angle(angles, degrees=True):
    "Convert to signed angles around zero, rather than compass."
    angles = np.asarray(angles)
    if degrees:
        return np.mod((angles + 180), 360) - 180
    else:
        return np.mod((angles + math.pi), 2 * math.pi) - math.pi


def compass_angle(angles, degrees=True):
    "Convert a signed angle (like AWA) to a compass style angle."
    angles = np.asarray(angles)
    if degrees:
        return np.mod(angles, 360)
    else:
        return np.mod(angles, 2 * math.pi)


def rad(angle_in_degrees):
    "Convert angle to radians."
    return np.radians(angle_in_degrees)


def deg(angle_in_radians):
    "Convert angle to degrees."
    return np.degrees(angle_in_radians)


def angle_diff_d(deg1, deg2):
    "Compute the difference in degrees between arguments, handing values greater than 360 correctly."
    delta = deg1 - deg2
    return np.mod((delta + 180), 360) - 180


def unwrap_d(angular_signal_d):
    """
    Angular signals, vary in time and sometimes cross the *wrap around* boundary,
    introducing a discontinuity which is an artifact.  Unwrapping removes these
    discontinuities by adding or subtracting 360.  Note, this can lead to large 'windup'
    where the values of angles continue to increase/decrease.  This is not uncommon in
    races with port roundings (or starboard).
    """
    return np.degrees(np.unwrap(np.radians(angular_signal_d)))


def match_wrap(reference, signal):
    "Given a reference angular signal, add or subtract 2PI to signal in order to match the wrap."
    # Compute difference mod 2PI
    delta = np.fmod(signal - reference, 2 * math.pi)
    # Pick the smaller abs angle
    delta[delta > math.pi] = delta[delta > math.pi] - 2 * math.pi
    delta[delta < -math.pi] = delta[delta < -math.pi] + 2 * math.pi
    # Add it back, which essentially re-wraps the result
    return reference + delta


def match_wrap_d(reference, signal):
    res = match_wrap(np.radians(reference), np.radians(signal))
    return np.degrees(res)


def north_d(degrees):
    "By convention, NORTH is at zero degrees."
    return np.cos(np.radians(degrees))

def east_d(degrees):
    "By convention, EAST is at 90 degrees."
    return np.sin(np.radians(degrees))


def cos_d(degrees):
    "Compute the COSINE of an angle in degrees."
    return np.cos(np.radians(degrees))

def sin_d(degrees):
    "Compute the SINE of an angle in degrees."
    return np.sin(np.radians(degrees))
