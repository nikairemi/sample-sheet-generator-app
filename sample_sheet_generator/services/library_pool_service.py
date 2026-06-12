"""
Library Pool Service
====================
Read-only access to library pools (registered sample sheets) stored in
SampleDB via the SampleDB REST API (GET /api/v3/lib-pools).

Used by the Sample Sheet Viewer to list registered library pools and to fetch
the full detail (including samples) of a single pool.

This module contains no Tkinter imports; it is pure service logic so it can be
unit-tested and called from a background thread. Authentication is delegated to
``samplesheet_registration_service.authenticate`` to avoid duplicating the UMA
sign-in flow.

Author: Nika Iremadze
"""

import json
import logging
from urllib.parse import quote

import requests
import urllib3

from .samplesheet_registration_service import authenticate

logger = logging.getLogger(__name__)

# Suppress InsecureRequestWarning for self-signed certs (SampleDB uses one).
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def fetch_library_pools(base_url, token, *, page_number=1, page_size=50,
                        library_pool=None, library_tube_barcode=None,
                        is_seqed=None, is_analyzed=None):
    """
    Fetch a page of registered library pools from SampleDB.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        page_number: 1-based page number to retrieve.
        page_size: Number of records per page.
        library_pool: Optional exact library pool name filter.
        library_tube_barcode: Optional library tube barcode filter.
        is_seqed: Optional bool; filter pools that are/aren't sequenced.
        is_analyzed: Optional bool; filter pools that are/aren't analyzed.

    Returns:
        tuple: (result: dict|None, error: str|None). On success ``result`` is a
        ``{'total': int, 'pools': [..]}`` dict and ``error`` is None.
    """
    base_url = (base_url or '').rstrip('/')

    params = {
        'pageNumber': page_number,
        'pageSize': page_size,
    }
    if library_pool:
        params['libraryPool'] = library_pool
    if library_tube_barcode:
        params['libraryTubeBarcode'] = library_tube_barcode
    if is_seqed is not None:
        params['isSeqed'] = 'true' if is_seqed else 'false'
    if is_analyzed is not None:
        params['isAnalyzed'] = 'true' if is_analyzed else 'false'

    url = f"{base_url}/api/v3/lib-pools"

    try:
        resp = requests.get(
            url,
            headers={'Authorization': token},
            params=params,
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return None, f"Error fetching library pools: {e}"

    if resp.status_code != 200:
        return None, (
            f"Failed to fetch library pools (HTTP {resp.status_code}): "
            f"{resp.text}"
        )

    try:
        data = resp.json()
    except ValueError:
        return None, "Could not parse the library pool response."

    # The endpoint returns a LibraryPoolResponse: {total, pools: [...]}.
    if isinstance(data, dict):
        pools = data.get('pools') or []
        total = data.get('total')
        if not isinstance(total, int):
            total = len(pools)
        return {'total': total, 'pools': pools}, None

    # Defensive: some deployments may return a bare list.
    if isinstance(data, list):
        return {'total': len(data), 'pools': data}, None

    return {'total': 0, 'pools': []}, None


def fetch_pool_detail(base_url, token, library_pool_name):
    """
    Fetch the full detail (including samples) of a single library pool.

    Uses the ``full=true`` query parameter, which returns all data associated
    with a single library pool (samples, run, and global attributes).

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        library_pool_name: Exact name of the library pool to retrieve.

    Returns:
        tuple: (pool: dict|None, error: str|None). On success ``pool`` is the
        full library pool dict and ``error`` is None.
    """
    base_url = (base_url or '').rstrip('/')
    url = (
        f"{base_url}/api/v3/lib-pools"
        f"?full=true&libraryPool={quote(library_pool_name)}"
    )

    try:
        resp = requests.get(
            url,
            headers={'Authorization': token},
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return None, f"Error fetching library pool detail: {e}"

    if resp.status_code != 200:
        return None, (
            f"Failed to fetch library pool detail (HTTP {resp.status_code}): "
            f"{resp.text}"
        )

    try:
        data = resp.json()
    except ValueError:
        return None, "Could not parse the library pool detail response."

    # With full=true the API returns a single library pool. Depending on the
    # deployment this may be the bare pool object or wrapped in a
    # LibraryPoolResponse ({total, pools: [pool]}).
    if isinstance(data, dict):
        if 'pools' in data:
            pools = data.get('pools') or []
            if not pools:
                return None, (
                    f"No library pool named '{library_pool_name}' was found."
                )
            return pools[0], None
        return data, None

    if isinstance(data, list):
        if not data:
            return None, (
                f"No library pool named '{library_pool_name}' was found."
            )
        return data[0], None

    return None, "Unexpected library pool detail response format."


def parse_sample_sheet(base_url, token, sheet_name):
    """
    Parse an uploaded ("New") sample sheet by filename.

    SampleDB has no endpoint to *list* uploaded sample sheets; they only appear
    in ``/api/v3/lib-pools`` once registered (a library tube barcode is added).
    This fetches a single uploaded sheet by its filename via
    ``GET /api/v2/sample-sheets/{name}/parse``, returning it as a library pool
    (samples + global attributes) so it can be viewed or copied to the
    generator.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        sheet_name: The sample sheet filename without its extension (e.g. for
            ``SQM123.csv`` pass ``SQM123``).

    Returns:
        tuple: (pool: dict|None, error: str|None). On success ``pool`` is the
        parsed library pool dict and ``error`` is None.
    """
    base_url = (base_url or '').rstrip('/')

    name = (sheet_name or '').strip()
    # Tolerate a pasted ".csv" (or other) extension.
    if '.' in name:
        name = name.rsplit('.', 1)[0]
    if not name:
        return None, "Please enter the sample sheet filename to look up."

    url = f"{base_url}/api/v2/sample-sheets/{quote(name)}/parse"

    try:
        resp = requests.get(
            url,
            headers={'Authorization': token},
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return None, f"Error parsing sample sheet: {e}"

    if resp.status_code == 404:
        return None, f"No uploaded sample sheet named '{name}' was found."

    if resp.status_code != 200:
        return None, (
            f"Failed to parse sample sheet (HTTP {resp.status_code}): "
            f"{resp.text}"
        )

    try:
        data = resp.json()
    except ValueError:
        return None, "Could not parse the sample sheet response."

    if isinstance(data, dict):
        return data, None

    return None, "Unexpected sample sheet response format."


def register_library_pool(base_url, token, pool):
    """
    Register a parsed ("New") sample sheet as a library pool (POST
    /api/v3/lib-pools).

    An uploaded sample sheet remains "New" until it is registered by adding a
    barcode (e.g. a library tube barcode). This takes the pool object returned
    by :func:`parse_sample_sheet` (already in API format), with the barcode
    fields filled in, and creates the library pool.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        pool: The library pool dict to register (must include ``libraryPool``
            and at least one barcode field).

    Returns:
        tuple: (success: bool, error: str|None). On success ``error`` is None.
    """
    base_url = (base_url or '').rstrip('/')

    if not isinstance(pool, dict):
        return False, "Invalid library pool payload."
    if not (pool.get('libraryPool') or '').strip():
        return False, "Cannot register: the library pool name is missing."

    url = f"{base_url}/api/v3/lib-pools"

    try:
        resp = requests.post(
            url,
            headers={
                'Authorization': token,
                'Content-Type': 'application/json',
            },
            data=json.dumps(pool),
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return False, f"Error registering library pool: {e}"

    if resp.status_code in (200, 201):
        return True, None

    return False, (
        f"Failed to register library pool (HTTP {resp.status_code}): "
        f"{resp.text}"
    )


def update_library_pool(base_url, token, pool):
    """
    Update an existing library pool (PUT /api/v3/lib-pools).

    Follows the documented update workflow: take the full library pool object
    previously fetched with ``full=true``, apply edits, and send it back. The
    ``libraryPool`` name cannot be changed and ``id`` is required.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        pool: The full library pool dict to persist (including ``id`` and
            ``libraryPool``).

    Returns:
        tuple: (success: bool, error: str|None). On success ``error`` is None.
    """
    base_url = (base_url or '').rstrip('/')

    if not isinstance(pool, dict):
        return False, "Invalid library pool payload."
    if pool.get('id') is None:
        return False, "Cannot update: the library pool is missing its 'id'."
    if not (pool.get('libraryPool') or '').strip():
        return False, "Cannot update: the library pool name is missing."

    url = f"{base_url}/api/v3/lib-pools"

    try:
        resp = requests.put(
            url,
            headers={
                'Authorization': token,
                'Content-Type': 'application/json',
            },
            data=json.dumps(pool),
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return False, f"Error updating library pool: {e}"

    if resp.status_code in (200, 201):
        return True, None

    return False, (
        f"Failed to update library pool (HTTP {resp.status_code}): {resp.text}"
    )



def fetch_library_pools_with_login(base_url, email, password, *,
                                   progress_callback=None, **kwargs):
    """
    Authenticate, then fetch a page of library pools in one call.

    A convenience wrapper for the viewer's "Connect" action that combines
    :func:`authenticate` and :func:`fetch_library_pools`.

    Args:
        base_url: Base URL for the SMDB API.
        email: UMA account email address.
        password: UMA account password.
        progress_callback: Optional callable(message: str) for status updates.
        **kwargs: Forwarded to :func:`fetch_library_pools` (page_number, etc.).

    Returns:
        tuple: (result: dict|None, token: str|None, error: str|None).
    """
    def _report(msg):
        if progress_callback:
            progress_callback(msg)

    _report("Authenticating with SampleDB...")
    token, error = authenticate(base_url, email, password)
    if error:
        return None, None, error

    _report("Fetching library pools...")
    result, error = fetch_library_pools(base_url, token, **kwargs)
    if error:
        return None, token, error

    return result, token, None
