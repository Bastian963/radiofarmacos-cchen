"""Exportaciones tabulares seguras para Excel y CSV."""

from __future__ import annotations

from io import BytesIO

import pandas as pd
import streamlit as st


def make_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def make_xlsx(df: pd.DataFrame, sheet_name: str = "Datos") -> bytes:
    output = BytesIO()
    safe_name = (sheet_name or "Datos")[:31]
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=safe_name, index=False)
    return output.getvalue()


def download_row(
    df: pd.DataFrame,
    basename: str,
    key: str,
    *,
    sheet_name: str = "Datos",
    label: str = "Descargar",
) -> None:
    disabled = df.empty
    col_csv, col_xlsx = st.columns(2)
    with col_csv:
        st.download_button(
            f"{label} CSV",
            data=make_csv(df),
            file_name=f"{basename}.csv",
            mime="text/csv",
            key=f"{key}-csv",
            disabled=disabled,
            width="stretch",
        )
    with col_xlsx:
        st.download_button(
            f"{label} Excel",
            data=make_xlsx(df, sheet_name),
            file_name=f"{basename}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{key}-xlsx",
            disabled=disabled,
            width="stretch",
        )
