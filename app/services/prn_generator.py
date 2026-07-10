"""PRN template builder for single-PC label input."""

from __future__ import annotations

import re
from dataclasses import dataclass

PC_LINE_PATTERN = re.compile(r"\{PC0*\d*;[^}]*B=([^}|]+)", re.IGNORECASE)

# PRN positioning is controlled here.
# PC_X/PC_Y map to {PC00;<X>,<Y>,...}; BARCODE_X/BARCODE_Y map to {XB00;<X>,<Y>,...}.
PC_X = "0023"
PC_Y = "0103"
BARCODE_X = "0269"
BARCODE_Y = "0017"

PRN_HEADER = """{D0161,0400,0141|}
{AY;+05,0|}
{C|}"""

PRN_FOOTER = "{XS;I,0001,0012C4200|}"


@dataclass(frozen=True)
class LabelData:
    pc_value: str
    row_number: int


def extract_pc_value(value: str) -> str | None:
    """Normalize raw upload cells, B= values, or existing PC PRN lines to the PC value."""
    if not value:
        return None
    clean_value = value.strip()
    match = PC_LINE_PATTERN.search(clean_value)
    if match:
        clean_value = match.group(1).strip()
    elif clean_value.upper().startswith("B="):
        clean_value = clean_value[2:].strip()
    return clean_value if clean_value else None


def build_pc_line(value: str) -> str:
    return f"{{PC00;{PC_X},{PC_Y},05,05,K,00,B={value}|}}"


def build_barcode_line(pc_value: str) -> str:
    return f"{{XB00;{BARCODE_X},{BARCODE_Y},T,L,06,A,0,M2={pc_value}|}}"


def build_prn_block(pc_value: str, barcode_value: str | None = None) -> str:
    """Here Generating complete PRN block for one label"""
    barcode_source = barcode_value or pc_value
    lines = [
        PRN_HEADER,
        build_pc_line(pc_value),
        build_barcode_line(barcode_source),
        PRN_FOOTER,
    ]
    return "\n".join(lines) + "\n"


def build_prn_from_row(pc_raw: str, row_number: int = 0) -> LabelData | None:
    pc_value = extract_pc_value(pc_raw)
    if pc_value is None:
        return None
    return LabelData(pc_value=pc_value, row_number=row_number)
