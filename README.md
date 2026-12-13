# Car Cost Pilot

Track real vehicle costs, compare what's next. A Home Assistant integration.

Car Cost Pilot records the actual costs of your vehicles (fuel, charging, maintenance, insurance, taxes, depreciation) down to the cent and calculates costs per kilometre and per year. The same calculation rules are meant to compare hypothetical vehicles (purchase, lease, rental) with the vehicles you already own.

## Status

Work in progress. There is no release yet.

## Installation

Planned as a HACS custom repository (category: Integration). Installation instructions follow with the first release.

## Data and privacy

All data is stored in a local SQLite database inside your Home Assistant configuration directory. Nothing is sent to external services.

The database is stored in `<config>/car_cost_pilot/`. Removing the integration does not delete it; adding the integration again reuses the existing data. To remove all data, delete this folder after removing the integration.

## Security

See [SECURITY.md](SECURITY.md).
