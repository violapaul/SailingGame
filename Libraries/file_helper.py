
import re
import os
import shutil

################ Generic helpers: copying, finding and modifying files  ################

def find_matching_files(directory, regex_pattern):
    "Find the matching files in a directory."
    regex = re.compile(regex_pattern)
    files = os.listdir(directory)
    return [f for f in files if regex.match(f)]

def copy_with_timestamp(from_path, to_path):
    "Copy a file and ensure the timestamps are the same."
    # Not sure why but copy2 does not always preserve times.
#    G.logger.debug(f"Copying {from_path} TO {to_path}.")
    shutil.copy2(from_path, to_path)
    atime = os.path.getatime(from_path)
    mtime = os.path.getmtime(from_path)
    os.utime(to_path, times=(atime, mtime))

def copy_all_files(from_dir, to_dir, regex_pattern):
    "Copy all files that match regex."
    files = find_matching_files(from_dir, regex_pattern)
#   G.logger.info(f"Found {len(files)}.")
    for f in files:
        from_path = os.path.join(from_dir, f)
        to_path   = os.path.join(to_dir, f)
        if not os.path.exists(to_path):
            copy_with_timestamp(from_path, to_path)

def update_utimes(from_dir, to_dir, regex_pattern):
    "Copy utimes from files in FROM_DIR to files in TO_DIR. If file does not exist in TO_DIR just skip."
    old_files = find_matching_files(from_dir, regex_pattern)
    res = []
    for f in old_files:
        from_path = os.path.join(from_dir, f)
        mtime = os.path.getmtime(from_path)
        atime = os.path.getatime(from_path)
        res.append((mtime, atime, f))
    res = sorted(res, key=lambda x: x[0])
    for mtime, atime, f in res:
        to_path = os.path.join(to_dir, f)
        if os.path.exists(to_path):
            os.utime(to_path, times=(atime, mtime))


