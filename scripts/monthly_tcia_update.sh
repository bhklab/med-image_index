#!/bin/bash

# monthly_tcia_update.sh
# Index series changed in the last month, then publish the release.

# Get current year, month, day
year=$(date +%Y)
month=$(date +%m)
day=$(date +%d)

# Subtract 1 month
if [ $month -eq 1 ]; then
    # If January, go to December of previous year
    month=12
    year=$((year - 1))
else
    month=$((month - 1))
fi

# Ensure month has 2 digits
month=$(printf "%02d" $month)

# Get the last day of the target month
# This handles cases where current day doesn't exist in the target month
max_day=$(date -d "$year-$month-01 +1 month -1 day" +%d 2>/dev/null || echo "28")

# If current day is greater than max day of target month, use max day
if [ $day -gt $max_day ]; then
    day=$max_day
fi

# Format day with leading zero
day=$(printf "%02d" $day)

# Final date in dd/mm/yyyy format
formatted_date="${day}/${month}/${year}"

echo "Running index-tcia with date: $formatted_date"

# Run the first command
if pixi run index-tcia --since "$formatted_date"; then
    echo "✓ index-tcia completed successfully"
else
    echo "✗ Error: index-tcia failed"
    exit 1
fi

echo ""
echo "Running release --confirm"

# Run the second command
if pixi run release --confirm; then
    echo "✓ release completed successfully"
else
    echo "✗ Error: release failed"
    exit 1
fi

echo ""
echo "✓ All tasks completed successfully!"