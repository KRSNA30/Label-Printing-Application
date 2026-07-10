"""PRN generation tests."""

from __future__ import annotations

from app.services.prn_generator import build_prn_block, extract_pc_value


def test_build_prn_block_uses_single_pc_value_for_text_and_barcode():
    prn = build_prn_block("ABCDE-1234-WXYZ")

    assert prn == "\n".join(
        [
            "{D0161,0400,0141|}",
            "{AY;+05,0|}",
            "{C|}",
            "{PC00;0023,0103,05,05,K,00,B=ABCDE-1234-WXYZ|}",
            "{XB00;0269,0017,T,L,06,A,0,M2=ABCDE-1234-WXYZ|}",
            "{XS;I,0001,0012C4200|}",
        ]
    )


def test_extract_pc_value_accepts_uploaded_b_prefix():
    assert extract_pc_value("B=ABCDE-1234-WXYZ") == "ABCDE-1234-WXYZ"
