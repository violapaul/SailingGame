
# The goal of this file is to create a time query language, which will allow you to express
# meaningful time queries in a simple way.  The goal is to be able to express queries like.
#
# Find times when the boat is moving greater than 3 knots.
# In those times find the times when the boat is on port tack for 30 seconds.
# Followed by times that the boat is on starboard tack for 30 seconds.
# In the transition the boat should change heading by about 90 degrees.
#
# once again the data is in a dataframe, with 10 samples per second.  The dataframe contains:
#

# - awa: apparent wind angle, the angle of the wind blowing at the top the mast (fast but noisy)
# - aws: apparent wind speed, the speed at the mast head (fast and noisy)
# - spd: boat speed **through the water** measured with the paddle wheel speedo in the hull (fast and noisy)
# - hdg: compass heading (on PG this is magnetic northa and not true north, though easily corrected using magnetic variation/declination).
# - cog and sog: course and speed over ground from the GPS (these are relative to true north not magnetic on PG). These can differ from HDG/SPD because of current and leeway.

# ### Computed Quantities
# - tws: true wind speed, the speed of the wind over the ground (computed from the above quantities using the "wind triangle").
# - twd: true wind direction, the angle of the wind blowing over the ground.
# - twa: true wind angle, the angle of the wind over the ground *reported relative the orientation of the boat*.


# we are going to start with the basic predicate.

