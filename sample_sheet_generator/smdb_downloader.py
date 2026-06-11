"""
SMDB Application Downloader
============================
Downloads application data from the UMA/SMDB platform and writes
an enriched applications.csv for use by the Sample Sheet Generator.

Workflow:
  1. Authenticate via UMA sign-in API to obtain a JWT token.
  2. Fetch all non-archived applications from SMDB (list endpoint).
  3. For each application config, query the detail endpoint to get params.
  4. Flatten nested params into individual columns.
  5. Deduplicate rows by (Application Name, Version), preferring Boost variants.
  6. Write the final data to applications.csv in the config directory.

Author: Nika Iremadze
"""

import csv
import json
import logging
import os
import requests
import urllib3

# Configure module logger
logger = logging.getLogger(__name__)

# Suppress InsecureRequestWarning for self-signed certs
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ---------------------------------------------------------------------------
# Columns to exclude from the final CSV output.
# ---------------------------------------------------------------------------
EXCLUDED_COLUMNS = {
    'Is Custom',
    'Is Amped',
    'Is Assigned',
    'Is Pre-Amped',
    'Is Sequenced',
    'Param - Preamp - Boost',
    'Param - Amp - Boost',
    'Param - Amp - Workflow',
}

# Fields from the detail response to skip
SKIP_DETAIL_KEYS = {
    'name', 'versions', 'id', 'isArchived', 'multiplierName',
    'isCustom', 'application', 'version',
    'isAssigned', 'isPreamped', 'isAmped', 'isSeqed',
}

# Base columns that come from the list endpoint
BASE_FIELDS = ['Application Name', 'Version', 'ID', 'Boost ID', 'Is Archived', 'Multiplier Name']


def _flatten_params(row, extra_fields, d, prefix='Param'):
    """Recursively flatten a nested dict into dash-separated column names."""
    for k, v in d.items():
        col = f"{prefix} - {k.replace('_', ' ').title()}"
        if isinstance(v, dict):
            _flatten_params(row, extra_fields, v, col)
        elif isinstance(v, list):
            row[col] = json.dumps(v)
            extra_fields.add(col)
        else:
            row[col] = v
            extra_fields.add(col)


DEFAULT_BASE_URL = ""


def download_applications(email, password, output_path, progress_callback=None,
                          base_url=None):
    """
    Authenticate with UMA, pull applications from SMDB, and write to CSV.

    Args:
        email: UMA account email address.
        password: UMA account password.
        output_path: Full path for the output applications.csv file.
        progress_callback: Optional callable(message: str) for status updates.
        base_url: Base URL for the SMDB API (e.g. https://your-smdb-host).

    Returns:
        tuple: (success: bool, message: str)
    """
    if not base_url:
        base_url = DEFAULT_BASE_URL
    # Strip trailing slash
    base_url = base_url.rstrip('/')
    def _report(msg):
        if progress_callback:
            progress_callback(msg)

    # ------------------------------------------------------------------
    # Step 1 – Authenticate
    # ------------------------------------------------------------------
    signin_url = "https://uma.app.ultimagen.com/api/auth/signin"
    signin_payload = json.dumps({
        "email": email,
        "password": password,
        "headless": True,
    })

    try:
        _report("Authenticating with UMA...")
        resp = requests.post(
            signin_url,
            headers={'Content-Type': 'application/json'},
            data=signin_payload,
            verify=False,
            timeout=30,
        )
        if resp.status_code != 200:
            return False, f"Authentication failed (HTTP {resp.status_code}): {resp.text}"

        token = resp.json().get('token', resp.text.strip())
        _report("Authentication successful.")
    except Exception as e:
        return False, f"Authentication error: {e}"

    headers = {'Authorization': token}

    # ------------------------------------------------------------------
    # Step 2 – Fetch all non-archived applications
    # ------------------------------------------------------------------
    apps_url = f"{base_url}/api/v2/applications?isArchived=false"
    try:
        _report("Fetching application list from SMDB...")
        resp = requests.get(apps_url, headers=headers, verify=False, timeout=60)
        if resp.status_code != 200:
            return False, f"Failed to fetch applications (HTTP {resp.status_code}): {resp.text}"
        data = resp.json()
        _report(f"Received {len(data)} applications.")
    except Exception as e:
        return False, f"Error fetching applications: {e}"

    # ------------------------------------------------------------------
    # Step 3 – Enrich each application with detail data
    # ------------------------------------------------------------------
    extra_fields = set()
    rows = []
    total_configs = sum(
        len(cfg_list)
        for app in data
        for cfg_list in app.get('versions', {}).values()
    )
    processed = 0

    for app in data:
        app_name = app.get('name', '')
        versions = app.get('versions', {})

        for version, configs in versions.items():
            for config in configs:
                app_id = config.get('id', '')
                row = {
                    'Application Name': app_name,
                    'Version': version,
                    'ID': app_id,
                    'Is Archived': config.get('isArchived', ''),
                    'Multiplier Name': config.get('multiplierName', ''),
                }

                if app_id:
                    detail_url = f"{base_url}/api/v2/applications/{app_id}"
                    try:
                        detail_resp = requests.get(
                            detail_url, headers=headers, verify=False, timeout=30,
                        )
                        if detail_resp.status_code == 200:
                            details = detail_resp.json()
                            for key, value in details.items():
                                if key in SKIP_DETAIL_KEYS:
                                    continue
                                if key == 'params' and isinstance(value, dict):
                                    _flatten_params(row, extra_fields, value)
                                    continue
                                if isinstance(value, (dict, list)):
                                    value = json.dumps(value)
                                row[key] = value
                                extra_fields.add(key)
                        else:
                            logger.warning(
                                "Failed to fetch details for app %s (HTTP %d)",
                                app_id, detail_resp.status_code
                            )
                    except requests.exceptions.Timeout:
                        logger.warning("Timeout fetching details for app %s", app_id)
                    except requests.exceptions.RequestException as e:
                        logger.warning("Request error fetching details for app %s: %s", app_id, e)
                    except Exception as e:
                        logger.warning("Unexpected error fetching details for app %s: %s", app_id, e)

                rows.append(row)
                processed += 1
                if processed % 10 == 0 or processed == total_configs:
                    _report(f"Processing applications... {processed}/{total_configs}")

    # ------------------------------------------------------------------
    # Step 4 – Deduplicate by (Application Name, Version)
    # ------------------------------------------------------------------
    # Each (app, version) may have a non-Boost (default) variant and a Boost
    # variant, each with its own mapping ID. We keep ONE row per (app, version)
    # whose primary 'ID' is the non-Boost (default) mapping, and stash the Boost
    # variant's mapping in a separate 'Boost ID' column. This lets the app
    # default to non-Boost while still supporting an explicit Boost toggle.
    groups = {}
    order = []
    for row in rows:
        key = (row['Application Name'], row['Version'])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(row)

    deduped = []
    for key in order:
        variants = groups[key]
        non_boost = next(
            (r for r in variants if r.get('Multiplier Name', '') != 'Boost'), None)
        boost = next(
            (r for r in variants if r.get('Multiplier Name', '') == 'Boost'), None)

        # Primary row is the non-Boost variant when available, else the Boost row.
        primary = non_boost if non_boost is not None else boost
        if primary is None:
            continue
        if boost is not None:
            primary['Boost ID'] = boost.get('ID', '')
        deduped.append(primary)

    rows = deduped
    _report(f"Deduplicated to {len(rows)} rows.")

    # ------------------------------------------------------------------
    # Step 5 – Build column order and write CSV
    # ------------------------------------------------------------------
    extra_fields -= EXCLUDED_COLUMNS

    param_fields_preamp = sorted(f for f in extra_fields if f.startswith('Param - Preamp') or f.startswith('Param - Pre'))
    param_fields_amp = sorted(f for f in extra_fields if f.startswith('Param - Amp') and f not in param_fields_preamp)
    param_fields_seq = sorted(f for f in extra_fields if f.startswith('Param - Seq'))
    param_fields_analysis = sorted(f for f in extra_fields if f.startswith('Param - Analysis'))
    param_fields_other = sorted(
        f for f in extra_fields
        if f.startswith('Param')
        and f not in param_fields_preamp
        and f not in param_fields_amp
        and f not in param_fields_seq
        and f not in param_fields_analysis
    )
    other_fields = sorted(f for f in extra_fields if not f.startswith('Param'))

    all_fields = (
        BASE_FIELDS + other_fields
        + param_fields_preamp + param_fields_amp
        + param_fields_seq + param_fields_analysis
        + param_fields_other
    )

    try:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=all_fields, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(rows)
        _report(f"Wrote {len(rows)} rows to {os.path.basename(output_path)}.")
        return True, f"Successfully downloaded {len(rows)} applications."
    except Exception as e:
        return False, f"Error writing CSV: {e}"
