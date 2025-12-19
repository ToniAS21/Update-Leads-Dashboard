# app.py  # leads_streamlit
import streamlit as st
import pandas as pd
from pathlib import Path
from io import BytesIO

st.set_page_config("Update Leads Dashboard", layout="wide")
st.title("📊 Update Data Leads dari Google Form")

# ------------------------ Helper ------------------------
def normalize_columns(df):
    df = df.copy()
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
    return df

def build_name_key(series):
    return series.astype(str).str.strip().str.lower()

def unify_keterangan_column(df):
    variants = [
        "keterangan_lainnya_(isi_manual_dengan_keterangan_detail)",
        "keterangan_lainnya_(isi_manual dengan keterangan detail)"
    ]
    existing = [c for c in variants if c in df.columns]

    if len(existing) > 1:
        df[existing[0]] = df[existing].bfill(axis=1).iloc[:, 0]
        df.drop(columns=existing[1:], inplace=True)

    return df

def clean_datetime_series(series):
    return pd.to_datetime(series, errors="coerce").dt.date

# ------------------------ Upload ------------------------
leads_file = st.file_uploader("Upload Data Leads", type="xlsx")
gform_file = st.file_uploader("Upload Data Google Form", type="xlsx")

if leads_file and gform_file and st.button("🚀 Proses Update"):
    with st.spinner("Memproses data..."):

        # Load & normalize
        master = normalize_columns(pd.read_excel(leads_file))
        master = unify_keterangan_column(master)
        gform = normalize_columns(pd.read_excel(gform_file))

        # Build matching key
        master["_key"] = build_name_key(master["nama_debitur"])
        gform["_key"] = build_name_key(gform["nama_nasabah"])

        # Filter GForm by exact leads name
        leads_name = Path(leads_file.name).stem.strip()
        gform = gform[gform["data_leads"] == leads_name]

        # Ambil follow-up TERAKHIR
        gform = (
            gform.sort_values("tanggal_follow_up")
            .drop_duplicates(
                ["_key", "no_handphone_nasabah"],
                keep="last"
            )
        )

        # Audit before
        before = master["status_follow_up\n(pick_list)"].notna().sum()
        updated = 0

        # ---------------- Update Process ----------------
        for _, r in gform.iterrows():
            mask = (
                (master["_key"] == r["_key"]) &
                (master["no_handphone"] == r["no_handphone_nasabah"])
            ) | (master["_key"] == r["_key"])

            if mask.any():
                master.loc[mask, [
                    "tanggal_follow_up\n(dd/mm/yyyy)",
                    "status_follow_up\n(pick_list)",
                    "keterangan_lainnya_(isi_manual_dengan_keterangan_detail)",
                    "telah_terinformasi_(y/n)\n(pick_list)"
                ]] = [
                    r["tanggal_follow_up"],
                    r["hasil_follow_up"],
                    r["keterangan_hasil_follow_up"],
                    "Y"
                ]
                updated += mask.sum()

        # Audit after
        after = master["status_follow_up\n(pick_list)"].notna().sum()

        # ---------------- CLEAN DATE COLUMN (FINAL FIX) ----------------
        master["tanggal_follow_up\n(dd/mm/yyyy)"] = clean_datetime_series(
            master["tanggal_follow_up\n(dd/mm/yyyy)"]
        )

        # Cleanup
        master.drop(columns="_key", inplace=True)

        # ---------------- UI ----------------
        st.success("✅ Update selesai")
        c1, c2, c3 = st.columns(3)
        c1.metric("Status Awal", before)
        c2.metric("Status Akhir", after)
        c3.metric("Total Update", updated)

        st.dataframe(master.head(50), use_container_width=True)

        # Download
        buffer = BytesIO()
        master.to_excel(buffer, index=False)
        buffer.seek(0)

        st.download_button(
            "⬇️ Download Hasil",
            buffer,
            f"{leads_name}_Updated.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
