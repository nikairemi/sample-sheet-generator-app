"""
expand_twist_lowpass.py
----------------------
Provides a function to expand a Twist UHT sample sheet for lowpass_twist_v2 applications.

Exports:
    expand_samples_for_lowpass_twist(global_data, samples) -> (global_lines, expanded_sample_lines)

- global_data: dict of global section key/values
- samples: list of dicts (each sample row)

Returns:
    global_lines: list of strings (CSV rows for [Global] section, padded to 6 columns)
    expanded_sample_lines: list of strings (CSV rows for expanded [Samples] section)
"""

TWIP1 = [
    ("TWiP1-1",  "GCCATA"),
    ("TWiP1-2",  "TCTGGT"),
    ("TWiP1-3",  "TGGCTT"),
    ("TWiP1-4",  "AACACT"),
    ("TWiP1-5",  "TCAGGA"),
    ("TWiP1-6",  "TGGTCC"),
    ("TWiP1-7",  "CAACTG"),
    ("TWiP1-8",  "CGGACC"),
    ("TWiP1-9",  "ATCGAG"),
    ("TWiP1-10", "ATGGTG"),
    ("TWiP1-11", "CTTAAG"),
    ("TWiP1-12", "GAGTGC"),
]

def expand_samples_for_lowpass_twist(global_data, samples):
    """
    Expands each sample row × 12 (one per TWiP1 index2 barcode).
    Returns ([Global] section lines, expanded [Samples] section lines).
    """
    # Prepare [Global] section (pad to 6 columns)
    global_headers = list(global_data.keys())
    global_values = list(global_data.values())
    global_lines = []
    global_lines.append(["[Global]"] + [""] * 5)
    global_lines.append(global_headers + [""] * (6 - len(global_headers)))
    global_lines.append(global_values + [""] * (6 - len(global_values)))

    # Prepare [Samples] section header
    expanded_headers = [
        "Library_name", "Sample_ID", "Index_Barcode_Num", "Index_Barcode_Sequence",
        "Index2_Barcode_Num", "Index2_Barcode_Sequence"
    ]
    expanded_sample_lines = []
    expanded_sample_lines.append(["[Samples]"] + [""] * 5)
    expanded_sample_lines.append(expanded_headers)

    # Expand each sample row
    for sample in samples:
        sample_id = sample.get("Sample_ID", "")
        lib_name = sample.get("Library_name", "")
        idx_num = sample.get("Index_Barcode_Num", "")
        idx_seq = sample.get("Index_Barcode_Sequence", "")
        for i, (twip_num, twip_seq) in enumerate(TWIP1, start=1):
            expanded_sample_lines.append([
                f"{lib_name}_{i}", f"{sample_id}_{i}", idx_num, idx_seq, twip_num, twip_seq
            ])
    return global_lines, expanded_sample_lines
