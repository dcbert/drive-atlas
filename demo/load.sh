#!/bin/sh
set -eu
cd /data
{
  echo "BEGIN;"
  # Drives and positions refer to each other, so foreign keys are off while loading.
  echo "SET LOCAL session_replication_role = replica;"
  echo "TRUNCATE car_settings, cars, geofences, addresses, positions, drives, charging_processes, charges, states, updates CASCADE;"
  for file in *.csv; do
    printf "\\\\copy %s(%s) FROM '%s' WITH (FORMAT csv, HEADER)\n" "${file%.csv}" "$(head -n 1 "$file" | tr -d '\r')" "$file"
  done
  echo "UPDATE settings SET base_url = 'http://localhost:4000';"
  for file in *.csv; do
    echo "SELECT setval(pg_get_serial_sequence('${file%.csv}', 'id'), (SELECT max(id) FROM ${file%.csv}));"
  done
  echo "COMMIT;"
  echo "ANALYZE;"
} | psql --quiet --tuples-only --set ON_ERROR_STOP=1 --output /dev/null
echo "Loaded $(psql --quiet --tuples-only --no-align --command 'SELECT count(*) FROM drives') drives."
