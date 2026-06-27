import streamlit as st
import pandas as pd
import geopandas as gpd
import folium
import numpy as np
from streamlit_folium import folium_static
import os

st.set_page_config(page_title="WebGIS Curah Hujan", layout="wide")

# --- PATH ---
base_dir = os.path.dirname(os.path.abspath(__file__))
shp_path = os.path.join(base_dir, "SHP_Indonesia_kabupaten", "INDONESIA_KAB.shp")
csv_path = os.path.join(base_dir, "HASIL_REKAP_FINAL.csv")

# --- FUNGSI WARNA ---
def get_color(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return '#FFFFFF' 
    try:
        val = float(value)
    except:
        return '#e0e0e0'
    
    if val <= 20: return '#E0F2E0'
    if val <= 50: return '#B2E0B2'
    if val <= 100: return '#80C080'
    if val <= 150: return '#FFD700'
    if val <= 200: return '#FFA500'
    if val <= 300: return '#FF6666'
    if val <= 400: return '#FF0000'
    if val <= 500: return '#CC0000'
    return '#8B0000'

@st.cache_data
def load_and_merge():
    gdf = gpd.read_file(shp_path)
    gdf.geometry = gdf.geometry.simplify(0.01, preserve_topology=True)
    gdf.geometry = gdf.geometry.buffer(0)
    
    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip()
    
    csv_kab_cols = [c for c in df.columns if 'kabupaten' in c.lower()]
    shp_kab_cols = [c for c in gdf.columns if 'kabupaten' in c.lower()]
    prov_cols = [c for c in gdf.columns if 'prov' in c.lower()]
    
    prov_col = prov_cols[0] if prov_cols else None
    if prov_col:
        gdf = gdf[gdf[prov_col].str.contains('BANTEN|DKI|JAKARTA', case=False, na=False)]
    
    csv_col = csv_kab_cols[0] if csv_kab_cols else 'Kabupaten_'
    shp_col = shp_kab_cols[0] if shp_kab_cols else 'Kabupaten_'
    
    def normalize_name(name):
        n = str(name).upper().strip()
        prefixes = ["KOTA ADMINISTRASI ", "KABUPATEN ADMINISTRASI ", "KOTA ", "KAB. ", "KABUPATEN ", "ADMINISTRASI "]
        for p in prefixes:
            n = n.replace(p, "")
        return n
    
    df['key'] = df[csv_col].apply(normalize_name)
    gdf['key'] = gdf[shp_col].apply(normalize_name)
    
    gdf_merged = gdf.merge(df, on='key', how='left')
    data_cols = [c for c in df.columns if c not in ['key', 'Kabupaten_', 'KABUPATEN', 'KAB_KOTA', 'kode', 'Ibukota', 'Provinsi']]
    
    return gdf_merged, data_cols, prov_col

try:
    gdf_merged, data_cols, prov_col = load_and_merge()
            
    st.sidebar.title("🎛️ Pengaturan Peta")
    selected_col = st.sidebar.selectbox("Pilih Bulan/Data:", data_cols)
    
    # --- LEGEND ---
    st.sidebar.markdown("### Keterangan (mm)")
    st.sidebar.markdown('''
    <div style="background-color: white; padding: 10px; border-radius: 5px; color: black;">
        <table style="width:100%; border-collapse: collapse; font-size: 14px;">
            <tr><td style="background:#808080; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">Cilegon (No Data)</td></tr>
            <tr><td style="background:#E0F2E0; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">0-20</td></tr>
            <tr><td style="background:#B2E0B2; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">21-50</td></tr>
            <tr><td style="background:#80C080; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">51-100</td></tr>
            <tr><td style="background:#FFD700; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">101-150</td></tr>
            <tr><td style="background:#FFA500; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">151-200</td></tr>
            <tr><td style="background:#FF6666; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">201-300</td></tr>
            <tr><td style="background:#FF0000; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">301-400</td></tr>
            <tr><td style="background:#CC0000; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">401-500</td></tr>
            <tr><td style="background:#8B0000; width:30px; border:1px solid #ccc;"></td><td style="padding-left:10px;">>500</td></tr>
        </table>
    </div>
    ''', unsafe_allow_html=True)
    
    # --- MAIN AREA ---
    st.title(f"Visualisasi Curah Hujan: {selected_col}")
    
    with st.spinner('Merender peta...'):
        m = folium.Map(location=[-6.25, 106.65], zoom_start=9, tiles="OpenStreetMap")
        
        def style_map(feature):
            props = feature.get('properties', {})
            name = str(props.get('key', '')).upper()
            val = props.get(selected_col)
            
            # Pengaturan visual umum: weight 3.0 solid untuk SEMUA wilayah
            style = {
                'color': 'black',
                'weight': 4.0, 
                'fillOpacity': 1.0,
            }
            
            if 'CILEGON' in name:
                style['fillColor'] = '#808080' # Abu-abu No Data
            else:
                style['fillColor'] = get_color(val)
                
            return style
        
        folium.GeoJson(
            gdf_merged,
            style_function=style_map,
            tooltip=folium.GeoJsonTooltip(fields=['key', selected_col], aliases=['Wilayah:', 'CH (mm):'], localize=True)
        ).add_to(m)
        
        if prov_col:
            for _, row in gdf_merged.iterrows():
                if row.geometry is not None:
                    centroid = row.geometry.representative_point()
                    folium.Marker(
                        location=[centroid.y, centroid.x],
                        icon=folium.DivIcon(html=f'<div style="font-size: 8pt; font-weight: bold; color: black; white-space: nowrap;">{row["key"]}</div>')
                    ).add_to(m)

        folium_static(m, width=1000, height=500)

except Exception as e:
    st.error(f"Terjadi kesalahan: {e}")