
import os
import os.path
import re
import shutil
import collections.abc
import numbers
import time
import itertools as it
import datetime
import dateutil
import arrow
import subprocess

from .log_helper import LOG

################ type checking ################

def is_iterable(thing):
    return isinstance(thing, collections.abc.Iterable)

def is_number(thing):
    return isinstance(thing, numbers.Number)

################ itertools ################

def pairwise(iterable):
    "s -> (s0,s1), (s1,s2), (s2, s3), ..."
    a, b = it.tee(iterable)
    next(b, None)
    return zip(a, b)

def nwise(iterable, n=2):                                                      
    iters = it.tee(iterable, n)                                                     
    for c, i in enumerate(iters):                                               
        next(it.islice(i, c, c), None)                                               
    return zip(*iters)


################ utils ################
def run_system_command(command, dry_run=False):
    "Run a shell command, time it, and log."
    # G.logger.debug(f"Running command: {command}")
    if not dry_run:
        start = time.perf_counter()
        res = os.system(command)
        end = time.perf_counter()
        # G.logger.debug(f"Command finished in {end-start:.3f} seconds.")
        return res
    else:
        return None

def yes_no_response(message, yes_default=False):
    """
    Ask a yes/no question and return True for yes, False for no.
    """
    if yes_default:
        query = "[Y/n]"
    else:
        query = "[y/N]"
    response = input("{0} {1}".format(message, query))
    if response == '':
        return yes_default
    elif response.casefold() == 'y':
        return True
    else:
        return False


def file_base_name(file):
    base, extension = os.path.splitext(file)
    return base


def extract_base_names(file_list):
    for file in file_list:
        base, extension = os.path.splitext(file)
        yield base


def ensure_directory(dir_name, verbose=False):
    # Create target Directory if don't exist
    if not os.path.exists(dir_name):
        os.mkdir(dir_name)
        # G.logger.debug(f"Directory {dir_name} Created ")
    else:
        # G.logger.debug(f"Directory {dir_name} alread exists.")
        pass
            

def backup_file(path_to_file, max_count=3):
    "Create up to MAX_COUNT backup versions of a file in a directory called BACKUP."
    if os.path.exists(path_to_file):
        directory, filename = os.path.split(path_to_file)
        backup_directory = os.path.join(directory, "Backup")
        ensure_directory(backup_directory)
        bfiles = [f for f in os.listdir(backup_directory) if f.startswith(filename)]
        bfiles = reversed(sorted(bfiles)[:max_count])
        # move existing files
        for file in bfiles:
            m = re.match(r".*_(\d\d)", file)
            if m:
                num = int(m.group(1))+1
                new_name = f"{filename}_{num:02d}"
                os.rename(os.path.join(backup_directory, file), os.path.join(backup_directory, new_name))
        backup_path = os.path.join(backup_directory, f"{filename}_00")
        # G.logger.debug(f"Backing up {path_to_file} to {backup_path}.")
        shutil.copy(path_to_file, backup_path)
        return backup_path

   

################################################################
# Time manipulation functions.  For a while I was enamored with arrow, but I am less clear
# on that now.  In the meantime let's hide time.  Could move to another time library easily.
def time_now():
    return arrow.now()

def time_to_string(time, format=None):
    if format:
        return time.format(format)
    else:
        return time.isoformat()

def time_from_string(s, tz=dateutil.tz.tzlocal()):
    return arrow.get(s).replace(tzinfo=tz)

def time_to_timestamp(time):
    return time.float_timestamp

def time_from_timestamp(ts):
    return arrow.get(ts).to('US/Pacific')

def time_after(tbefore, tafter, epsilon=0):
    "True if tafter is epsilon seconds after tbefore.  "
    delta = tafter - tbefore
    return delta > datetime.timedelta(seconds=epsilon)

################################################################

def update_jpeg_times(jpg_dir):
    """
    Finds the files in a directory and updates the DateTimeOriginal so that programs like Amazon Photos will
    sort them correctly.
    """
    jpg_files = sorted([f for f in os.listdir(jpg_dir) if f.endswith("jpg")])
    for n, f in enumerate(jpg_files):
        path = os.path.join(jpg_dir, f)
        command = f'exiftool "-datetimeoriginal<filemodifydate" {path}'
        print(command)
        d = n+1
        command = f'exiftool -datetimeoriginal+="0:0:0 00:{d:02d}:00" {path}'
        print(command)
        # utils.run_system_command(command)




def force_unmount(dir):
    cmd = f"diskutil unmountdisk {dir}"
    LOG.logger.info(f"Running command: {cmd}")
    # run the command and check the return code
    result = subprocess.run(cmd, shell=True)
    cmd = f"diskutil unmountdisk force {dir}"
    LOG.logger.info(f"Running command: {cmd}")
    result = subprocess.run(cmd, shell=True)    
    # run the command and check the return code
    
