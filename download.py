import os
import re
import requests
BASE_URL = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
YEARS = [2020, 2021, 2022, 2023, 2024]
FILE_TYPES = ["details", "fatalities", "locations"]
os.makedirs("data/raw", exist_ok=True)
response = requests.get(BASE_URL, timeout=30)
response.raise_for_status()
html = response.text
with open("data/raw/downloaded_files.txt", "w", encoding="utf-8") as log_file:
    for year in YEARS:
        for ftype in FILE_TYPES:
            pattern = rf"StormEvents_{ftype}-ftp_v1\.0_d{year}_c\d+\.csv\.gz"
            matches = sorted(set(re.findall(pattern, html)))
            if not matches:
                raise FileNotFoundError(f"Missing {ftype} file for {year}")

            filename = matches[-1]
            print("Downloading:", filename)

            file_resp = requests.get(BASE_URL + filename, timeout=60)
            file_resp.raise_for_status()
            with open(os.path.join("data", "raw", filename), "wb") as f:
                f.write(file_resp.content)

            log_file.write(filename + "\n")
print("Done! All 15 files downloaded and logged.")
