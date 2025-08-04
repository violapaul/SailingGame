
from .dictclass import DictClass
from .utils import is_iterable
from .time_utils import timezone

import matplotlib.pyplot as plt
import matplotlib
import dateutil
# from dateutil import tz
import numpy as np
import pandas as pd

from .log_helper import LOG

def nth_value(series_like, n):
    if isinstance(series_like, pd.Series):
        return series_like.iloc[n]
    elif isinstance(series_like, np.ndarray):
        return series_like[n]

# Datetimes are a bit of mess as you move back and forth between Pandas and Numpy, which
# are generally smooth.
# 
# [Numpy Datetime](https://numpy.org/devdocs/reference/arrays.datetime.html)
#
# *Deprecated since version 1.11.0: NumPy does not store timezone information.*
def is_datetime(series_like):
    "Does this series contain data which might be a datetime?"
    # The column types are weirdly obscure. Check the first value.
    np_datetime = isinstance(nth_value(series_like, 0), np.datetime64)
    pd_datetime = isinstance(nth_value(series_like, 0), pd.Timestamp)
    return np_datetime or pd_datetime


def plot(index, data, legend=None, fignum=None, clf=True, title=None, s=slice(None, None, None), ylim=None, g=None):
    """
    Super quick tool to display multiple plots on a single axis.

    All data is assumed to share a single index (X axis).  All data is the same length.

    INDEX, which can be None, is the common index for all plots.
    DATA is a sequence of multiple Y axis data (e.g. list or numpy array)
         NOTE: data can be string.  If so it is assumed that it is a comma separated list of
         expressions (see example below).
    LEGEND is a list of legend names one for each data
    FIGNUM is the existing figure to use.
    CLF to clear before plotting, or just plot on what is already there
    YLIM to set the Y limits
    S an optional slice to limit the data to display (or reduce the size)

    For example: 

    quick_plot(df.index, (df.one, df.two, df.three), ['one', 'two', 'three'])
    quick_plot(df.index, (df.one, df.two, df.three), "df.one df.two df.three")
    quick_plot(df.index, "df.one, df.two, df.three")  # Spiffy all in one!
    """
    # Setup the figure and axis
    if isinstance(fignum, matplotlib.figure.Figure):
        fig = fignum
    else:
        fig = plt.figure(num=fignum)
    if clf:
        fig.clf()
    # Create a single axis that fills the figure
    ax = fig.add_subplot(111)
    # Do the plotting
    plot = quick_plot_ax(ax, index, data, legend=legend, s=s, g=g)
    # Decorate or adjust
    if ylim is not None:
        ax.set_ylim(*ylim)
    if title is not None:
        fig.suptitle(title, fontsize=14, fontweight='bold')
    fig.tight_layout()
    return plot

# def two_plots(index, data1, data2, legend1=None, legend2=None, fignum=None, clf=True, title=None, s=slice(None, None, None), ylim=None, g=None):
#     ax = fig.add_subplot(211)
#     plot1 = quick_plot_ax(ax, index, data1, legend=legend1, s=s, g=g)
#     ax = fig.add_subplot(212)

def find_nearest(array, value):
    "Find nearest value in array."
    idx = np.searchsorted(array, value, side="left")
    return idx, array[idx]

def to_local_timezone(dt):
    "Convert a datetime to a local datetime."
    HERE = dateutil.tz.tzlocal()
    UTC = dateutil.tz.gettz('UTC')
    gmt = dt.replace(tzinfo=UTC)
    return gmt.astimezone(HERE)

# I found that plotting data against a datetime was very slow.  One solution is to explicitly
# compute the datetime ticks.

def get_ticks(datetimes):
    "Explicitly compute the ticks for an array of datetimes."
    formatter = matplotlib.dates.DateFormatter('%H:%M', tz=timezone())
    # Pick a delta time that yields a reasonable number of ticks.
    for dt in [120, 90, 60, 30, 20, 10, 8, 6, 4, 2, 1]:
        loc = matplotlib.dates.MinuteLocator(byminute=None, interval=dt, tz=timezone())
        tick_values = loc.tick_values(datetimes.iloc[0], datetimes.iloc[-1])
        LOG.logger.debug(f"dt = {dt}, {str(tick_values)}")
        if len(tick_values) > 8:
            break
    tick_datetimes = [to_local_timezone(matplotlib.dates.num2date(v)) for v in tick_values]
    tick_positions = [find_nearest(datetimes, v)[0] for v in tick_datetimes]
    tick_labels = [formatter.format_data(v) for v in tick_values]
    return tick_positions, tick_labels

def quick_plot_ax(ax, index, data, legend=None, s=slice(None, None, None), g=None):
    "Helper function.  See quick_plot for documentation of arguments."
    if isinstance(data, str):
        expressions = data.split(',')
        data = []
        for d in expressions:
            LOG.logger.debug(f"Evaluating expression {d}")
            data.append(eval(d, g))
        if legend is None:
            legend = expressions
    np_data = [np.asarray(d) for d in data]
    x = range(len(np_data[0][s]))
    
    def draw():
        if index is None:
            x = range(len(np_data[0][s]))
        else:
            x = index[s]
        if is_datetime(index):
            # If a datetime this can be slow.  Use a range instead, which is fast, and explicitly
            # compute the ticks.
            x = range(len(np_data[0][s]))
            tick_positions, tick_labels = get_ticks(index[s])
            ax.set_xticks(tick_positions) 
            ax.set_xticklabels(tick_labels)
        for d in np_data:
            ax.plot(x, d[s])
        if isinstance(legend, str):
            # When the loc is 'best' then it is very slow!
            ax.legend(legend.split(','), loc='upper right')
        elif is_iterable(legend):
            ax.legend(legend, loc='upper right')
        ax.grid(True)

    def update_func(begin, end):
        nonlocal s
        s = slice(begin, end)
        ax.clear()
        draw()

    def trim_func(*args):
        pass

    draw()

    return DictClass(trim_func=trim_func, update_func=update_func)


def qpa(*pargs, **dargs):
    """
    Stands for quick plot on an axis.
    """
    # Just packs up the args.  Makes things look a bit nicer.
    return (pargs, dargs)

def multi_plot(*plots):
    """
    Plot multiple plots/axes on a single figure.
    This is used something like this:
    multi_plot(
        qpa(index, (foo, bar))
        qpa(index, (a, b, c))
        qpa(index, (e, f, g)
    )
    The results is a set of three plots on three axes sharing the same x.
    """
    count = len(plots)
    # create figure and axes for each plot
    fig, axes = plt.subplots(count, 1, sharex=True, figsize=(10, 10), squeeze=False)
    for i, plot in enumerate(plots):
        quick_plot_ax(axes[i][0], *plot[0], **plot[1])
    return fig, axes