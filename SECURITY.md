# Security

## Reporting a vulnerability

Please do not open a public issue for security problems. Use the private vulnerability reporting of this repository (Security tab → Report a vulnerability).

## Recommendations for operation

Car Cost Pilot stores vehicle data that can reveal movement patterns (charging locations, odometer readings) and private financial details. Recommended setup:

- Reach Home Assistant from outside only through an always-on VPN with split tunnelling limited to the Home Assistant address. Do not forward ports.
- Enable two-factor authentication for all administrator accounts.
- Keep the backup encryption key outside Home Assistant. Restrict backup destinations to authorised users.
- Allow Samba and SSH apps (formerly add-ons) only for administrators. Use the export function for evaluations instead of copying the database file.
- If a phone is lost: revoke its VPN access and revoke its long-lived tokens in the Home Assistant profile.
- Do not expose scripts that contain vehicle or charging data to voice assistants or AI agents.
- Protect the repository: two-factor authentication, protected main branch, release tags, installation only from this repository.

## Database copies

Before each database migration, Car Cost Pilot keeps a copy of the database (`car_cost_pilot.vor_v<N>.db`, at most two) in the same folder. These copies also contain records that were permanently deleted later. Delete them manually once the new version works as expected if this matters to you; without a copy, a migration cannot be reset.

## Access model

- Administrators manage everything.
- Other Home Assistant users can be enabled individually for recording ("Erfassen") and, additionally, for financial details ("Finanzdetails"). Users without a permission see no data; every command is checked on the server.
