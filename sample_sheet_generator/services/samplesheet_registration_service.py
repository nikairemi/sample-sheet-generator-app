"""
Sample Sheet Registration Service
=================================
Registers a generated sample sheet with SampleDB as a Library Pool via the
SampleDB REST API (POST /api/v3/lib-pools).

Workflow:
  1. Authenticate via the UMA/SMDB sign-in API to obtain a JWT token.
  2. (Optional) Check whether a library pool with the same name already exists
     (GET /api/v3/lib-pools?libraryPool=...).
  3. Build the LibraryPool payload from the app's global data and samples.
  4. Create the library pool (POST /api/v3/lib-pools).

This module contains no Tkinter imports; it is pure service logic so it can be
unit-tested and called from a background thread.

Author: Nika Iremadze
"""

import json
import logging
import re
from urllib.parse import quote

import requests
import urllib3

from ..constants import (
    COL_SAMPLE_ID,
    COL_LIBRARY_NAME,
    COL_BARCODE_NUM,
    COL_BARCODE_SEQ,
    COL_APP_TYPE,
    GLOBAL_DESTINATION,
    GLOBAL_CR0ID,
)

logger = logging.getLogger(__name__)

# Suppress InsecureRequestWarning for self-signed certs (SampleDB uses one).
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# UMA authentication endpoint. Authentication is handled by the UMA service,
# which is separate from the SMDB host used for data calls. This mirrors the
# working smdb_downloader flow.
UMA_SIGNIN_URL = "https://uma.app.ultimagen.com/api/auth/signin"

# Optional per-sample fields recognised by the SampleDB Sample schema.
# Keys are the API field names; values are the sample-dict column names.
OPTIONAL_SAMPLE_FIELDS = {
    'application_type': COL_APP_TYPE,
    'material': 'material',
    'alignment': 'alignment',
    'output_type': 'output_type',
    'secondary_analysis': 'secondary_analysis',
}


def _parse_library_name(name):
    """Split a library name into (prefix, number) or (name, None)."""
    match = re.match(r'^(.*?)(\d+)$', name)
    if match:
        return match.group(1), int(match.group(2))
    return name, None


def compact_library_names(names):
    """
    Compact a list of library names into ranges of consecutive numbers.

    Example: ['L1250', 'L1251', 'L1252', 'L1260'] -> 'L1250-L1252_L1260'.
    Names that do not end in a number, or are non-consecutive, are listed
    individually. Order is preserved; duplicates are removed.
    """
    seen = set()
    ordered = []
    for name in names:
        clean = (name or '').strip()
        if clean and clean not in seen:
            seen.add(clean)
            ordered.append(clean)

    if not ordered:
        return ''

    runs = []  # each run: {'first', 'last', 'prefix', 'num'}
    for name in ordered:
        prefix, num = _parse_library_name(name)
        if runs:
            last = runs[-1]
            if (num is not None and last['num'] is not None
                    and prefix == last['prefix'] and num == last['num'] + 1):
                last['last'] = name
                last['num'] = num
                continue
        runs.append({'first': name, 'last': name, 'prefix': prefix, 'num': num})

    parts = []
    for run in runs:
        if run['first'] == run['last']:
            parts.append(run['first'])
        else:
            parts.append(f"{run['first']}-{run['last']}")
    return '_'.join(parts)


def build_library_pool_name(global_data, samples):
    """
    Build a suggested library pool name from the CR0ID (if present) and a
    compacted list of library names.

    Example: CR0ID 'CR0-679' + libraries L1250..L1255 -> 'CR0-679_L1250-L1255'.
    Returns an empty string if neither a CR0ID nor library names are available.
    """
    compact = compact_library_names(
        [s.get(COL_LIBRARY_NAME, '') for s in (samples or [])])
    cr0id = ((global_data or {}).get(GLOBAL_CR0ID) or '').strip()
    parts = [p for p in (cr0id, compact) if p]
    return '_'.join(parts)


def authenticate(base_url, email, password):
    """
    Authenticate with UMA/SMDB and return a JWT token.

    Args:
        base_url: Base URL for the SMDB API. Unused for sign-in (UMA handles
            authentication on its own host); kept for signature symmetry.
        email: UMA account email address.
        password: UMA account password.

    Returns:
        tuple: (token: str|None, error: str|None). On success ``error`` is None.
    """
    payload = json.dumps({
        "email": email,
        "password": password,
        "headless": True,
    })

    try:
        resp = requests.post(
            UMA_SIGNIN_URL,
            headers={'Content-Type': 'application/json'},
            data=payload,
            verify=False,
            timeout=30,
        )
    except requests.exceptions.RequestException as e:
        return None, f"Authentication error: {e}"

    if resp.status_code != 200:
        return None, f"Authentication failed (HTTP {resp.status_code}): {resp.text}"

    try:
        token = resp.json().get('token', resp.text.strip())
    except ValueError:
        token = resp.text.strip()

    if not token:
        return None, "Authentication succeeded but no token was returned."

    return token, None


def check_existing_pool(base_url, token, library_pool_name):
    """
    Check whether a library pool with the given name already exists.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        library_pool_name: The library pool name to look up.

    Returns:
        tuple: (exists: bool, error: str|None). ``exists`` is False when the
        check could not be completed (``error`` will be set in that case).
    """
    base_url = (base_url or '').rstrip('/')
    url = f"{base_url}/api/v3/lib-pools?libraryPool={quote(library_pool_name)}"

    try:
        resp = requests.get(
            url,
            headers={'Authorization': token},
            verify=False,
            timeout=30,
        )
    except requests.exceptions.RequestException as e:
        return False, f"Error checking for existing pool: {e}"

    if resp.status_code != 200:
        return False, (
            f"Failed to check existing pools (HTTP {resp.status_code}): {resp.text}"
        )

    try:
        data = resp.json()
    except ValueError:
        return False, "Could not parse response from existing-pool check."

    # The endpoint returns a LibraryPoolResponse: {total, pools: [...]}.
    if isinstance(data, dict):
        total = data.get('total')
        if isinstance(total, int):
            return total > 0, None
        pools = data.get('pools') or []
        return len(pools) > 0, None

    # Defensive: some deployments may return a bare list.
    if isinstance(data, list):
        return len(data) > 0, None

    return False, None


def build_payload(library_pool_name, application_mapping_id, max_flag,
                  global_data, samples, library_tube_barcode=None):
    """
    Build the LibraryPool request body for POST /api/v3/lib-pools.

    Args:
        library_pool_name: Name of the library pool (typically the file stem).
        application_mapping_id: SMDB application mapping ID (int or numeric str).
        max_flag: Whether the pool uses Max.
        global_data: The ``[Global]`` dict from GlobalSection.get_global_data().
        samples: List of sample dicts (keyed by column name).
        library_tube_barcode: Optional library tube barcode.

    Returns:
        dict: The JSON-serialisable request body.
    """
    api_samples = []
    for sample in samples:
        sample_id = (sample.get(COL_SAMPLE_ID) or '').strip()
        library_name = (sample.get(COL_LIBRARY_NAME) or '').strip()
        name = f"{sample_id}@{library_name}" if library_name else sample_id

        api_sample = {
            'name': name,
            'indexId': (sample.get(COL_BARCODE_NUM) or '').strip(),
            'indexSequence': (sample.get(COL_BARCODE_SEQ) or '').strip(),
        }

        # Map any recognised optional columns that are present and non-empty.
        for api_field, column in OPTIONAL_SAMPLE_FIELDS.items():
            value = sample.get(column)
            if value is not None and str(value).strip() != '':
                api_sample[api_field] = str(value).strip()

        # The Sample schema requires application_type; default to empty string
        # and let the API validate when no column supplies it.
        api_sample.setdefault('application_type', '')

        api_samples.append(api_sample)

    global_attributes = {}
    destination = (global_data or {}).get(GLOBAL_DESTINATION)
    if destination:
        global_attributes['destinationTag'] = destination

    payload = {
        'libraryPool': library_pool_name,
        'applicationMappingId': int(application_mapping_id),
        'max': bool(max_flag),
        'samples': api_samples,
        'globalAttributes': global_attributes,
    }

    if library_tube_barcode:
        payload['libraryTubeBarcode'] = library_tube_barcode

    return payload


def register_library_pool(base_url, email, password, payload,
                          progress_callback=None, check_duplicate=True):
    """
    Authenticate and register a library pool with SampleDB.

    Args:
        base_url: Base URL for the SMDB API.
        email: UMA account email address.
        password: UMA account password.
        payload: The request body built by :func:`build_payload`.
        progress_callback: Optional callable(message: str) for status updates.
        check_duplicate: If True, fail early when a pool with the same name
            already exists.

    Returns:
        tuple: (success: bool, message: str)
    """
    def _report(msg):
        if progress_callback:
            progress_callback(msg)

    base_url = (base_url or '').rstrip('/')

    _report("Authenticating with SampleDB...")
    token, error = authenticate(base_url, email, password)
    if error:
        return False, error
    _report("Authentication successful.")

    pool_name = payload.get('libraryPool', '')
    if check_duplicate:
        _report("Checking for an existing library pool...")
        exists, check_error = check_existing_pool(base_url, token, pool_name)
        if check_error:
            logger.warning("Existing-pool check failed: %s", check_error)
        elif exists:
            return False, (
                f"A library pool named '{pool_name}' already exists in SampleDB. "
                "The library pool name cannot be changed after registration."
            )

    _report("Registering library pool...")
    url = f"{base_url}/api/v3/lib-pools"
    try:
        resp = requests.post(
            url,
            headers={
                'Authorization': token,
                'Content-Type': 'application/json',
            },
            data=json.dumps(payload),
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return False, f"Error registering library pool: {e}"

    if resp.status_code in (200, 201):
        _report("Registration successful.")
        return True, (
            f"Successfully registered '{pool_name}' "
            f"with {len(payload.get('samples', []))} samples."
        )

    return False, (
        f"Registration failed (HTTP {resp.status_code}): {resp.text}"
    )


def upload_sample_sheet(base_url, email, password, file_path,
                        progress_callback=None):
    """
    Authenticate and upload a sample sheet CSV file to SampleDB.

    An uploaded sample sheet appears as a "New" sample sheet in SampleDB until a
    library tube barcode is associated with it (at which point it becomes a
    registered library pool). Use this path when no tube barcode is available.

    Args:
        base_url: Base URL for the SMDB API.
        email: UMA account email address.
        password: UMA account password.
        file_path: Path to the CSV file to upload. The file's basename is used
            as the sample sheet name in SampleDB.
        progress_callback: Optional callable(message: str) for status updates.

    Returns:
        tuple: (success: bool, message: str)
    """
    import os

    def _report(msg):
        if progress_callback:
            progress_callback(msg)

    base_url = (base_url or '').rstrip('/')

    _report("Authenticating with SampleDB...")
    token, error = authenticate(base_url, email, password)
    if error:
        return False, error
    _report("Authentication successful.")

    filename = os.path.basename(file_path)
    _report("Uploading sample sheet...")
    url = f"{base_url}/api/v2/sample-sheets/upload"
    try:
        with open(file_path, 'rb') as f:
            files = {'file': (filename, f, 'text/csv')}
            resp = requests.post(
                url,
                headers={'Authorization': token},
                files=files,
                verify=False,
                timeout=60,
            )
    except OSError as e:
        return False, f"Error reading sample sheet file: {e}"
    except requests.exceptions.RequestException as e:
        return False, f"Error uploading sample sheet: {e}"

    if resp.status_code in (200, 201):
        _report("Upload successful.")
        return True, (
            f"Successfully uploaded '{filename}' as a new sample sheet. "
            "It will appear as 'New' in SampleDB until a library tube barcode "
            "is added."
        )

    return False, (
        f"Upload failed (HTTP {resp.status_code}): {resp.text}"
    )

