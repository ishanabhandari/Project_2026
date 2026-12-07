import os
import re
import requests
BASE_URL = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
YEARS = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024]
FILE_TYPES = ["details", "fatalities", "locations"]

os.makedirs("data/raw", exist_ok=True)

# Get the NOAA directory webpage
response = requests.get(BASE_URL)
html = response.text
# Open a text file to record each downloaded file
log_file = open("data/raw/downloaded_files.txt", "w")

for year in YEARS:
    for ftype in FILE_TYPES:
        pattern = f"StormEvents_{ftype}-ftp_v1\\.0*_d{year}_c\d+\.csv\.gz"
        matches = sorted(set(re.findall(pattern, html)))

        # If/else check if there is one or more file
        if len(matches) == 1:
                files_to_download = matches
        else: 
            print(f"Multiple matches found for {ftype} in {year}: {matches}")
            files_to_download = matches
        #Download each file in the list of files_to_download
        for filename in files_to_download:
            print("Downloading:", filename)
            file_data = requests.get(BASE_URL + filename).content
            out_path = os.path.join("data/raw", filename)
            with open(out_path, "wb") as f:
                f.write(file_data)
            log_file.write(filename + "\n")



log_file.close()
print("Done! Allfiles downloaded and logged.")
