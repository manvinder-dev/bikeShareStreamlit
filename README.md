# Bike-Share Trip Analysis Dashboard
 
An interactive dashboard that analyses bike-share trip records to understand travel demand. Built with Python, pandas and Streamlit.

<img width="1467" height="801" alt="image" src="https://github.com/user-attachments/assets/93a639fd-9b6a-47d6-acff-be0b1fd5db43" />

 
## What it shows
 
- **Five busiest start stations**: where most trips begin
- **Most popular routes**: the most common start & end station pairs
- **Average trip duration**: by start station or by route
- **Peak travel hours**: number of trips by hour of day
## MapReduce version

`bike_mapreduce.py` answers the same questions with a hand-written MapReduce pipeline (standard library only, no pandas `groupby`), and also contains the same dashboard.

1. **Clean:** rows with missing values, duplicate `trip_id`s, bad numbers or timestamps, or non-positive durations are rejected and counted. One row is one completed bike trip.
2. **Map:** each trip becomes a key-value pair, e.g. `("West", 1)` or `("West -> Market", 35.0)`.
3. **Shuffle / group:** values with the same key are collected into a list.
4. **Reduce:** each list becomes one result (a sum for trip counts, a mean for durations).

Extra techniques: Top-K (`heapq`), an hourly time window, skew analysis, and a timing and memory test on 720,000 records comparing the full shuffle with a combiner.

## Dropdown filters
 
Use the sidebar to filter the data:
 
| Dropdown | Options |
|---|---|
| Bike Type | All, classic, electric |
| Day | All, or a specific date |
| Start Station | All, or a specific station |
| Average Duration By | Start Station or Route |
 
## Data
 
`Synthetic Bike Share Data.csv` contains 720 trips from 2026-10-01 to 2026-10-07.
 
| Column | Description |
|---|---|
| `trip_id` | Unique trip identifier |
| `start_time` | Trip start date and time |
| `start_station` | Station where the trip began |
| `end_station` | Station where the trip ended |
| `duration_minutes` | Trip length in minutes |
| `bike_type` | `classic` or `electric` |
 
## Setup
 
1. Install Python 3 and the required packages:
```
   python3 -m pip install pandas streamlit
```
 
2. Keep `bikeShare.py` and the CSV file in the same folder.
## Run
 
From a terminal, in the project folder:
 
```
python3 -m streamlit run bikeShare.py
```
 
The dashboard opens in your browser. Running the file with `python` or from IDLE will not work; it must be launched with `streamlit run`.

To run the MapReduce version:

```
python3 bike_mapreduce.py                    # console report: stages, Top-K, skew, scale test
python3 -m streamlit run bike_mapreduce.py   # same analysis as a dashboard
```

## Files

- `bikeShare.py`: pandas dashboard
- `bike_mapreduce.py`: MapReduce analysis and dashboard
- `Synthetic Bike Share Data.csv`: trip data
