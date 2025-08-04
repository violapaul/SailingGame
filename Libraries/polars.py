
import math
import json
import csv
import re
import importlib
import ast
from xml.dom import minidom

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
from scipy.interpolate import InterpolatedUnivariateSpline

from Libraries.dictclass import DictClass


# %%
# Reads and write timezero polar files.  These are XML files with a specific structure.

# <?xml version="1.0" encoding="ISO-8859-1" standalone="yes"?>
# <Polar xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
# Swan 46CB
# 	<PolarCurve>
# 		<PolarCurveIndex value ="6"/>
# 		<PolarItem>
# 			<Angle value ="52"/>
# 			<Value value ="5.1"/>
# 		</PolarItem>
# 		<PolarItem>
# 			<Angle value ="60"/>
# 			<Value value ="5.6"/>
# 		</PolarItem>
# ...
# 		</PolarItem>
# 	</PolarCurve>
# </Polar> 

def to_curves(dfBoat):
    "Converts a polar dataframe to a list of polar curves.  Helper for create_timezero_file."
    polars = []
    for spd in dfBoat.tws.unique():
        df = dfBoat[dfBoat.tws == spd]
        df = df.sort_values(by='twa')
        angles = [str(round(a)) for a in df.twa.tolist()]
        values = df.btv.tolist()
        polars.append(dict(speed=str(round(spd)), angles=angles, values=values))
    return polars

def create_timezero_file(filename, boatname, df):
    "Creates a polar file in the TimeZero format."

    polar_curves = to_curves(df)

    # create a new XML document object
    doc = minidom.Document()

    # create the root element Polar
    root = doc.createElement("Polar")
    root.setAttribute("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance")

    # put the boat name in the text of the root element
    boat_name = doc.createTextNode(boatname)
    # append BoatName and PolarCurve to the root element 
    root.appendChild(boat_name)
    

    for curve in polar_curves:
        # create another child element PolarCurve
        polar_curve = doc.createElement("PolarCurve")

        # create a subchild element PolarCurveIndex
        polar_curve_index = doc.createElement("PolarCurveIndex")
        polar_curve_index.setAttribute("value", str(curve['speed']))

        # append PolarCurveIndex to PolarCurve
        polar_curve.appendChild(polar_curve_index)

        # create a list of angles and values for polar items
        angles = curve['angles']
        values = curve['values']

        # for each pair of angle and value, create a subchild element PolarItem 
        for angle, value in zip(angles, values):
            # create a new polar item element 
            polar_item = doc.createElement("PolarItem")
            
            # create two subsubchild elements Angle and Value 
            angle_element = doc.createElement("Angle")
            value_element = doc.createElement("Value")
            
            # set their attributes value accordingly 
            angle_element.setAttribute("value", str(angle))
            value_element.setAttribute("value", str(value))
            
            # append Angle and Value to PolarItem 
            polar_item.appendChild(angle_element)
            polar_item.appendChild(value_element)
            
            # append PolarItem to PolarCurve 
            polar_curve.appendChild(polar_item)

        root.appendChild(polar_curve)

    # append the root element to the document object 
    doc.appendChild(root)

    # write the document object to a file with an XML declaration 
    with open(filename, "w") as f:
        f.write(doc.toprettyxml(indent=" ", encoding="ISO-8859-1").decode())

# read a polar file in the TimeZero format
def read_timezero_file(filename):
    "Reads a polar file in the TimeZero format."

    # parse the XML file 
    doc = minidom.parse(filename)

    # get the root element 
    root = doc.documentElement

    # get the boat name as the text of teh first child of the root element
    boat_name = root.firstChild.data

    # boat_name = root.getElementsByTagName("BoatName")[0].firstChild.data
    # create a list of polar curves 
    entries = []

    # get the polar curve 
    polar_curves = root.getElementsByTagName("PolarCurve")

    for polar_curve in polar_curves:

        # get the polar curve index
        polar_curve_index = polar_curve.getElementsByTagName("PolarCurveIndex")[0]

        speed = float(polar_curve_index.getAttribute("value"))

        # get the polar items 
        polar_items = polar_curve.getElementsByTagName("PolarItem")

        # for each polar item, get the angle and the value 
        for polar_item in polar_items:
            # get the angle 
            angle = float(polar_item.getElementsByTagName("Angle")[0].getAttribute("value"))

            # get the value 
            value = float(polar_item.getElementsByTagName("Value")[0].getAttribute("value"))

            # append the angle and the value to the lists 
            entries.append(dict(tws=speed, twa=angle, btv=value))

    # return the boat name and the list of polar curves 
    return boat_name, pd.DataFrame(entries)


# %%
# Read the ORC polar data that was uploaded to github https://jieter.github.io/orc-data/site/#extremes

def read_orc_file(filename):
    "A full dump of ORC data is available from github. Reads a weird json like file."
    with open(filename) as f:
        s = f.read()
        return ast.literal_eval(s)



# %%
# scan over a list of dicts to find those whose 'sailnumber' contains the work 'swan'

def orc_find_by_type(type, data):
    "Finds ORC records by boat type."
    # creates a python regular expression object from the string type
    regex = re.compile(type, re.IGNORECASE)
    res = []
    for d in data:
        boat = d.get('boat', None)
        if boat:
            boat_type = boat.get('type', None)
            if boat_type:
                if regex.search(boat_type):
                    # if the boat type matches, append the dict to the list of results
                    res.append(d)
    return res

def orc_boat_type_year(entry):
    "Returns the boat type and year as a string."
    sailnumber = entry.get('sailnumber', None)
    boat = entry.get('boat', None)
    if boat:
        boat_type = boat.get('type', None)
        year = boat.get('year', None)
        return f"{sailnumber} {boat_type} {year}"
    else:
        return f"{sailnumber} {None} {None}"



# {'angles': (52, 60, 75, 90, 110, 120, 135, 150),
#  'speeds': (6, 8, 10, 12, 14, 16, 20),
#  52: [5.38, 6.42, 7.25, 7.66, 7.86, 7.98, 8.12],
#  60: [5.76, 6.84, 7.57, 7.91, 8.1, 8.23, 8.36],
#  75: [6.15, 7.24, 7.81, 8.11, 8.33, 8.51, 8.71],
#  90: [6.17, 7.24, 7.81, 8.13, 8.37, 8.6, 9.01],
#  110: [5.59, 6.82, 7.72, 8.16, 8.48, 8.77, 9.31],
#  120: [5.46, 6.66, 7.61, 8.1, 8.45, 8.78, 9.41],
#  135: [4.94, 6.11, 7.14, 7.81, 8.21, 8.55, 9.27],
#  150: [4.17, 5.31, 6.29, 7.2, 7.8, 8.18, 8.82],
#  'beat_angle': [44.2, 42.4, 42.4, 41.8, 39.3, 38.2, 37.3],
#  'beat_vmg': [3.48, 4.22, 4.79, 5.21, 5.49, 5.71, 5.88],
#  'run_angle': [144.8, 149.6, 150.2, 152.5, 159.2, 171.8, 179],
#  'run_vmg': [3.61, 4.59, 5.45, 6.25, 6.92, 7.49, 8.25]}

# given the vpp dict above, create a list of dicts with the keys 'tws', 'twa', and 'btv'


# given the vpp dict above, create a list of dicts with the keys 'tws', 'twa', and 'btv'
def convert_vpp_to_entries(vpp):
    "Converts a vpp dict to a list of dicts with the keys 'tws', 'twa', and 'btv'."
    res = []
    angles = vpp['angles']
    speeds = vpp['speeds']
    for twa in angles:
        boat_speeds = vpp[twa]
        for tws, btv in zip(speeds, boat_speeds):
            # vmg is the speed in the direction of the wind, vmg = btv * cos(twa)
            vmg = btv * math.cos(math.radians(twa))
            res.append(dict(tws=tws, twa=twa, btv=btv, vmg=vmg))
    if 'beat_vmg' in vpp:
        for tws, twa, vmg in zip(speeds, vpp['beat_angle'], vpp['beat_vmg']):
            # These are special, in that they do not show btv. We can calculate it from vmg and twa.
            btv = vmg / math.cos(math.radians(twa))
            res.append(dict(tws=tws, twa=twa, btv=btv, vmg=vmg, type='beat'))
    if 'run_vmg' in vpp:
        for tws, twa, vmg in zip(speeds, vpp['run_angle'], vpp['run_vmg']):
            # These are special, in that they do not show btv. We can calculate it from vmg and twa.
            btv = -vmg / math.cos(math.radians(twa))
            res.append(dict(tws=tws, twa=twa, btv=btv, vmg=-vmg, type='run'))
    df = pd.DataFrame(res)
    return df.sort_values(by=['tws', 'twa'])




# %%
# Here is taika's polars from the cert file in format simpilar to VPP
# angles, 52, 60, 75, 90, 110, 120, 135, 150
# speeds,6,8,10,12,14,16,20
# beat_angles,43.0,40.8,40.6,40.5,39.0,38.4,37.9
# beat_vmg,3.36,4.10,4.67,5.16,5.51,5.67,5.81
# 52,5.15,6.11,6.93,7.49,7.78,7.95,8.08
# 60,5.43,6.41,7.22,7.69,7.95,8.13,8.31
# 75,5.63,6.64,7.42,7.84,8.11,8.31,8.65
# 90,5.71,6.90,7.72,8.11,8.29,8.43,8.82
# 110,5.79,7.06,7.86,8.27,8.61,8.93,9.31
# 120,5.64,6.87,7.75,8.21,8.59,8.97,9.62
# 135,5.11,6.29,7.33,7.94,8.33,8.70,9.47
# 150,4.32,5.43,6.41,7.32,7.89,8.26,8.95
# run_vmg,3.74,4.70,5.55,6.36,7.01,7.58,8.34
# run_angles,144.2,147.8,148.0,152.9,160.4,172.7,179.0


def read_cert_file(filename):
    # read a csv file with the format of the cert file using csv module
    res = {}
    with open(filename, 'r') as f:
        reader = csv.reader(f)
        for row in reader:
            key = row[0]
            if key.isdigit():
                # if the first element is an int, then it is a speed
                speed = int(key)
                res[speed] = [float(x) for x in row[1:]]
            else:
                # otherwise it is a key
                if key == 'speeds':
                    res[key] = [int(x) for x in row[1:]]
                else:
                    res[key] = [float(x) for x in row[1:]]            
    return res



# %%
# This is a pol tab separated file format.  Quite simple.  

# These came from seapilot

# TWA	6	8	10	12	14	16	20
# 52	5.4	6.5	7.2	7.5	7.7	7.8	7.9
# 60	5.7	6.9	7.5	7.8	7.9	8.1	8.2
# 75	6.1	7.2	7.7	8.0	8.2	8.4	8.6
# 90	6.3	7.4	7.9	8.2	8.4	8.5	8.9
# 110	6.2	7.3	7.9	8.3	8.6	8.8	9.2
# 120	5.8	7.1	7.7	8.2	8.5	8.9	9.4
# 135	5.0	6.3	7.3	7.8	8.2	8.6	9.3
# 150	4.2	5.3	6.3	7.2	7.7	8.1	8.8


# read a tsv into pandas dataframe
def read_tsv(filename):
    df = pd.read_csv(filename, sep='\t', header=0)
    return df

def col_rename(df, old, new):
    # determine if the columns contains the old name if so rename it
    cols = set(df.columns)
    if old in cols:
        df.rename(columns={old: new}, inplace=True)

def pol_to_polars(df):
    """
    Convert the raw pol file df into a polar df.  Returns a df with a row for each TWS/TWA pair. 
    """
    cols = df.columns
    # col_rename(df, 'TWA', 'TWA')
    col_rename(df, 'TWA\TWS', 'TWA')
    entries = []
    for index, row in df.iterrows():
        base_entry = dict(twa = row.TWA)
        for col in df.columns:
            # check that col name is a float
            try:
                entry = base_entry.copy()
                if col != 'TWA':
                    entry['tws'] = float(col)
                    entry['btv'] = float(row[col])
                    entries.append(entry)
            except:
                pass
    df = pd.DataFrame(entries)
    new_df = df["tws, twa, btv".split(", ")]
    new_df.sort_values(by=['tws', 'twa'], inplace=True)
    return new_df

def read_pol_file(filename):
    df = read_tsv(filename)
    return pol_to_polars(df)

# %%
# read expedition file.  Starts with a comment "!Expedition polar", and then each line is a TWS and a set of TWA, BTV pairs.

# These came from seapilot

def read_expedition_file(filename):
    entries = []
    with open(filename) as f:
        lines = f.readlines()
        for line in lines:
            if line[0] == '!':
                pass
            else:
                parts = line.split('\t')
                tws = float(parts[0])
                for i in range(1, len(parts), 2):
                    twa = float(parts[i])
                    btv = float(parts[i+1])
                    entry = dict(tws = tws, twa = twa, btv = btv)
                    entries.append(entry)
    df = pd.DataFrame(entries)
    df.sort_values(by=['tws', 'twa'], inplace=True)
    return df


def augment_polar_entries(entries, add_zero_wind=False):
    """
    Add additional synthetic entries based on some simple physics assumptions.  This
    ensures that various extrapolations are meaningful.  Note, some of the entries are 
    left as NaN.  These will be filled in using interpolation (see below).
    """
    new_rows = []

    # Add some imaginary speeds
    true_wind_speeds = [0, 2, 4] + list(entries.tws.unique())
    # Make sure you cannot sail upwind
    for tws in true_wind_speeds:
        new_rows.extend([dict(tws=tws, twa=0, btv=0)])

    if add_zero_wind:
        # You can't move if there is no wind
        for twa in entries.twa.unique():
            new_rows.append(dict(tws=0, twa=twa, btv=0))

    entries = entries.append(new_rows, ignore_index=True)

    entries.sort_values(by=['tws', 'twa'], inplace=True)
    entries.drop_duplicates(subset=['tws', 'twa'], inplace=True)
    return entries


# %%

def polars_spline_fit(tws_orc):
    "Fit a spline to the twa and btv properties of the orc subtable (for a given TWS)."
    angles = np.radians(np.array(tws_orc.twa))
    speeds = np.array(tws_orc.btv)

    return InterpolatedUnivariateSpline(angles, speeds)



# %%

def full_twa_polars(df_polars, smooth=1000, function='quintic', epsilon=None):
    """
    Compute the full polar table from the subset of data that is available in the VPP/ORC
    file.  The key is that the output is a *square* table with columns of TWS and rows for
    TWA.  The input is sparse and does not include all the values needed.  Will use
    splines to interpolate.
    """

    defined = df_polars[df_polars.btv.notna()]
    undefined = df_polars[df_polars.btv.isna()]
    # After a bit of struggle settled on thin_plate.  Both smooth and interpolating.
    # Note, we could have done this is in radians or in angles (or anything else).
    polars_spline = scipy.interpolate.Rbf(defined.tws, defined.twa, defined.btv,
                                         smooth=smooth, function=function, epsilon=epsilon)

    prediction_error = polars_spline(df_polars.tws, df_polars.twa) - df_polars.btv
    print("Max abs prediction errors is {0}.".format(prediction_error.abs().max()))

    # We are trying to fill in the full table of TWS/TWA values.  The problem is that in some cases 
    # we have entries we know we are missing. And in others they are not even no the list.

    # First form the pivot, and then determine which values are missing
    # (pivot essentially squares a sparse matrix leaving all undefined entries as NaN).
    pp = df_polars.pivot(index='twa', columns='tws', values='btv')
    pp['twa'] = pp.index
    # Then convert back to the sparse list (which is not really sparse).
    full = pp.melt(id_vars=['twa'])  # melt is the opposite of pivot

    full['predicted_spd'] = polars_spline(full.tws, full.twa).clip(min=0)
    polars_table = full.pivot(index='twa', columns='tws', values='predicted_spd')
    prediction_error = (polars_table - pp).abs().sum().sum()
    print("Sum of abs prediction errors is {0}.".format(prediction_error))

    full.loc[full.value.notna(), 'btv'] = full.loc[full.value.notna(), 'value']
    full.loc[full.value.isna(), 'btv'] = full.loc[full.value.isna(), 'predicted_spd']
    full.drop(columns=['value', 'predicted_spd'], inplace=True)
    full.drop(full[full.tws == 0.0].index, inplace=True)
    return full, polars_table
    # return polars_table, polars_spline, full
    #return full




def resample_polars(df_polars, angles, speeds, smooth=1000, function='quintic', epsilon=None):
    """
    Compute the full polar table from the subset of data that is available in the VPP/ORC
    file.  The key is that the output is a *square* table with columns of TWS and rows for
    TWA.  The input is sparse and does not include all the values needed.  Will use
    splines to interpolate.
    """

    defined = df_polars[df_polars.btv.notna()]
    # After a bit of struggle settled on thin_plate.  Both smooth and interpolating.
    # Note, we could have done this is in radians or in angles (or anything else).
    polars_spline = scipy.interpolate.Rbf(defined.tws, defined.twa, defined.btv,
                                         smooth=smooth, function=function, epsilon=epsilon)

    prediction_error = polars_spline(df_polars.tws, df_polars.twa) - df_polars.btv
    print("Max abs prediction errors is {0}.".format(prediction_error.abs().max()))

    # We are trying to fill in the full table of TWS/TWA values.  The problem is that in some cases 
    # we have entries we know we are missing. And in others they are not even no the list.

    entries = []
    for twa in angles:
        for tws in speeds:
            entries.append(dict(tws=tws, twa=twa, btv=None))

    full = pd.DataFrame(entries)

    full.btv = polars_spline(full.tws, full.twa).clip(min=0)

    # join full and df_polars on tws and twa, and use the btv from df_polars if it is not null
    full = full.merge(df_polars[['tws', 'twa', 'btv']], on=['tws', 'twa'], how='left')

    ind = full.btv_y.notna()
    full['btv'] = full.btv_x
    full.loc[ind, 'btv'] = full.loc[ind, 'btv_y']
    # full.rename(columns={'btv_x': 'btv'}, inplace=True)
    # full.drop(columns=['btv_y'], inplace=True)
    return full

def expand_entries(entries):
    "Convert to a set of entries, including TWA, TWS, btv, AWS, AWA."
    twa = np.array(entries.twa)
    tws = np.array(entries.tws, dtype=np.float64)
    btv = np.array(entries.btv)

    tw_n = - (np.cos(np.radians(twa)) * tws)
    tw_e = - (np.sin(np.radians(twa)) * tws)

    boat_n = btv
    boat_e = 0

    aw_n = tw_n - boat_n
    aw_e = tw_e - boat_e
    entries['aws'] = np.sqrt(np.square(aw_n) + np.square(aw_e))
    entries['awa'] = np.degrees(np.arctan2(-aw_e, -aw_n))
    entries['vmg'] = np.cos(np.radians(twa)) * btv

    return entries

def compact_table(dfe):
    "Create a compact table used on the boat.  TWS vs. AWA vs. BTV"
    rows = []
    for sp in dfe.tws.unique():
        dfsp = dfe[dfe.tws==sp]
        # find the row with the max vmg
        maxvmg = dfsp[dfsp.vmg==dfsp.vmg.max()].iloc[0]
        rows.append(maxvmg)
        print(f"Speed {sp}: max vmg is {maxvmg.vmg:.2f} at twa {maxvmg.twa:.1f} and btv {maxvmg.btv:.2f}")
        # find the row with the min vmg
        minvmg = dfsp[dfsp.vmg==dfsp.vmg.min()].iloc[0]
        rows.append(minvmg)    
        print(f"Speed {sp}: min vmg is {minvmg.vmg:.2f} at twa {minvmg.twa:.1f} and btv {minvmg.btv:.2f}")
    df_compact = pd.DataFrame(rows)
    df_compact['downwind'] = (df_compact.twa > 90)
    df_compact.sort_values(['downwind', 'tws'], inplace=True)
    return df_compact


# %%
def plot_polars_entries(df_entries, fignum=None, clf=True, clockwise=True):

    fig = plt.figure(fignum, figsize=(10, 10))
    if clf:
        fig.clf()
    ax = fig.add_subplot(111, projection='polar')

    rmax = max(10, df_entries.btv.max())
    ax.set_rmax(rmax)
    ax.set_rlabel_position(0)    
    ax.grid(True)
    ax.set_theta_offset(math.pi/2.0)
    ax.set_theta_direction(-1)
    ticks = np.arange(0, 360, 15)
    labels = [str(i) if i < 180 else str(360-i) for i in ticks]
    ax.set_xticks([i/180.0*math.pi for i in ticks])
    ax.set_xticklabels(labels)

    legend = []
    for tws in df_entries.tws.unique():
        df = df_entries[df_entries.tws == tws]
        angles = np.radians(df.twa)
        if not clockwise:
            angles = - angles
        speeds = np.array(df.btv)
        ax.plot(angles, speeds) #, marker='-.')
        legend.append(f"TWS = {tws}")

    plt.gca().set_prop_cycle(None)
    if "awa" in df_entries.columns:
        for tws in df_entries.tws.unique():
            df = df_entries[df_entries.tws == tws]
            angles = np.radians(df.awa)
            angles = - angles
            speeds = np.array(df.btv)
            ax.plot(angles, speeds) #, marker='-.')

    ax.plot([0, np.radians(180)], [rmax, rmax], color='black', linestyle='--', linewidth=3)
    ax.legend(legend, loc='upper right', bbox_to_anchor=(0.1, 1.1))
    # fig.show()



from scipy.interpolate import RBFInterpolator

def polar_spline(df_polars, smoothing=1000, kernel='quintic', epsilon=None):
    """
    Compute a spline that maps from tws, twa to btv.  Note, handles "negative" TWA as well.
    """
    defined = df_polars[df_polars.btv.notna()]
    right = np.asarray(defined["tws twa".split()])
    mirror = right * np.asarray([1, -1])
    in_grid = np.vstack((right, mirror))
    out = np.hstack((np.asarray(defined.btv), np.asarray(defined.btv))).reshape(-1, 1)
    spline = RBFInterpolator(in_grid, out, smoothing=smoothing, kernel=kernel)
    prediction_error = spline(right).flatten() - df_polars.btv
    print("Max abs prediction errors is {0}.".format(prediction_error.abs().max()))
    prediction_error = spline(mirror).flatten() - df_polars.btv
    print("Max abs prediction errors is {0}.".format(prediction_error.abs().max()))
    return spline



# %%

def test():

    dir = "/Users/viola/GDrive/Sailboat/Racing/Polars/all_polar_files/"

    file = "Swan46CB.pol"
    df = read_pol_file(dir + file)

    adf = augment_polar_entries(df, add_zero_wind=True)
    pp = adf.pivot(index='twa', columns='tws', values='btv')
    ff, pp = full_twa_polars(adf)
    ee = expand_entries(ff)
    plot_polars_entries(ee, 'twa', fignum=None, clf=False, clockwise=True)


    # %%
    file = "Swan46.pol"
    dfSwan46 = read_tsv(dir + file)
    df

    # %%
    j105_polars = "/Users/viola/GDrive/Sailboat/Code/Python/sailing/Data/Polars/j105_orc_tables.pd"
    df = pd.read_pickle(j105_polars)


    # %%
    dir = "/Users/viola/GDrive/Sailboat/Racing/Polars/"

    file = "Swan46CB.xml"
    file = "j105.xml"
    file = "J109.xml"

    boat_name, dfJ109 = read_timezero_file(dir + "j109.xml")
    boat_name, dfJ105 = read_timezero_file(dir + "j105.xml")

    def display(val):
        print(val)


    display(dfJ109.pivot(index='twa', columns='tws', values='btv'))
    display(dfJ105.pivot(index='twa', columns='tws', values='btv'))

    # %%
    print(sorted(dfJ105.twa.unique()))
    print(sorted(dfJ109.twa.unique()))

    # %%
    create_timezero_file(dir + "j105.xml", "J105", curves)

    # %%
    ccc = read_cert_file(dir + 'taika.csv')
    for k, v in ccc.items():
        print(k, v)

    df = convert_vpp_to_entries(ccc)
    display(df.pivot(index='tws', columns='twa', values='btv'))


    # %%
    ccc

    # %%


    # %%
    swans = find_orc_by_type("swan.*46", orc_data)


    for swan in swans:
        display(boat_type_year(swan))
        ddd = convert_vpp_to_entries(swan['vpp'])
        display(ddd[ddd.tws == 10])




    # %%
    pol_dir = dir + "all_polar_files/"

    file = "Swan46CB.pol"
    dfSwan46CB = read_pol_file(pol_dir + file)

    file = "J105.pol"
    dfJ105 = read_pol_file(pol_dir + file)

    display(dfSwan46CB.pivot(index='twa', columns='tws', values='btv'))
    display(dfJ105.pivot(index='twa', columns='tws', values='btv'))



    # %%
    dfJ105 = read_expedition_file(pol_dir + "J105.txt")
    display(dfJ105.pivot(index='twa', columns='tws', values='btv'))

    # %%



    # %%
    adf = augment_polar_entries(dfSwan46CB, add_zero_wind=True)

    pp = adf.pivot(index='twa', columns='tws', values='btv')
    pp




    # %%
    angles = sorted(dfJ109.twa.unique())
    speeds = sorted(dfJ109.tws.unique())

    print(angles, speeds)

    dfOut = resample_polars(dfJ105, angles, speeds, smooth=10000, function='quintic', epsilon=None)
    dfOut['diff'] = dfOut.btv_x - dfOut.btv_y

    dfOut.pivot(index='twa', columns='tws', values='diff')
    display(dfOut.pivot(index='twa', columns='tws', values='btv'))
    display(dfJ105.pivot(index='twa', columns='tws', values='btv'))



    # %%
    create_timezero_file(dir + "j105.xml", "J105", dfOut)

    # %%
    ff, pp = full_twa_polars(adf)
    pp

    # %%

    orc_data = read_ast_file(dir + "ORC_ALL.json")


    # %%
    # plot_polars_entries(dfJ105, 'twa', fignum=None, clf=False, clockwise=True)
    plot_polars_entries(dfOut, 'twa', fignum=None, clf=False, clockwise=True)
