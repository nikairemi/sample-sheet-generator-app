"""
Recipe Classification Service
=============================
Pure logic for parsing and classifying Ultima Genomics sequencing recipes.

Given a recipe dict (as returned by the SampleDB ``/api/v2/seq-recipes`` API)
or a parsed ``.txt`` file, this module extracts the recipe's flow-protocol rows
and classifies the recipe structure (Standard vs. Differential Polish),
detecting the sequencing platform and the adapter ("dark skip") sequence.

This module contains no Tkinter imports; it is pure service logic so it can be
unit-tested and called from a background thread.

Author: Nika Iremadze
"""

import json
import re

# Known adapter sequences for "dark skip" classification.
KNOWN_ADAPTERS = {
    "ACACTCTTTCCCTACACGACGCTCTTCCGATC": "tsR1 (Full, 32 bp)",
    "CACTCTTTCCCTACACGACGCTCTTCCGATC": "tsR1 (v1, 31 bp)",
    "CACTCTTTCCCTACACGACGCTCTTCCGA": "tsR1 (v2, 29 bp)",
    "CACTCTTTCCCTACACGACGA": "TAPS tsR1 (21 bp)",
    "CTACACGACGCTCTTCCGATC": "trR1 (21 bp)",
    "CTACACGACGCTCTCGATC": "trR1 (not 1for1, 19bp)",
    "TCGTCGGCAGCGTCAGATGTGTATAAGAGACAG": "nxR1 (33 bp)",
    "GTGACTGAGTCAGACGTGTGCTCTCGATC": "tsR2 (29bp)",
}

# Row type -> display color (hex) for the recipe table.
ROW_TYPE_COLORS = {
    "init": "#0055CC",
    "imaging": "#000000",
    "dark_skip": "#888888",
    "polish_dark_skip": "#CC6600",
}

# Row type -> human-readable label.
ROW_TYPE_LABELS = {
    "init": "Bright Start",
    "imaging": "Imaging",
    "dark_skip": "Dark Skip",
    "polish_dark_skip": "Polish Dark Skip",
}


def protocol_to_str(value) -> str:
    """Flatten a Flow_Protocol value into the full protocol string.

    The API may return a protocol as a plain string, a list of step
    strings/objects, or a dict. Lists are joined so the *entire* protocol
    is preserved (not just the first step), dicts are JSON-encoded, and
    everything else is stringified.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return " ".join(protocol_to_str(v) for v in value if v not in (None, ""))
    if isinstance(value, dict):
        return json.dumps(value, separators=(", ", ": "))
    return str(value)


def extract_recipe_rows(recipe: dict) -> list[dict] | None:
    """Try to find the recipe table data from the API response.

    Looks for:
    1) A field whose value is a list of dicts with cycle/flow keys
    2) A field whose value is a tab-separated text blob
    Returns a list of dicts with keys: numberOfCycles, flowOrder, flowProtocol
    or None if not found.
    """
    cycle_keys = {"numberOfCycles", "number_of_cycles", "Number_Of_Cycles", "cycles"}
    flow_order_keys = {"flowOrder", "flow_order", "Flow_Order"}
    protocol_keys = {"flowProtocol", "flow_protocol", "Flow_Protocol", "protocol"}

    def _match_keys(d: dict):
        dk = set(d.keys())
        c = dk & cycle_keys
        f = dk & flow_order_keys
        p = dk & protocol_keys
        if c and f and p:
            # Prefer a dedicated flow-protocol key over the generic
            # "protocol" key, which may only hold a partial value.
            protocol_priority = ["flowProtocol", "flow_protocol", "Flow_Protocol", "protocol"]
            pk = next((k for k in protocol_priority if k in p), next(iter(p)))
            return next(iter(c)), next(iter(f)), pk
        return None

    # Strategy 1: list of dicts
    for val in recipe.values():
        if isinstance(val, list) and len(val) > 0 and isinstance(val[0], dict):
            m = _match_keys(val[0])
            if m:
                ck, fk, pk = m
                return [
                    {"numberOfCycles": r.get(ck, ""), "flowOrder": r.get(fk, ""), "flowProtocol": protocol_to_str(r.get(pk, ""))}
                    for r in val
                ]

    # Strategy 2: tab-separated text blob
    for val in recipe.values():
        if isinstance(val, str) and "\t" in val and ("Flow_Order" in val or "flowOrder" in val):
            lines = val.strip().splitlines()
            if len(lines) < 2:
                continue
            header = lines[0].split("\t")
            header_lower = [h.strip().lower().replace("_", "") for h in header]
            ci = fi = pi = None
            for i, h in enumerate(header_lower):
                if h in ("numberofcycles", "cycles"):
                    ci = i
                elif h in ("floworder",):
                    fi = i
                elif h in ("flowprotocol", "protocol"):
                    pi = i
            if ci is not None and fi is not None and pi is not None:
                rows = []
                for line in lines[1:]:
                    if not line.strip():
                        continue
                    parts = line.split("\t")
                    rows.append({
                        "numberOfCycles": parts[ci].strip() if ci < len(parts) else "",
                        "flowOrder": parts[fi].strip() if fi < len(parts) else "",
                        "flowProtocol": parts[pi].strip() if pi < len(parts) else "",
                    })
                return rows

    return None


def _classify_row(protocol: str) -> str:
    """Classify a single recipe row by its Flow_Protocol content.

    Returns one of: 'init', 'imaging', 'dark_skip', 'polish_dark_skip'
    """
    has_wash_once = "Wash_Once" in protocol
    has_img = "[0rpm]img" in protocol
    has_cleave = "Cleave" in protocol
    nuc_minus_count = len(re.findall(r"\bNuc-", protocol))
    has_nuc_labeled = bool(re.search(r"\bNuc,", protocol))

    if has_wash_once:
        return "init"
    if has_img and (has_cleave or has_nuc_labeled):
        return "imaging"
    if nuc_minus_count >= 3 and not has_img and not has_cleave:
        return "polish_dark_skip"
    if nuc_minus_count >= 2 and not has_img and not has_cleave:
        return "dark_skip"
    if nuc_minus_count >= 1 and not has_img:
        return "dark_skip"
    if has_img:
        return "imaging"
    return "imaging"


def classify_recipe(rows: list[dict]) -> dict:
    """Analyze parsed recipe rows and return classification info."""
    if not rows:
        return {"type": "Unknown", "summary": "No rows to analyze"}

    classified = []
    for r in rows:
        proto = str(r.get("flowProtocol", ""))
        row_type = _classify_row(proto)
        cycles = r.get("numberOfCycles", 1)
        try:
            cycles = int(cycles)
        except (ValueError, TypeError):
            cycles = 1
        flow = str(r.get("flowOrder", ""))
        classified.append({"type": row_type, "cycles": cycles, "flow": flow, "protocol": proto})

    # Platform detection — use multiple distinctive markers
    # UG100: ChuckToWaste commands or 25mm nozzle offset on reagent steps
    # UG200: 1375vD voltage parameter in wash steps
    all_protocols = " ".join(c["protocol"] for c in classified)
    is_ug100 = "ChuckToWaste" in all_protocols or "25mm" in all_protocols
    is_ug200 = "1375vD" in all_protocols
    if is_ug100 and not is_ug200:
        platform = "UG100"
    elif is_ug200 and not is_ug100:
        platform = "UG200"
    elif is_ug100 and is_ug200:
        platform = "UG100/UG200 (mixed signals)"
    else:
        platform = "Unknown"

    # Count imaging cycles
    total_imaging = sum(c["cycles"] for c in classified if c["type"] == "imaging")

    # Extract adapter sequence from dark_skip rows (first contiguous block of dark_skip after init/imaging)
    adapter_bases = []
    found_imaging = False
    in_adapter_skip = False
    for c in classified:
        if c["type"] == "imaging":
            found_imaging = True
            if in_adapter_skip:
                break  # end of adapter skip block
        if c["type"] == "dark_skip" and found_imaging and not in_adapter_skip:
            in_adapter_skip = True
        if in_adapter_skip and c["type"] == "dark_skip":
            adapter_bases.append(c["flow"] * c["cycles"])
        elif in_adapter_skip and c["type"] != "dark_skip":
            break
    adapter_seq = "".join(adapter_bases)
    adapter_name = KNOWN_ADAPTERS.get(adapter_seq, f"Unknown ({len(adapter_seq)} bp)" if adapter_seq else "None detected")

    # Determine recipe type
    has_polish = any(c["type"] == "polish_dark_skip" for c in classified)
    has_gca_imaging = any(
        c["type"] == "imaging" and c["flow"] in ("GCA", "gca") for c in classified
    )

    # Identify blocks for cycle allocation
    blocks = []
    current_block_type = None
    current_count = 0
    for c in classified:
        if c["type"] != current_block_type:
            if current_block_type is not None:
                blocks.append((current_block_type, current_count))
            current_block_type = c["type"]
            current_count = c["cycles"]
        else:
            current_count += c["cycles"]
    if current_block_type is not None:
        blocks.append((current_block_type, current_count))

    if has_polish or has_gca_imaging:
        recipe_type = "Differential Polish"
        # Collect dark T counts per polish group (one polish_dark_skip row per group)
        polish_dark_counts = [c["cycles"] for c in classified if c["type"] == "polish_dark_skip"]
        polish_dark_t = sum(polish_dark_counts)
        polish_groups = len(polish_dark_counts)

        # Determine pre- and post-polish imaging cycles using the first/last
        # polish_dark_skip row as the boundary (not GCA flow, which may also
        # appear in regular imaging rows of 3-cycle read recipes).
        first_polish_idx = next(
            (i for i, c in enumerate(classified) if c["type"] == "polish_dark_skip"), None
        )
        last_polish_idx = max(
            (i for i, c in enumerate(classified) if c["type"] == "polish_dark_skip"),
            default=None,
        )
        if first_polish_idx is not None:
            cycles_before_polish = sum(
                c["cycles"] for c in classified[:first_polish_idx] if c["type"] == "imaging"
            )
            cycles_after_polish = sum(
                c["cycles"] for c in classified[last_polish_idx + 1:] if c["type"] == "imaging"
            )
        else:
            cycles_before_polish = 0
            cycles_after_polish = 0
        polish_imaging_cycles = total_imaging - cycles_before_polish - cycles_after_polish

        if polish_dark_counts:
            peak_dark = max(polish_dark_counts)
            peak_group_within_polish = polish_dark_counts.index(peak_dark) + 1  # 1-based
            peak_absolute_cycle = cycles_before_polish + peak_group_within_polish
            bell_str = ", ".join(str(n) for n in polish_dark_counts)
            polish_detail = f"{polish_groups} groups  |  {polish_dark_t} total dark T's"
        else:
            bell_str = ""
            polish_detail = f"{polish_groups} groups, no dark T data"
        type_detail = recipe_type
    else:
        recipe_type = "Standard"
        type_detail = recipe_type
        polish_detail = ""
        polish_imaging_cycles = 0
        cycles_before_polish = 0
        cycles_after_polish = 0

    # Build cycle allocation description
    imaging_blocks = [(bt, bc) for bt, bc in blocks if bt == "imaging"]
    if len(imaging_blocks) >= 2 and recipe_type == "Standard":
        alloc = f"{imaging_blocks[0][1]} + {len(adapter_seq)} skip + {imaging_blocks[1][1]} = {total_imaging} bright cycles"
    elif recipe_type == "Differential Polish" and len(imaging_blocks) >= 1:
        alloc = (f"{cycles_before_polish} + {polish_imaging_cycles} polish + "
                 f"{cycles_after_polish} = {total_imaging} total bright cycles")
    else:
        alloc = f"{total_imaging} bright cycles"

    return {
        "type": recipe_type,
        "type_detail": type_detail,
        "polish_detail": polish_detail,
        "platform": platform,
        "total_imaging_cycles": total_imaging,
        "adapter_sequence": adapter_seq,
        "adapter_name": adapter_name,
        "cycle_allocation": alloc,
        "row_classifications": [c["type"] for c in classified],
        "polish_bell_curve": bell_str if (has_polish or has_gca_imaging) else "",
    }
