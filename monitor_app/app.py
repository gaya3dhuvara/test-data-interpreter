import os
from concurrent.futures import ThreadPoolExecutor
import concurrent.futures
import re
from db_updater import DBUpdater

root_folder = r".\\excel_files\\"
csv_files_in_folder = []
file_pattern = '.csv'
executor = ThreadPoolExecutor(500)
futures = []


def get_files(dir_name, file_pattern=None):
        entity = os.scandir(dir_name)
        for i in entity:
            if i.is_dir():
                futures.append(executor.submit(get_files, dir_name=i.path, file_pattern=file_pattern))
            else:
                if i.name.endswith(file_pattern):
                    csv_files_in_folder.append(i.path)
        return csv_files_in_folder

def start_folder_scan():
    get_files(root_folder, file_pattern)

    while futures:
        fs = futures[:]
        for f in fs:
            futures.remove(f)
        concurrent.futures.wait(fs)

def parse_csv_files():
     dbUpdater = DBUpdater()
     for each_file in csv_files_in_folder:
          dbUpdater.update_to_db(each_file)

#Get the files in the folder
start_folder_scan()

#Parse csv files and store it in the db
parse_csv_files()
