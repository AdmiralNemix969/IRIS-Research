"""Average mapped counter totals for each road, date and hour (Python standard library).

CSV cells such as "1,2,3,4" and separate rows per sensor are both supported.
On_road records location; FALSE proxy sensors still participate with equal weight.
Missing readings are excluded, genuine zeros retained, and coverage is explicit.
Dates/hours remain the source's local labels; no timezone or DST conversion is made.
"""
import argparse
import calendar
import csv
import math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path


def read_mapping(mapping_path, selected_path):
    with open(selected_path, encoding='utf-8-sig', newline='') as f:
        selected = [r['road_segment_id'].strip() for r in csv.DictReader(f)]
    if len(selected) != len(set(selected)):
        raise ValueError('Duplicate selected road IDs')
    mappings = {}
    with open(mapping_path, encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            road = row['road_segment_id'].strip()
            ids = [s.strip() for s in row['pedestrian_sensor_id'].split(',')]
            if not road.isdigit() or any(not s.isdigit() for s in ids):
                raise ValueError(f'Missing or invalid road/counter ID: {road}')
            flag = row.get('On_road', row.get('On_Road', '')).strip().lower()
            if flag not in ('true', 'false'):
                raise ValueError(f'Invalid On_road value for road {road}')
            previous = mappings.setdefault(road, [])
            if len(ids) != len(set(ids)) or set(ids).intersection(previous):
                raise ValueError(f'Duplicate sensor assignment for road {road}')
            previous.extend(ids)
    extra = set(mappings) - set(selected)
    missing = set(selected) - set(mappings)
    if extra or missing:
        raise ValueError(f'Road-list mismatch: mapping-only={sorted(extra)}, selected-only={sorted(missing)}. Review before averaging.')
    return {road: mappings[road] for road in selected}


def average_counts(counts_path, mapping, year=2025):
    """Yield full-year road/hour means, including blank all-missing hours.

    Each counter contributes its Total_of_Directions once per source date/hour.
    This is a mean of counters, not the total pedestrian volume on a road.
    Reject duplicate sensor/hour records rather than double-weight a counter.
    """
    inverse = defaultdict(list)
    for road, ids in mapping.items():
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(f'Missing/duplicate sensors for {road}')
        for sid in ids:
            inverse[sid].append(road)
    totals = defaultdict(float)
    observed = defaultdict(int)
    seen = set()
    with open(counts_path, encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            sid = row['Location_ID'].strip()
            if sid not in inverse:
                continue
            day = date.fromisoformat(row['Sensing_Date'])
            if day.year != year:
                continue
            hour = int(row['HourDay'])
            if not 0 <= hour < 24:
                raise ValueError(f'Invalid hour: {hour}')
            key = (sid, day.isoformat(), hour)
            if key in seen:
                raise ValueError(f'Duplicate sensor/date/hour: {key}')
            seen.add(key)
            raw = row['Total_of_Directions'].strip()
            if raw == '':
                continue
            value = float(raw)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f'Invalid pedestrian count: {key} = {raw}')
            for road in inverse[sid]:
                target = (road, day.isoformat(), hour)
                totals[target] += value
                observed[target] += 1
    first = date(year, 1, 1)
    for road, ids in mapping.items():
        for offset in range(366 if calendar.isleap(year) else 365):
            day = (first + timedelta(days=offset)).isoformat()
            for hour in range(24):
                key = (road, day, hour)
                n = observed.get(key, 0)
                yield dict(road_segment_id=road, date=day, hour=hour,
                    pedestrian_count_mean=totals[key]/n if n else '',
                    sensors_reporting=n, sensors_expected=len(ids),
                    coverage_fraction=n/len(ids), complete_coverage=n == len(ids))


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mapping', type=Path, default=root/'data/manual/pedestrian_counter_mapping.csv')
    parser.add_argument('--selected', type=Path, default=root/'data/manual/selected_road_segments.csv')
    parser.add_argument('--counts', type=Path, default=root/'data/raw/pedestrians_2025.csv')
    parser.add_argument('--output', type=Path, default=root/'data/processed/pedestrian_road_hourly_2025.csv')
    parser.add_argument('--year', type=int, default=2025)
    args = parser.parse_args()
    mapping = read_mapping(args.mapping, args.selected)
    records = average_counts(args.counts, mapping, args.year)
    first = next(records)  # Validate all source records before creating output.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(records)
    print(f'Saved {args.output}')


if __name__ == '__main__':
    main()
