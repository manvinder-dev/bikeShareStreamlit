"""
Bike-share analysis using a hand-written MapReduce pattern (standard library only).

WHAT ONE ROW REPRESENTS
    One row = one completed bike trip: a trip_id, when it started, the start and
    end station, how long it lasted (minutes) and the bike type.
"""
import csv
import heapq
import time
import tracemalloc
from collections import defaultdict
from datetime import datetime

CSV_FILE = "Synthetic Bike Share Data.csv"


# ---------------------------------------------------------------- 1. READ + CLEAN
def read_and_clean(path):
    """Read the CSV and drop missing, invalid and duplicate rows (counting each reason)."""
    good, rejected, seen_ids = [], defaultdict(int), set()
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if any(not (v or "").strip() for v in row.values()):
                rejected["missing value"] += 1
                continue
            if row["trip_id"] in seen_ids:
                rejected["duplicate trip_id"] += 1
                continue
            try:
                row["duration_minutes"] = float(row["duration_minutes"])
                row["hour"] = datetime.fromisoformat(row["start_time"]).hour
            except ValueError:
                rejected["bad number or timestamp"] += 1
                continue
            if row["duration_minutes"] <= 0:
                rejected["non-positive duration"] += 1
                continue
            seen_ids.add(row["trip_id"])
            good.append(row)
    return good, dict(rejected)


# ---------------------------------------------------------------- 2. MAPREDUCE
def map_reduce(records, mapper, reducer, verbose_name=None):
    # MAP: each record becomes zero or more (key, value) pairs.
    pairs = [kv for rec in records for kv in mapper(rec)]
    # SHUFFLE / GROUP: gather every value that shares a key -> {key: [values]}.
    groups = defaultdict(list)
    for key, value in pairs:
        groups[key].append(value)
    # REDUCE: collapse each key's list of values into one result.
    result = {key: reducer(key, values) for key, values in groups.items()}
    if verbose_name:
        k = next(iter(groups))
        print(f"[{verbose_name}] map -> {len(pairs)} pairs | shuffle -> {len(groups)} keys "
              f"| e.g. {k!r}: {groups[k][:4]}... -> reduce -> {result[k]}")
    return result


# Mappers: record -> list of (key, value)
def map_station(r):  return [(r["start_station"], 1)]                                   # count trips
def map_station_duration(r): return [(r["start_station"], r["duration_minutes"])]
def map_route(r):    return [(f'{r["start_station"]} -> {r["end_station"]}', r["duration_minutes"])]
def map_hour(r):     return [(r["hour"], 1)]

# Reducers: (key, list of values) -> one result
def reduce_sum(key, values):   return sum(values)
def reduce_mean(key, values):  return round(sum(values) / len(values), 1)


# ---------------------------------------------------------------- 3. ADDITIONAL TECHNIQUES
def top_k(result, k):
    """Top-K: heapq keeps only the K largest without fully sorting everything."""
    return heapq.nlargest(k, result.items(), key=lambda kv: kv[1])


def skew_stats(counts):
    """Skew analysis: is work spread evenly across keys, or dominated by a few hot keys?
    Returns (max/mean ratio, share of the busiest key). A ratio of 1.00 = perfectly even."""
    vals = sorted(counts.values(), reverse=True)
    return vals[0] / (sum(vals) / len(vals)), vals[0] / sum(vals)


# ---------------------------------------------------------------- 4. SCALE TEST
def combiner_station_counts(records):
    """Same answer as map_reduce, but aggregates as it goes: one running total per key,
    never storing the list of values (this is what a MapReduce 'combiner' does)."""
    totals = defaultdict(int)
    for r in records:
        totals[r["start_station"]] += 1
    return dict(totals)


def measure(fn, *args):
    tracemalloc.start()
    t0 = time.perf_counter()
    out = fn(*args)
    secs = time.perf_counter() - t0
    peak_mb = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    return out, secs, peak_mb


# ---------------------------------------------------------------- 5. CONSOLE REPORT
def console_report():
    trips, rejected = read_and_clean(CSV_FILE)
    print(f"Kept {len(trips)} trips; rejected: {rejected or 'none'}\n")

    station_counts = map_reduce(trips, map_station, reduce_sum, "trips per start station")
    route_counts   = map_reduce(trips, lambda r: [(k, 1) for k, _ in map_route(r)], reduce_sum)
    route_avg      = map_reduce(trips, map_route, reduce_mean, "avg duration per route")
    hour_counts    = map_reduce(trips, map_hour, reduce_sum, "trips per hour (time window)")

    print("\nTop-5 start stations:", top_k(station_counts, 5))
    print("Top-5 routes:        ", top_k(route_counts, 5))
    print("Top-5 busiest hours: ", top_k(hour_counts, 5))
    print("Longest avg routes (3+ trips):",
          top_k({k: v for k, v in route_avg.items() if route_counts[k] >= 3}, 3))

    print("\nSkew analysis (max/mean ratio, top-key share)")
    print(" stations: %.2f, %.1f%%" % (skew_stats(station_counts)[0], skew_stats(station_counts)[1] * 100))
    print(" hours:    %.2f, %.1f%%" % (skew_stats(hour_counts)[0], skew_stats(hour_counts)[1] * 100))

    print("\nScale test: data repeated 1000x (~720,000 records)")
    big = trips * 1000
    a, t1, m1 = measure(map_reduce, big, map_station, reduce_sum)
    b, t2, m2 = measure(combiner_station_counts, big)
    assert a == b
    print(f"  full shuffle (lists): {t1:.2f}s, peak extra memory {m1:.0f} MB")
    print(f"  with combiner:        {t2:.2f}s, peak extra memory {m2:.2f} MB")


# ---------------------------------------------------------------- 6. STREAMLIT DASHBOARD
def dashboard():
    import streamlit as st          # imported here so the console report works without Streamlit

    st.set_page_config(page_title="Bike-Share Dashboard", layout="wide")
    st.title("Bike-Share Dashboard")

    @st.cache_data
    def load():
        return read_and_clean(CSV_FILE)
    trips, rejected = load()

    # ----- dropdowns -----
    labels = {"start_station": "Start Station", "route": "Route"}
    bike = st.sidebar.selectbox("Bike Type", ["All"] + sorted({r["bike_type"] for r in trips}),
                                format_func=str.title)
    day = st.sidebar.selectbox("Day", ["All"] + sorted({r["start_time"][:10] for r in trips}))
    station = st.sidebar.selectbox("Start Station", ["All"] + sorted({r["start_station"] for r in trips}))
    duration_by = st.sidebar.selectbox("Average Duration By", list(labels), format_func=labels.get)
    k = st.sidebar.selectbox("Top-K", [3, 5, 10], index=1)

    # ----- filter the records (plain list filtering, no pandas) -----
    data = [r for r in trips
            if (bike == "All" or r["bike_type"] == bike)
            and (day == "All" or r["start_time"][:10] == day)
            and (station == "All" or r["start_station"] == station)]

    tab1, tab2 = st.tabs(["Dashboard", "Data quality & scale"])

    with tab1:
        if not data:
            st.warning("No trips match these filters.")
            st.stop()
        st.metric("Trips shown", len(data))

        by_station = map_reduce(data, map_station, reduce_sum)
        by_route = map_reduce(data, lambda r: [(key, 1) for key, _ in map_route(r)], reduce_sum)
        mapper = map_station_duration if duration_by == "start_station" else map_route
        avg_dur = map_reduce(data, mapper, reduce_mean)
        by_hour = map_reduce(data, map_hour, reduce_sum)

        left, right = st.columns(2)
        left.subheader(f"Top {k} Busiest Start Stations")
        left.bar_chart(dict(top_k(by_station, k)), sort=False,
                       x_label="Start Station", y_label="Number of Trips")
        right.subheader(f"Top {k} Most Popular Routes")
        right.bar_chart(dict(top_k(by_route, k)), sort=False,
                        x_label="Route", y_label="Number of Trips")
        left.subheader(f"Average Trip Duration by {labels[duration_by]}")
        left.bar_chart(dict(top_k(avg_dur, k)), sort=False,
                       x_label=labels[duration_by], y_label="Average Duration (minutes)")
        right.subheader("Trips by Hour of Day")
        right.bar_chart({f"{h:02d}": by_hour.get(h, 0) for h in range(24)},
                        x_label="Hour of Day", y_label="Number of Trips")

    with tab2:
        st.subheader("Data cleaning")
        st.write(f"One row = one completed bike trip. Kept **{len(trips)}** rows. "
                 f"Rejected: {rejected or 'none'}.")

        st.subheader("MapReduce stages")
        st.markdown("""
1. **Map**: each trip becomes a key-value pair, e.g. `("West", 1)` or `("West -> Market", 35.0)`.
2. **Shuffle / group**: all values with the same key are collected, e.g. `"West": [1, 1, 1, ...]`.
3. **Reduce**: each key's values are collapsed into one result (a sum for counts, a mean for durations).
""")

        st.subheader("Skew analysis")
        ratio, share = skew_stats(map_reduce(trips, map_station, reduce_sum))
        st.write(f"Busiest station = **{ratio:.2f}x** the average ({share:.1%} of trips). "
                 "1.00x would be perfectly even, so there are no hot keys here.")

        st.subheader("Scaling to millions of records")
        st.markdown("""
**Challenge:** the shuffle stores every value in memory before reducing, so memory and time grow with the data.  
**Solution:** a *combiner* keeps one running total per key instead of a list of values, and the data can be
split into partitions processed in parallel (Spark, Dask, Hadoop).
""")
        if st.button("Run scale test (data x1000 = 720,000 records)"):
            big = trips * 1000
            _, t1, m1 = measure(map_reduce, big, map_station, reduce_sum)
            _, t2, m2 = measure(combiner_station_counts, big)
            st.table({"Method": ["Full shuffle (lists)", "With combiner"],
                      "Seconds": [round(t1, 2), round(t2, 2)],
                      "Peak extra memory (MB)": [round(m1, 1), round(m2, 2)]})


def in_streamlit():
    try:
        from streamlit.runtime import exists
        return exists()
    except ImportError:
        return False


if __name__ == "__main__":
    dashboard() if in_streamlit() else console_report()
