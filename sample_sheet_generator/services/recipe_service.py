"""
Sequencing Recipe Service
=========================
Read access to Ultima Genomics sequencing recipes stored in SampleDB via the
SampleDB REST API (``/api/v2/seq-recipes``), plus a password-protected
archive/unarchive toggle.

Used by the Recipe Viewer tab to list and view sequencing recipes. By design
this module is **read-only** except for :func:`toggle_archive`, which performs
the only write operation (PUT) and is gated in the UI behind a password
re-entry prompt.

This module contains no Tkinter imports; it is pure service logic so it can be
unit-tested and called from a background thread. Authentication is delegated to
``samplesheet_registration_service.authenticate`` to avoid duplicating the UMA
sign-in flow.

Author: Nika Iremadze
"""

import logging
import pathlib

import requests
import urllib3

from .samplesheet_registration_service import authenticate

logger = logging.getLogger(__name__)

# Suppress InsecureRequestWarning for self-signed certs (SampleDB uses one).
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _build_headers(token):
    return {
        "Authorization": token,
        "Content-Type": "application/json",
    }


def list_recipes(base_url, token):
    """
    Fetch all currently installed sequencing recipes from SampleDB.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.

    Returns:
        tuple: (recipes: list|None, error: str|None). On success ``recipes`` is
        a list of recipe dicts and ``error`` is None.
    """
    base_url = (base_url or "").rstrip("/")
    url = f"{base_url}/api/v2/seq-recipes"

    try:
        resp = requests.get(
            url, headers=_build_headers(token), verify=False, timeout=60
        )
    except requests.exceptions.RequestException as e:
        return None, f"Error fetching sequencing recipes: {e}"

    if resp.status_code != 200:
        return None, (
            f"Failed to fetch sequencing recipes (HTTP {resp.status_code}): "
            f"{resp.text}"
        )

    try:
        data = resp.json()
    except ValueError:
        return None, "Could not parse the sequencing recipe response."

    if isinstance(data, list):
        return data, None
    if isinstance(data, dict):
        # Defensive: some deployments may wrap the list.
        recipes = data.get("recipes") or data.get("data") or []
        return recipes, None

    return [], None


def list_recipes_with_login(base_url, email, password, progress_callback=None):
    """
    Authenticate, then fetch all sequencing recipes in one call.

    A convenience wrapper for the Recipe Viewer's "Connect" action that combines
    :func:`authenticate` and :func:`list_recipes`.

    Args:
        base_url: Base URL for the SMDB API.
        email: UMA account email address.
        password: UMA account password.
        progress_callback: Optional callable(message: str) for status updates.

    Returns:
        tuple: (recipes: list|None, token: str|None, error: str|None).
    """
    def _report(msg):
        if progress_callback:
            progress_callback(msg)

    _report("Authenticating with SampleDB...")
    token, error = authenticate(base_url, email, password)
    if error:
        return None, None, error

    _report("Fetching sequencing recipes...")
    recipes, error = list_recipes(base_url, token)
    if error:
        return None, token, error

    return recipes, token, None


def get_recipe(base_url, token, name):
    """
    Fetch a single sequencing recipe by name.

    Args:
        base_url: Base URL for the SMDB API.
        token: JWT obtained from :func:`authenticate`.
        name: Exact name of the sequencing recipe to retrieve.

    Returns:
        tuple: (recipe: dict|None, error: str|None). On success ``recipe`` is
        the recipe dict and ``error`` is None.
    """
    base_url = (base_url or "").rstrip("/")
    url = f"{base_url}/api/v2/seq-recipes"

    try:
        resp = requests.get(
            url, headers=_build_headers(token), params={"name": name},
            verify=False, timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return None, f"Error fetching sequencing recipe: {e}"

    if resp.status_code != 200:
        return None, (
            f"Failed to fetch sequencing recipe (HTTP {resp.status_code}): "
            f"{resp.text}"
        )

    try:
        recipes = resp.json()
    except ValueError:
        return None, "Could not parse the sequencing recipe response."

    if not recipes:
        return None, f"No sequencing recipe found with name '{name}'."

    if isinstance(recipes, list):
        return recipes[0], None
    if isinstance(recipes, dict):
        return recipes, None

    return None, "Unexpected sequencing recipe response format."


def toggle_archive(base_url, email, password, name, progress_callback=None):
    """
    Authenticate and flip the archive state of a sequencing recipe (PUT).

    This is the only write operation in this module. The UI gates it behind a
    password re-entry prompt; the password is therefore passed in fresh here and
    a new token is obtained for the operation.

    Args:
        base_url: Base URL for the SMDB API.
        email: UMA account email address.
        password: UMA account password (re-entered by the user to confirm).
        name: Exact name of the sequencing recipe to toggle.
        progress_callback: Optional callable(message: str) for status updates.

    Returns:
        tuple: (new_archived: bool|None, error: str|None). On success
        ``new_archived`` is the recipe's new archive state and ``error`` is None.
    """
    def _report(msg):
        if progress_callback:
            progress_callback(msg)

    base_url = (base_url or "").rstrip("/")

    _report("Authenticating with SampleDB...")
    token, auth_error = authenticate(base_url, email, password)
    if auth_error:
        return None, auth_error

    _report("Fetching current recipe state...")
    recipe, get_error = get_recipe(base_url, token, name)
    if get_error:
        return None, get_error

    is_archived = recipe.get("isArchived", False)
    url = f"{base_url}/api/v2/seq-recipes"

    _report("Updating archive state...")
    try:
        resp = requests.put(
            url,
            headers=_build_headers(token),
            json={**recipe, "isArchived": not is_archived},
            verify=False,
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        return None, f"Error updating sequencing recipe: {e}"

    if resp.status_code not in (200, 201):
        return None, (
            f"Failed to update sequencing recipe (HTTP {resp.status_code}): "
            f"{resp.text}"
        )

    return (not is_archived), None


def parse_recipe_txt(path):
    """Parse a tab-separated recipe ``.txt`` file (same format as export).

    Expected format (header row + data rows, tab-separated)::

        Number_Of_Cycles\tFlow_Order\tFlow_Protocol
        1\tT\t[...]
        8\tTGCA\t[...]

    Args:
        path: Path to the ``.txt`` file to parse.

    Returns:
        tuple: (recipe: dict|None, error: str|None). On success ``recipe`` is a
        synthetic recipe dict with ``name``, ``isArchived`` and ``rows`` keys.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            raw_lines = fh.read().splitlines()
    except OSError as exc:
        return None, f"Could not read file:\n{exc}"

    lines = [l for l in raw_lines if l.strip()]
    if not lines:
        return None, "The file is empty."

    header_fields = [f.strip().lower() for f in lines[0].split("\t")]
    required = {"number_of_cycles", "flow_order", "flow_protocol"}
    if not required.issubset(set(header_fields)):
        missing = required - set(header_fields)
        return None, (
            f"Missing required column(s): {', '.join(sorted(missing))}.\n\n"
            f"Expected a tab-separated header:\n"
            f"  Number_Of_Cycles\tFlow_Order\tFlow_Protocol"
        )

    col_idx = {field: header_fields.index(field) for field in required}
    rows = []
    for line_num, line in enumerate(lines[1:], start=2):
        parts = line.split("\t")
        if len(parts) < 3:
            return None, (
                f"Line {line_num} has fewer than 3 tab-separated columns:\n  {line!r}"
            )
        cycles_raw = parts[col_idx["number_of_cycles"]].strip()
        try:
            cycles = int(cycles_raw)
        except ValueError:
            return None, (
                f"Line {line_num}: Number_Of_Cycles must be an integer, "
                f"got {cycles_raw!r}"
            )
        rows.append({
            "numberOfCycles": cycles,
            "flowOrder": parts[col_idx["flow_order"]].strip(),
            "flowProtocol": parts[col_idx["flow_protocol"]].strip(),
        })

    if not rows:
        return None, "The file contains a header but no data rows."

    recipe = {
        "name": pathlib.Path(path).stem,
        "isArchived": False,
        "rows": rows,
    }
    return recipe, None


def build_recipe_txt(recipe, rows):
    """Build the tab-separated ``.txt`` export contents for a recipe.

    Args:
        recipe: The recipe dict (used for its ``name`` in the fallback dump).
        rows: Extracted rows (from
            ``recipe_classification.extract_recipe_rows``) or None.

    Returns:
        str: The full file contents to write.
    """
    import json

    lines = []
    if rows:
        lines.append("Number_Of_Cycles\tFlow_Order\tFlow_Protocol")
        for r in rows:
            lines.append(
                f"{r['numberOfCycles']}\t{r['flowOrder']}\t{r['flowProtocol']}"
            )
    else:
        # Fallback: key-value dump when no tabular rows were found.
        name = recipe.get("name", "recipe")
        lines.append(f"Sequencing Recipe: {name}")
        lines.append("=" * 60)
        for key, value in recipe.items():
            if isinstance(value, (dict, list)):
                formatted = json.dumps(value, indent=4)
                lines.append(f"\n{key}:")
                for sub in formatted.splitlines():
                    lines.append(f"  {sub}")
            else:
                lines.append(f"{key}: {value}")

    return "\n".join(lines)
