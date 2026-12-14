import os
import unicodedata
import requests
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# ==============================================================================
# CONFIGURACIÓN DE PÁGINA Y ESTILO MODERNO
# ==============================================================================
st.set_page_config(
    page_title="Salud Sexual y Reproductiva en México",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 2.5rem;
        max-width: 1350px;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #2A9D8F;
        padding: 14px 18px;
        border-radius: 12px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }
    .chart-title-box {
        border-bottom: 2px solid #2A9D8F;
        padding-bottom: 8px;
        margin-top: 4px;
        margin-bottom: 14px;
    }
    .chart-title-text {
        font-size: 1.32rem;
        font-weight: 700;
        color: #1E293B;
        margin: 0;
        letter-spacing: -0.01em;
    }
    .chart-subtitle-text {
        font-size: 0.90rem;
        color: #64748B;
        margin: 3px 0 0 0;
    }
    .desc-box {
        background-color: #F1F5F9;
        border-left: 4px solid #264653;
        padding: 11px 16px;
        border-radius: 8px;
        color: #1E293B;
        font-size: 0.93rem;
        margin-bottom: 1rem;
        line-height: 1.5;
    }
    .header-badge {
        background-color: #E6F4F1;
        color: #1D6F63;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
        display: inline-block;
        margin-bottom: 6px;
    }
    section[data-testid="stSidebar"] {
        background-color: #F8FAFC;
    }
</style>
""", unsafe_allow_html=True)

TEMPLATE = "plotly_white"
PALETA = ["#264653", "#2A9D8F", "#E9C46A", "#E76F51"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)

def titulo_grafica(titulo, subtitulo=""):
    sub_html = f"<p class='chart-subtitle-text'>{subtitulo}</p>" if subtitulo else ""
    st.markdown(
        f"<div class='chart-title-box'><p class='chart-title-text'>{titulo}</p>{sub_html}</div>",
        unsafe_allow_html=True
    )

def descripcion(texto):
    st.markdown(f"<div class='desc-box'>💡 <b>¿Qué muestra esta gráfica?</b> {texto}</div>", unsafe_allow_html=True)

# ==============================================================================
# FUNCIONES DE CARGA (SOPORTA app/app.py Y RAÍZ)
# ==============================================================================
def resolver_ruta(nombre_archivo, carpeta="data"):
    rutas = [
        os.path.join(BASE_DIR, carpeta),
        os.path.join(PARENT_DIR, carpeta),
        BASE_DIR,
        PARENT_DIR,
    ]
    for ruta in rutas:
        if os.path.isdir(ruta):
            for f in os.listdir(ruta):
                if f.lower() == nombre_archivo.lower():
                    return os.path.join(ruta, f)
    return os.path.join(PARENT_DIR, carpeta, nombre_archivo)

def limpiar_nombre_columna(col):
    col = unicodedata.normalize("NFKD", str(col)).encode("ASCII", "ignore").decode("utf-8")
    return col.strip().lower().replace(" ", "_")

@st.cache_data(show_spinner=False)
def leer_csv_raw(nombre_archivo):
    ruta = resolver_ruta(nombre_archivo)
    try:
        df = pd.read_csv(ruta, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(ruta, encoding="latin-1")
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace({"N.D": np.nan, "N.D.": np.nan, "nan": np.nan, "-": np.nan})
    return df

@st.cache_data(show_spinner=False)
def leer_csv_estandarizado(nombre_archivo):
    df = leer_csv_raw(nombre_archivo).dropna(how="all").dropna(axis=1, how="all").copy()
    df.columns = [limpiar_nombre_columna(c) for c in df.columns]
    return df

@st.cache_data(show_spinner=False)
def cargar_geojson_estados():
    url = "https://raw.githubusercontent.com/angelnmara/geojson/master/mexicoHigh.json"
    return requests.get(url, timeout=20).json()

@st.cache_data(show_spinner=False)
def cargar_coordenadas_municipales():
    url = "https://gist.githubusercontent.com/raw/1b819ec5373f9304efc52149e96a91b7/poblacion.csv"
    df_coords = pd.read_csv(url, dtype={"clave_entidad": str, "clave_municipio": str})

    def gms_a_decimal(serie):
        signo = np.where(serie < 0, -1, 1)
        abs_val = np.abs(serie)
        grados = np.floor(abs_val)
        minutos = np.floor((abs_val - grados) * 100)
        segundos = ((abs_val - grados) * 100 - minutos) * 100
        return signo * (grados + minutos / 60.0 + segundos / 3600.0)

    df_coords["cvegeo_join"] = (
        df_coords["clave_entidad"].str.strip().str.zfill(2) +
        df_coords["clave_municipio"].str.strip().str.zfill(3)
    )
    df_coords["lat"] = gms_a_decimal(pd.to_numeric(df_coords["latitud"], errors="coerce"))
    df_coords["lon"] = gms_a_decimal(pd.to_numeric(df_coords["longitud"], errors="coerce"))
    return df_coords[["cvegeo_join", "lat", "lon"]]

# ==============================================================================
# MENÚ LATERAL VERTICAL DESPLEGABLE (IZQUIERDA)
# ==============================================================================
SECCIONES = [
    "🏠 Inicio y Contexto",
    "🗺️ Panorama Territorial",
    "👶 Fecundidad en Menores",
    "💊 Anticoncepción y Planeación",
    "📈 Pronóstico (2026–2030)"
]

if "seccion" not in st.session_state:
    st.session_state.seccion = SECCIONES[0]

with st.sidebar:
    st.markdown("## ☰ Menú")
    st.caption("Navegación del dashboard")
    st.divider()

    for s in SECCIONES:
        tipo = "primary" if st.session_state.seccion == s else "secondary"
        if st.button(s, key=f"nav_{s}", use_container_width=True, type=tipo):
            st.session_state.seccion = s
            st.rerun()

    st.divider()
    st.caption("**Fuentes integradas:**\nENADID (INEGI) • CONAPO • INEGI Municipal")

seccion = st.session_state.seccion
st.markdown(f"<span class='header-badge'>{seccion}</span>", unsafe_allow_html=True)

# ==============================================================================
# 1. INICIO Y CONTEXTO (ÚNICA SECCIÓN CON TÍTULO PRINCIPAL)
# ==============================================================================
if seccion == "🏠 Inicio y Contexto":
    st.title("Salud Sexual y Reproductiva en México (1990–2030)")
    st.caption("Resumen ejecutivo del fenómeno, indicadores clave y fuentes oficiales.")
    st.divider()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fecundidad Global (2023)", "1.60 hijos", "-0.47 vs. 2018")
    c2.metric("Fecundidad 15–19 años", "45.2 / 1,000", "-25.4 vs. 2018")
    c3.metric("Anticoncepción 1.ª relación", "66.9%", "+7.0 pp vs. 2018")
    c4.metric("Fecundidad 12–14 años (2024)", "2.45 / 1,000", "-20.5% vs. 2018")

    st.write("")
    col_a, col_b = st.columns(2)

    with col_a:
        with st.container(border=True):
            st.subheader("📉 Descenso nacional y brechas")
            st.markdown(
                "México redujo su Tasa Global de Fecundidad de **2.07** en 2018 a **1.60** hijos por mujer en 2023, "
                "y la fecundidad adolescente (15–19 años) bajó de **70.6** a **45.2** nacimientos por cada mil mujeres (INEGI, 2024). "
                "Sin embargo, América Latina sigue entre las regiones con tasas más altas del mundo (OMS, 2024), y en México las "
                "adolescentes hablantes de lengua indígena casi duplican el promedio nacional con **90.3** nacimientos por cada mil "
                "y solo **26.6%** de uso anticonceptivo en su primera relación (INEGI, 2025)."
            )

        with st.container(border=True):
            st.subheader("👶 Prioridad: menores de 15 años")
            st.markdown(
                "La Estrategia Nacional para la Prevención del Embarazo en Adolescentes (ENAPEA) busca erradicar los nacimientos "
                "en niñas de 10 a 14 años hacia 2030, frecuentemente vinculados a uniones tempranas y violencia sexual (CONAPO, 2024). "
                "Aunque la tasa en el grupo de 12 a 14 años disminuyó **20.5%** entre 2018 y 2024, persisten miles de casos anuales."
            )

    with col_b:
        with st.container(border=True):
            st.subheader("💊 Acceso e impacto socioeconómico")
            st.markdown(
                "Aunque **98.7%** de las mujeres en edad fértil conoce algún método anticonceptivo, las jóvenes de 15 a 19 años "
                "tienen la menor prevalencia de uso (**60.2%**), lo que sostiene altos niveles de embarazos no planeados (INEGI, 2024). "
                "Según estimaciones bajo la metodología MILENA, la maternidad temprana interrumpe trayectorias escolares, limita el "
                "acceso al empleo formal y amplía brechas de ingreso en la vida adulta (UNFPA México, 2022)."
            )

        with st.container(border=True):
            st.subheader("📚 Referencias")
            st.markdown(
                "- **CONAPO (2024).** *ENAPEA: Resultados 2018–2024*. [conapo.segob.gob.mx](https://conapo.segob.gob.mx/)\n"
                "- **INEGI (2024).** *ENADID 2023: Boletín de resultados*. [inegi.org.mx](https://www.inegi.org.mx/programas/enadid/2023/)\n"
                "- **INEGI (2025).** *Estadísticas sobre embarazo en adolescentes*. [inegi.org.mx](https://www.inegi.org.mx/)\n"
                "- **OMS (2024).** *Embarazo en la adolescencia: Datos y cifras*. [who.int](https://www.who.int/es/news-room/fact-sheets/detail/adolescent-pregnancy)\n"
                "- **UNFPA México (2022).** *Consecuencias socioeconómicas (MILENA 1.0)*. [mexico.unfpa.org](https://mexico.unfpa.org/)"
            )

# ==============================================================================
# 2. PANORAMA TERRITORIAL (MAPA + KPIs)
# ==============================================================================
elif seccion == "🗺️ Panorama Territorial":
    t1, t2 = st.tabs(["🗺️ Mapa Municipal (Focos Rojos)", "📍 Comparativo Estatal: TGF vs. TEFA (2023)"])

    with t1:
        titulo_grafica(
            "Mapa Municipal Interactivo de Fecundidad Adolescente (2020)",
            "Distribución geográfica por municipio y detección de focos rojos (>20%)"
        )
        descripcion(
            "Ubica los municipios de México según su porcentaje de fecundidad adolescente. "
            "Mientras más grande y rojo es el círculo, mayor es la proporción de nacimientos en adolescentes; "
            "puedes filtrar solo los 'Focos Rojos' (>20%) para ver las zonas más críticas."
        )
        with st.container(border=True):
            with st.spinner("Cargando mapa municipal..."):
                geo_est = cargar_geojson_estados()
                df_coords = cargar_coordenadas_municipales()
                df_mun = leer_csv_estandarizado("tf_adolescente_municipal_2020.csv")
                df_mun = df_mun[df_mun["municipio"].str.lower() != "total"].copy()

                col_tasa = "tasa_de_fecundidad_adolescente_tfa"
                df_mun["porcentaje_tasa"] = pd.to_numeric(df_mun[col_tasa], errors="coerce") / 10.0
                df_mun["nivel_riesgo"] = np.select(
                    [df_mun["porcentaje_tasa"] > 20, df_mun["porcentaje_tasa"] >= 10],
                    ["Foco Rojo (>20%)", "Riesgo Alto (10-20%)"],
                    default="Riesgo Moderado (<10%)"
                )
                df_mun["etiqueta_mun"] = df_mun["municipio"].astype(str) + ", " + df_mun["entidad_federativa"].astype(str)
                df_mun["cvegeo_join"] = pd.to_numeric(df_mun["clave_del_municipio"], errors="coerce").astype("Int64").astype(str).str.zfill(5)

                df_mapa = df_mun.merge(df_coords, on="cvegeo_join", how="left").dropna(subset=["lat", "lon", "porcentaje_tasa"])
                df_focos = df_mapa[df_mapa["porcentaje_tasa"] > 20]

                f1, f2 = st.columns([1.2, 1])
                vista = f1.radio("Filtro de municipios:", ["Todos los Municipios", "Solo Focos Rojos (>20%)"], horizontal=True)
                estilo = f2.selectbox("Mapa base:", ["Minimalista (Carto)", "Google Maps", "Satélite", "Híbrido", "Relieve"])

                tiles = {
                    "Google Maps": ("https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}", "rgba(38, 70, 83, 0.55)"),
                    "Satélite": ("https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}", "rgba(255, 255, 255, 0.7)"),
                    "Híbrido": ("https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}", "rgba(255, 255, 255, 0.7)"),
                    "Relieve": ("https://mt1.google.com/vt/lyrs=p&x={x}&y={y}&z={z}", "rgba(38, 70, 83, 0.6)"),
                    "Minimalista (Carto)": (None, "rgba(38, 70, 83, 0.45)")
                }
                url_sel, color_borde = tiles[estilo]
                capas = []
                if url_sel:
                    capas.append(dict(below="traces", sourcetype="raster", sourceattribution="Google Maps", source=[url_sel]))
                capas.append(dict(below="traces", sourcetype="geojson", source=geo_est, type="line", color=color_borde, line=dict(width=1.2)))

                datos_plot = df_mapa if vista == "Todos los Municipios" else df_focos
                fig_mapa = go.Figure(go.Scattermap(
                    lat=datos_plot["lat"], lon=datos_plot["lon"], mode="markers",
                    marker=dict(
                        size=datos_plot["porcentaje_tasa"].clip(lower=4, upper=28) * 0.65,
                        color=datos_plot["porcentaje_tasa"], colorscale="OrRd",
                        cmin=0 if vista == "Todos los Municipios" else 20, cmax=35,
                        colorbar=dict(title="Fecundidad (%)", ticksuffix="%"), opacity=0.88
                    ),
                    text=datos_plot["etiqueta_mun"],
                    customdata=np.stack((datos_plot["porcentaje_tasa"], pd.to_numeric(datos_plot[col_tasa], errors="coerce"), datos_plot["nivel_riesgo"]), axis=-1),
                    hovertemplate="<b>%{text}</b><br>Fecundidad: %{customdata[0]:.1f}%<br>Tasa (por 1,000): %{customdata[1]:.1f}<br>Alerta: %{customdata[2]}<extra></extra>"
                ))
                fig_mapa.update_layout(
                    height=620, margin=dict(l=0, r=0, t=5, b=0),
                    map=dict(style="carto-positron" if estilo == "Minimalista (Carto)" else "white-bg",
                             center=dict(lat=23.6345, lon=-102.5528), zoom=4.4, layers=capas)
                )
                st.plotly_chart(fig_mapa, use_container_width=True)

    with t2:
        titulo_grafica(
            "Relación Estatal: Fecundidad Global (TGF) vs. Adolescente (TEFA) — 2023",
            "Identificación de entidades por encima del promedio nacional en ambos indicadores"
        )
        descripcion(
            "Compara cuántos hijos tienen en promedio las mujeres de cada estado (eje horizontal) frente a la tasa de "
            "embarazos en adolescentes (eje vertical). Los estados ubicados en la esquina superior derecha están por encima "
            "del promedio nacional en ambos indicadores. Pasa el cursor sobre cualquier punto para ver el detalle."
        )
        with st.container(border=True):
            df_kpis = leer_csv_estandarizado("IndicadoresBasicosSSyR_2023.csv")
            df_kpis["tgf"] = pd.to_numeric(df_kpis["tgf"], errors="coerce")
            df_kpis["tefa"] = pd.to_numeric(df_kpis["tefa"], errors="coerce")

            fila_nac = df_kpis[df_kpis["nom_ent"].str.lower().str.contains("nacional", na=False)]
            df_est = df_kpis[~df_kpis["nom_ent"].str.lower().str.contains("nacional", na=False)].dropna(subset=["tgf", "tefa"])

            mostrar_etiquetas = st.checkbox("Mostrar nombres de todos los estados en el gráfico", value=False)
            fig_kpis = go.Figure(go.Scatter(
                x=df_est["tgf"], y=df_est["tefa"],
                mode="markers+text" if mostrar_etiquetas else "markers",
                text=df_est["nom_ent"], textposition="top center", textfont=dict(size=9),
                marker=dict(size=13, color=df_est["tefa"], colorscale="OrRd", showscale=True,
                            colorbar=dict(title="TEFA"), line=dict(width=1.2, color="#264653")),
                hovertemplate="<b>%{text}</b><br>TGF: %{x:.2f} hijos/mujer<br>TEFA: %{y:.1f} por 1,000<extra></extra>"
            ))
            if not fila_nac.empty:
                tgf_n, tefa_n = fila_nac["tgf"].iloc[0], fila_nac["tefa"].iloc[0]
                fig_kpis.add_vline(x=tgf_n, line_dash="dot", line_color="#264653", annotation_text=f"Promedio Nacional TGF ({tgf_n:.2f})")
                fig_kpis.add_hline(y=tefa_n, line_dash="dot", line_color="#E76F51", annotation_text=f"Promedio Nacional TEFA ({tefa_n:.1f})")

            fig_kpis.update_layout(
                template=TEMPLATE, height=580, margin=dict(l=60, r=30, t=30, b=60),
                xaxis_title="Tasa Global de Fecundidad — TGF (hijos por mujer)",
                yaxis_title="Tasa Específica de Fecundidad Adolescente — TEFA (por 1,000)"
            )
            st.plotly_chart(fig_kpis, use_container_width=True)

# ==============================================================================
# 3. FECUNDIDAD EN MENORES
# ==============================================================================
elif seccion == "👶 Fecundidad en Menores":
    t1, t2, t3 = st.tabs(["📊 Tasas 10–14 años", "🏥 Atención del Parto", "👥 Perfil de Madres y Padres"])

    with t1:
        df_b1 = leer_csv_raw("b1_base_tasas_razones_fecundidad_menores_2008_2025.csv")
        df_b1["anio_num"] = pd.to_datetime(df_b1["anio"], errors="coerce").dt.year.astype(int)
        df_b1 = df_b1.sort_values(["cve_ent", "anio_num"])

        ents = ["Nacional"] + sorted([e for e in df_b1["nom_ent"].unique() if e != "Nacional"])
        ent_sel = st.selectbox("Entidad federativa:", ents, key="sel_b1")
        df_e = df_b1[df_b1["nom_ent"] == ent_sel]

        titulo_grafica(
            f"Fecundidad en Menores de 10 a 14 años — {ent_sel} (2008–2025)",
            "Evolución de tasas por cada mil niñas y nacimientos ajustados por edad exacta"
        )
        descripcion(
            "Muestra cómo han evolucionado los embarazos en niñas de 10 a 14 años desde 2008. "
            "Arriba se ven las tasas por cada mil niñas; abajo, el número total de nacimientos separados por edad exacta."
        )
        with st.container(border=True):
            fig_b1 = make_subplots(
                rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14, row_heights=[0.46, 0.54],
                subplot_titles=("Tasa (12–14) y Razón (10–14) por cada 1,000 niñas", "Nacimientos ajustados por edad exacta")
            )
            fig_b1.add_trace(go.Scatter(x=df_e["anio_num"], y=df_e["tasafec_12_14"], name="Tasa 12–14", mode="lines+markers", line=dict(color="#E76F51", width=2.8)), row=1, col=1)
            fig_b1.add_trace(go.Scatter(x=df_e["anio_num"], y=df_e["razon_10_14"], name="Razón 10–14", mode="lines+markers", line=dict(color="#264653", width=2.8, dash="dot")), row=1, col=1)
            for col, etiq, color in [
                ("nacajus_10", "10 años", "#264653"), ("nacajus_11", "11 años", "#2A9D8F"),
                ("nacajus_12", "12 años", "#E9C46A"), ("nacajus_13", "13 años", "#F4A261"), ("nacajus_14", "14 años", "#E76F51")
            ]:
                fig_b1.add_trace(go.Bar(x=df_e["anio_num"], y=df_e[col], name=etiq, marker_color=color), row=2, col=1)

            fig_b1.update_layout(template=TEMPLATE, barmode="stack", hovermode="x unified", height=700,
                                 margin=dict(l=60, r=25, t=50, b=95), legend=dict(orientation="h", y=-0.14, x=0.5, xanchor="center"))
            fig_b1.update_yaxes(title_text="Por 1,000 niñas", row=1, col=1)
            fig_b1.update_yaxes(title_text="Nacimientos", row=2, col=1)
            fig_b1.update_xaxes(title_text="Año", dtick=1, row=2, col=1)
            st.plotly_chart(fig_b1, use_container_width=True)

    with t2:
        titulo_grafica(
            "Evolución del Agente que Atendió el Parto en Menores (1990–2024)",
            "Participación porcentual histórica de personal médico, enfermeras/parteras y otros agentes"
        )
        descripcion(
            "Indica quién atendió el parto de madres menores de edad entre 1990 y 2024. "
            "Permite ver cómo la atención por personal médico ha crecido de forma constante frente a parteras u otras personas."
        )
        with st.container(border=True):
            df_b3 = leer_csv_raw("b3_base_agente_atendio_parto_menores_01990_2024.csv")
            df_b3["anio_num"] = pd.to_datetime(df_b3["anio"], errors="coerce").dt.year
            df_b3 = df_b3.dropna(subset=["anio_num"]).sort_values("anio_num")
            df_b3["anio_num"] = df_b3["anio_num"].astype(int)

            vista_p = st.radio("Visualización:", ["Composición Anual (Área 100%)", "Tendencia por Agente (Líneas)"], horizontal=True)
            agentes = {"medico": "Médico", "enfermero_partera": "Enfermero / Partera", "no_especificado": "No especificado", "otra_persona": "Otra persona"}

            fig_p = go.Figure()
            for i, (col, etiq) in enumerate(agentes.items()):
                color = PALETA[i % len(PALETA)]
                if vista_p.startswith("Composición"):
                    fig_p.add_trace(go.Scatter(x=df_b3["anio_num"], y=df_b3[col], name=etiq, mode="lines", stackgroup="one", line=dict(width=1.8, color=color)))
                else:
                    fig_p.add_trace(go.Scatter(x=df_b3["anio_num"], y=df_b3[col], name=etiq, mode="lines+markers", line=dict(width=2.2, color=color)))

            fig_p.update_layout(
                template=TEMPLATE, hovermode="x unified", height=540, margin=dict(l=60, r=25, t=25, b=110),
                xaxis=dict(title="Año", dtick=2, rangeslider=dict(visible=True, thickness=0.06)),
                yaxis=dict(title="Porcentaje de Partos (%)", ticksuffix="%", range=[0, 100] if vista_p.startswith("Composición") else None),
                legend=dict(orientation="h", y=-0.30, x=0.5, xanchor="center")
            )
            st.plotly_chart(fig_p, use_container_width=True)

    with t3:
        df_b2 = leer_csv_raw("b2_base_caract_mad_menores_pad_01990_2024_b.csv").sort_values("anio").reset_index(drop=True)
        dimensiones = {
            "Situación Conyugal de la Madre": [
                ("mad_sitcony_ulibre", "Unión libre", "#2A9D8F"), ("mad_sitcony_soltera", "Soltera", "#E9C46A"),
                ("mad_sitcony_casada", "Casada", "#E76F51"), ("mad_sitcony_separada", "Separada / Divorciada", "#F4A261"),
                ("mad_sitcony_otra", "Otra", "#8D99AE"), ("mad_sitcony_ne", "No especificado", "#CBD5E1"),
            ],
            "Edad del Padre": [
                ("pad_edad_015a19", "15 a 19 años", "#2A9D8F"), ("pad_edad_20a24", "20 a 24 años", "#E9C46A"),
                ("pad_edad_25a29", "25 a 29 años", "#F4A261"), ("pad_edad_30a34", "30 a 34 años", "#E76F51"),
                ("pad_edad_35ymas", "35 años y más", "#9B2226"), ("pad_edad_menor15", "Menor de 15 años", "#264653"),
                ("pad_edad_ne", "No especificado", "#CBD5E1"),
            ],
            "Escolaridad de la Madre": [
                ("mad_esc_primcompl", "Primaria completa", "#E9C46A"), ("mad_esc_sec", "Secundaria", "#2A9D8F"),
                ("mad_esc_priminc", "Primaria incompleta", "#E76F51"), ("mad_esc_otra", "Media superior / Otra", "#264653"),
                ("mad_esc_sinesc", "Sin escolaridad", "#9B2226"), ("mad_esc_ne", "No especificado", "#CBD5E1"),
            ],
            "Condición de Actividad (Madre vs. Padre)": [
                ("mad_trab_noremun", "Madre: No remunerado", "#E76F51"), ("pad_trab_remun", "Padre: Remunerado", "#264653"),
                ("pad_trab_ne", "Padre: No especificado", "#94A3B8"), ("mad_trab_ne", "Madre: No especificado", "#CBD5E1"),
                ("pad_trab_noremun", "Padre: No remunerado", "#E9C46A"), ("mad_trab_remun", "Madre: Remunerado", "#2A9D8F"),
            ],
            "Residencia y Reincidencia (Hijos)": [
                ("mad_hnv_01", "1 hijo nacido vivo", "#E9C46A"), ("mad_lugres_urbana", "Residencia: Urbana", "#264653"),
                ("mad_lugres_ne", "Residencia: No especificado", "#CBD5E1"), ("mad_lugres_rural", "Residencia: Rural", "#2A9D8F"),
                ("mad_hnv_2", "2 hijos nacidos vivos", "#F4A261"), ("mad_hnv_3", "3 hijos nacidos vivos", "#E76F51"),
                ("mad_hnv_4omas", "4 o más hijos", "#9B2226"),
            ],
        }

        dim_sel = st.selectbox("Dimensión a explorar:", list(dimensiones.keys()))
        titulo_grafica(
            f"Perfil de Madres Menores y Padres: {dim_sel} (1990–2024)",
            "Comparativo directo 1990 vs. 2024 y serie histórica continua a nivel nacional"
        )
        descripcion(
            "Compara el perfil de las madres menores y los padres entre 1990 y 2024 (estado civil, edad del padre, escolaridad, "
            "trabajo y lugar de residencia). Las barras superiores muestran el cambio entre ambos años y las líneas inferiores toda la historia."
        )
        with st.container(border=True):
            series_ord = sorted(dimensiones[dim_sel], key=lambda s: df_b2.loc[df_b2["anio"] == 2024, s[0]].values[0], reverse=True)
            cats = [s[1] for s in series_ord]
            v1990 = [df_b2.loc[df_b2["anio"] == 1990, s[0]].values[0] for s in series_ord]
            v2024 = [df_b2.loc[df_b2["anio"] == 2024, s[0]].values[0] for s in series_ord]

            fig_b2 = make_subplots(
                rows=2, cols=1, vertical_spacing=0.22, row_heights=[0.46, 0.54],
                subplot_titles=("Comparativo Directo: 1990 vs. 2024", "Evolución Histórica Continua (1990–2024)")
            )
            fig_b2.add_trace(go.Bar(y=cats, x=v1990, name="1990", orientation="h", marker_color="#94A3B8", text=[f"{v:.1f}%" for v in v1990], textposition="outside"), row=1, col=1)
            fig_b2.add_trace(go.Bar(y=cats, x=v2024, name="2024", orientation="h", marker_color="#264653", text=[f"{v:.1f}%" for v in v2024], textposition="outside"), row=1, col=1)
            for col, etiq, color in series_ord:
                fig_b2.add_trace(go.Scatter(x=df_b2["anio"], y=df_b2[col], name=etiq, mode="lines+markers", line=dict(color=color, width=2.4)), row=2, col=1)

            fig_b2.update_layout(template=TEMPLATE, barmode="group", height=840, margin=dict(l=170, r=45, t=45, b=95), legend=dict(orientation="h", y=-0.10, x=0.5, xanchor="center"))
            fig_b2.update_xaxes(title_text="Porcentaje (%)", range=[0, 112], row=1, col=1)
            fig_b2.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=cats, automargin=True, row=1, col=1)
            fig_b2.update_xaxes(title_text="Año", dtick=2, row=2, col=1)
            fig_b2.update_yaxes(title_text="Porcentaje (%)", range=[0, 102], row=2, col=1)
            st.plotly_chart(fig_b2, use_container_width=True)

# ==============================================================================
# 4. ANTICONCEPCIÓN Y PLANEACIÓN (5 PESTAÑAS DE ANCHO COMPLETO)
# ==============================================================================
elif seccion == "💊 Anticoncepción y Planeación":
    t1, t2, t3, t4, t5 = st.tabs([
        "📅 Planeación",
        "✅ Demanda Satisfecha",
        "⚠️ Necesidad Insatisfecha",
        "🧬 Métodos por Edad",
        "👨 Participación Masculina"
    ])

    with t1:
        titulo_grafica(
            "Planeación de Embarazos en México (2009–2023)",
            "Ranking estatal de embarazos no planeados en 2023 y evolución nacional por grupo de edad"
        )
        descripcion(
            "A la izquierda se ordenan los estados con mayor porcentaje de embarazos no planeados en 2023. "
            "A la derecha se observa cómo ha cambiado este indicador por edad desde 2009, destacando que las jóvenes de 15 a 19 años tienen el porcentaje más alto."
        )
        with st.container(border=True):
            df_plan = leer_csv_raw("Planeacion_Embarazos_2009_2023.csv")
            df_plan["anio"] = pd.to_numeric(df_plan["anio"], errors="coerce")
            df_plan["no_planeado"] = pd.to_numeric(df_plan["no_planeado"], errors="coerce")

            df_p23 = df_plan[(df_plan["anio"] == 2023) & (df_plan["gpo_edad"] == "Total") & (df_plan["nom_ent"] != "Nacional")].sort_values("no_planeado", ascending=True)
            grupos = ["De 15 a 19 años", "De 20 a 24 años", "De 25 a 29 años", "De 30 a 34 años", "De 35 a 39 años", "Total"]
            df_pnac = df_plan[(df_plan["nom_ent"] == "Nacional") & (df_plan["gpo_edad"].isin(grupos))]

            fig_plan = make_subplots(rows=1, cols=2, column_widths=[0.52, 0.48], horizontal_spacing=0.14,
                                     subplot_titles=("Ranking Estatal: No Planeado 2023 (%)", "Evolución Nacional por Edad (2009–2023)"))
            fig_plan.add_trace(go.Bar(y=df_p23["nom_ent"], x=df_p23["no_planeado"], orientation="h",
                                      marker=dict(color=df_p23["no_planeado"], colorscale="Tealrose", showscale=False),
                                      text=df_p23["no_planeado"].map(lambda v: f"{v:.1f}%"), textposition="outside", showlegend=False), row=1, col=1)
            col_e = {"De 15 a 19 años": "#E76F51", "De 20 a 24 años": "#F4A261", "De 25 a 29 años": "#2A9D8F", "De 30 a 34 años": "#264653", "De 35 a 39 años": "#8D99AE", "Total": "#111827"}
            for gpo in grupos:
                sub = df_pnac[df_pnac["gpo_edad"] == gpo].sort_values("anio")
                if not sub.empty:
                    fig_plan.add_trace(go.Scatter(x=sub["anio"], y=sub["no_planeado"], name=gpo, mode="lines+markers",
                                                  line=dict(color=col_e[gpo], width=3 if gpo in ["De 15 a 19 años", "Total"] else 1.8, dash="dot" if gpo == "Total" else "solid")), row=1, col=2)
            fig_plan.update_layout(template=TEMPLATE, height=820, margin=dict(l=155, r=35, t=45, b=85), legend=dict(orientation="h", y=-0.09, x=0.5, xanchor="center"))
            fig_plan.update_xaxes(title_text="Porcentaje (%)", range=[0, 62], row=1, col=1)
            fig_plan.update_yaxes(automargin=True, row=1, col=1)
            fig_plan.update_xaxes(title_text="Año", dtick=4, row=1, col=2)
            fig_plan.update_yaxes(title_text="Porcentaje (%)", range=[15, 55], row=1, col=2)
            st.plotly_chart(fig_plan, use_container_width=True)

    with t2:
        car_sel = st.selectbox("Segmentar por:", ["Grupos de edad", "Nivel de escolaridad", "Lugar de residencia", "Condición indígena", "Discapacidad", "Paridez"])
        titulo_grafica(
            f"Demanda Satisfecha de Anticonceptivos por {car_sel} (2014–2023)",
            "Comparativo nacional del acceso efectivo a métodos anticonceptivos"
        )
        descripcion(
            "Muestra qué porcentaje de mujeres que desean usar anticonceptivos logra acceder a ellos (demanda satisfecha) en 2014, 2018 y 2023. "
            "Cambia la categoría en el menú superior para comparar por edad, escolaridad, zona rural/urbana o condición indígena."
        )
        with st.container(border=True):
            df_ds = leer_csv_raw("ds_mefsa.csv")
            df_ds["Demanda_Satisfecha"] = pd.to_numeric(df_ds["Demanda_Satisfecha"], errors="coerce")
            df_ds["Anio"] = pd.to_numeric(df_ds["Anio"], errors="coerce")
            df_ds_nac = df_ds[(df_ds["Entidad"] == "Nacional") & (df_ds["Demanda_Satisfecha"].notna())]

            piv = df_ds_nac[df_ds_nac["Caracteristicas_seleccionadas"] == car_sel].pivot_table(index="Grupo", columns="Anio", values="Demanda_Satisfecha", aggfunc="mean").reset_index()
            piv = piv.sort_values(2023 if 2023 in piv.columns else piv.columns[-1], ascending=False)

            fig_ds = go.Figure()
            for anio, color in [(2014, "#CBD5E1"), (2018, "#2A9D8F"), (2023, "#264653")]:
                if anio in piv.columns:
                    fig_ds.add_trace(go.Bar(x=piv["Grupo"], y=piv[anio], name=str(anio), marker_color=color,
                                            text=piv[anio].map(lambda v: f"{v:.1f}%" if pd.notna(v) else ""), textposition="outside"))
            fig_ds.update_layout(template=TEMPLATE, barmode="group", height=540, margin=dict(l=60, r=30, t=30, b=95),
                                 yaxis=dict(title="Demanda Satisfecha (%)", range=[0, 110]), xaxis=dict(title="Grupo", automargin=True),
                                 legend=dict(orientation="h", y=-0.22, x=0.5, xanchor="center"))
            st.plotly_chart(fig_ds, use_container_width=True)

    with t3:
        df_nia = leer_csv_raw("nia_mefsa.csv")
        df_nia["NIA_para_Espaciar"] = pd.to_numeric(df_nia["NIA_para_Espaciar"], errors="coerce")
        df_nia["NIA_para_Limitar"] = pd.to_numeric(df_nia["NIA_para_Limitar"], errors="coerce")
        df_nia["NIA_Total"] = df_nia["NIA_para_Espaciar"] + df_nia["NIA_para_Limitar"]
        df_n23 = df_nia[(df_nia["Anio"] == 2023) & (df_nia["Caracteristicas_seleccionadas"].isin(["Grupos de edad", "Nivel de escolaridad", "Lugar de residencia", "Condición indígena"])) & (df_nia["NIA_Total"].notna())]

        ents_n = ["Nacional"] + sorted([e for e in df_n23["Entidad"].unique() if e != "Nacional"])
        ent_n = st.selectbox("Entidad federativa:", ents_n, key="sel_nia")

        titulo_grafica(
            f"Necesidad Insatisfecha de Anticonceptivos (NIA) — {ent_n} (2023)",
            "Desglose entre necesidad para espaciar y para limitar embarazos por grupo sociodemográfico"
        )
        descripcion(
            "Representa a las mujeres que desean espaciar o evitar embarazos pero no están usando ningún método anticonceptivo. "
            "Mientras más larga sea la barra, mayor es la brecha de atención en ese grupo."
        )
        with st.container(border=True):
            sub_n = df_n23[df_n23["Entidad"] == ent_n].copy()
            sub_n["Etiqueta"] = sub_n["Caracteristicas_seleccionadas"] + " — " + sub_n["Grupo"]
            sub_n = sub_n.sort_values("NIA_Total", ascending=True)

            fig_nia = go.Figure()
            fig_nia.add_trace(go.Bar(y=sub_n["Etiqueta"], x=sub_n["NIA_para_Espaciar"], name="Para espaciar hijos", orientation="h", marker_color="#F4A261",
                                     text=sub_n["NIA_para_Espaciar"].map(lambda v: f"{v:.1f}%"), textposition="inside"))
            fig_nia.add_trace(go.Bar(y=sub_n["Etiqueta"], x=sub_n["NIA_para_Limitar"], name="Para limitar hijos", orientation="h", marker_color="#E76F51",
                                     text=sub_n["NIA_para_Limitar"].map(lambda v: f"{v:.1f}%"), textposition="inside"))
            fig_nia.update_layout(template=TEMPLATE, barmode="stack", height=640, margin=dict(l=260, r=30, t=25, b=80),
                                  xaxis_title="Porcentaje de Mujeres en Edad Fértil (%)", yaxis=dict(automargin=True),
                                  legend=dict(orientation="h", y=-0.14, x=0.5, xanchor="center"))
            st.plotly_chart(fig_nia, use_container_width=True)

    with t4:
        anio_m = st.radio("Año de consulta:", [2023, 2018, 2014], horizontal=True)
        titulo_grafica(
            f"Prevalencia por Método Anticonceptivo y Grupo de Edad — Nacional ({anio_m})",
            "Ranking de los 10 métodos principales y mapa de calor por edad (15 a 49 años)"
        )
        descripcion(
            "Muestra cuáles son los métodos anticonceptivos más usados en México (izquierda) y cómo cambia su preferencia según la edad (derecha). "
            "Los colores más oscuros en el cuadro derecho indican mayor uso: en jóvenes predominan el condón y el implante, mientras que en adultas predomina la operación femenina."
        )
        with st.container(border=True):
            df_met = leer_csv_raw("prevalencia_ma_mefsa_prevalencia_x_met.csv")
            df_met["Anio"] = pd.to_numeric(df_met["Anio"], errors="coerce")
            metodos_cols = {
                "Operacion_femenina_OTB_o_ligadura_de_trompas": "Operación femenina (OTB)",
                "Condon_o_preservativo_masculino": "Condón masculino",
                "DIU_dispositivo_o_aparato_de_cobre": "DIU de cobre / aparato",
                "Implante_anticonceptivo_subdermico_o_Norplant": "Implante subdérmico",
                "Inyecciones_o_ampolletas_anticonceptivas": "Inyecciones / ampolletas",
                "Pastillas_anticonceptivas": "Pastillas anticonceptivas",
                "Operacion_masculina_o_vasectomia": "Vasectomía",
                "Retiro_o_coito_interrumpido": "Retiro / coito interrumpido",
                "Ritmo_calendario_Billings_o_abstinencia_periodica": "Ritmo / abstinencia",
                "Parche_anticonceptivo": "Parche anticonceptivo",
            }
            for col in metodos_cols:
                df_met[col] = pd.to_numeric(df_met[col], errors="coerce").fillna(0)

            grupos_ed = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]
            df_mnac = df_met[df_met["Entidad"] == "Nacional"]
            fila_t = df_mnac[(df_mnac["Anio"] == anio_m) & (df_mnac["Caracteristicas_seleccionadas"] == "Total")].iloc[0]
            ranking = sorted([(c, n, fila_t[c]) for c, n in metodos_cols.items()], key=lambda x: x[2], reverse=True)
            c_ord, n_ord, v_ord = [r[0] for r in ranking], [r[1] for r in ranking], [r[2] for r in ranking]

            sub_e = df_mnac[(df_mnac["Anio"] == anio_m) & (df_mnac["Caracteristicas_seleccionadas"].isin(grupos_ed))].set_index("Caracteristicas_seleccionadas").reindex(grupos_ed)
            z_mat = [sub_e[c].tolist() for c in c_ord]

            fig_met = make_subplots(rows=1, cols=2, column_widths=[0.44, 0.56], horizontal_spacing=0.10,
                                    subplot_titles=(f"Ranking Nacional ({anio_m})", f"Prevalencia por Edad ({anio_m})"))
            fig_met.add_trace(go.Bar(y=n_ord, x=v_ord, orientation="h", marker_color="#264653", text=[f"{v:.1f}%" for v in v_ord], textposition="outside"), row=1, col=1)
            fig_met.add_trace(go.Heatmap(z=z_mat, x=grupos_ed, y=n_ord, colorscale="YlGnBu", zmin=0, zmax=58,
                                         text=[[f"{v:.1f}%" for v in row] for row in z_mat], texttemplate="%{text}", textfont=dict(size=10), colorbar=dict(title="% Uso")), row=1, col=2)
            fig_met.update_layout(template=TEMPLATE, height=580, margin=dict(l=185, r=30, t=45, b=50), showlegend=False)
            fig_met.update_xaxes(title_text="Prevalencia (%)", range=[0, 46], row=1, col=1)
            fig_met.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=n_ord, automargin=True, row=1, col=1)
            fig_met.update_xaxes(title_text="Grupo de Edad (años)", row=1, col=2)
            fig_met.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=n_ord, showticklabels=False, row=1, col=2)
            st.plotly_chart(fig_met, use_container_width=True)

    with t5:
        titulo_grafica(
            "Participación Masculina en el Uso de Métodos Anticonceptivos (2014–2023)",
            "Evolución nacional por método y entidades con mayor participación en 2023"
        )
        descripcion(
            "Analiza qué tanto participan los hombres en la anticoncepción (condón, vasectomía, retiro y ritmo). "
            "A la izquierda se ve el avance nacional desde 2014 y a la derecha los 12 estados con mayor participación masculina en 2023."
        )
        with st.container(border=True):
            df_masc = leer_csv_raw("prevalencia_ma_mefsa_part_masculina_x_met.csv")
            met_m = ["Condon", "Vasectomia", "Retiro", "Ritmo"]
            for m in met_m:
                df_masc[m] = pd.to_numeric(df_masc[m], errors="coerce")
            df_masc["Total_Masculino"] = df_masc[met_m].sum(axis=1)
            df_m_nac = df_masc[df_masc["Entidad"] == "Nacional"].sort_values("Anio")
            df_m_top = df_masc[(df_masc["Anio"] == 2023) & (df_masc["Entidad"] != "Nacional")].sort_values("Total_Masculino", ascending=True).tail(12)

            fig_masc = make_subplots(rows=1, cols=2, column_widths=[0.46, 0.54], horizontal_spacing=0.16,
                                     subplot_titles=("Evolución Nacional por Método", "Top 12 Estados con Mayor Participación (2023)"))
            col_m = {"Condon": "#264653", "Vasectomia": "#2A9D8F", "Retiro": "#E9C46A", "Ritmo": "#F4A261"}
            nom_m = {"Condon": "Condón masculino", "Vasectomia": "Vasectomía", "Retiro": "Retiro", "Ritmo": "Ritmo"}
            for m in met_m:
                fig_masc.add_trace(go.Bar(x=df_m_nac["Anio"].astype(str), y=df_m_nac[m], name=nom_m[m], marker_color=col_m[m], text=df_m_nac[m].map(lambda v: f"{v:.1f}%"), textposition="outside"), row=1, col=1)
            for m in met_m:
                fig_masc.add_trace(go.Bar(y=df_m_top["Entidad"], x=df_m_top[m], name=nom_m[m], orientation="h", marker_color=col_m[m], showlegend=False), row=1, col=2)
            fig_masc.update_layout(template=TEMPLATE, barmode="stack", height=540, margin=dict(l=60, r=30, t=45, b=85), legend=dict(orientation="h", y=-0.18, x=0.5, xanchor="center"))
            for trace in fig_masc.data[:4]:
                trace.offsetgroup = trace.name
            fig_masc.update_yaxes(title_text="Prevalencia (%)", range=[0, 19], row=1, col=1)
            fig_masc.update_xaxes(title_text="Año", row=1, col=1)
            fig_masc.update_xaxes(title_text="Suma prevalencia masculina (%)", row=1, col=2)
            fig_masc.update_yaxes(automargin=True, row=1, col=2)
            st.plotly_chart(fig_masc, use_container_width=True)

# ==============================================================================
# 5. PRONÓSTICO (2026 - 2030)
# ==============================================================================
elif seccion == "📈 Pronóstico (2026–2030)":
    df_pred = leer_csv_raw("b1_base_tasas_razones_fecundidad_menores_2008_2025.csv")
    df_pred["anio_num"] = pd.to_datetime(df_pred["anio"], errors="coerce").dt.year.astype(int)
    ents_p = ["Nacional"] + sorted([e for e in df_pred["nom_ent"].unique() if e != "Nacional"])
    ent_p = st.selectbox("Entidad a proyectar:", ents_p)

    titulo_grafica(
        f"Pronóstico de Fecundidad en Menores de 12 a 14 años — {ent_p} (2026–2030)",
        "Validación con datos reales 2023–2025 y proyección comparativa (lineal vs. polinomial)"
    )
    descripcion(
        "Proyecta cuántos nacimientos por cada mil niñas de 12 a 14 años podrían ocurrir entre 2026 y 2030 si se mantiene "
        "la tendencia histórica. Se comparan dos modelos matemáticos (lineal y curvo) y se indica cuál tuvo menor error (MAE) al predecir 2023–2025."
    )

    serie = df_pred[df_pred["nom_ent"] == ent_p][["anio_num", "tasafec_12_14"]].dropna().sort_values("anio_num")
    X, y = serie["anio_num"].values, serie["tasafec_12_14"].values
    anios_fut = np.arange(2026, 2031)

    mae_lin = np.mean(np.abs(y[-3:] - np.polyval(np.polyfit(X[:-3], y[:-3], 1), X[-3:])))
    mae_pol = np.mean(np.abs(y[-3:] - np.polyval(np.polyfit(X[:-3], y[:-3], 2), X[-3:])))
    pred_lin = np.clip(np.polyval(np.polyfit(X, y, 1), anios_fut), 0, None)
    pred_pol = np.clip(np.polyval(np.polyfit(X, y, 2), anios_fut), 0, None)

    m1, m2, m3 = st.columns(3)
    m1.metric("Error Lineal (MAE 2023–2025)", f"{mae_lin:.3f}")
    m2.metric("Error Polinomial (MAE 2023–2025)", f"{mae_pol:.3f}")
    m3.metric("Modelo Más Preciso", "Regresión Lineal" if mae_lin <= mae_pol else "Polinomial g2")

    st.write("")
    col_g, col_t = st.columns([2.2, 1])
    with col_g:
        with st.container(border=True):
            fig_pred = go.Figure()
            fig_pred.add_trace(go.Scatter(x=X, y=y, name="Histórico (2008–2025)", mode="lines+markers", line=dict(color="#264653", width=3)))
            fig_pred.add_trace(go.Scatter(x=np.concatenate([[X[-1]], anios_fut]), y=np.concatenate([[y[-1]], pred_lin]), name="Pronóstico Lineal", mode="lines+markers", line=dict(color="#2A9D8F", width=2.5, dash="dash")))
            fig_pred.add_trace(go.Scatter(x=np.concatenate([[X[-1]], anios_fut]), y=np.concatenate([[y[-1]], pred_pol]), name="Pronóstico Polinomial g2", mode="lines+markers", line=dict(color="#E76F51", width=2.5, dash="dot")))
            fig_pred.add_vline(x=2025, line_dash="dash", line_color="#94A3B8", annotation_text="Inicio pronóstico")
            fig_pred.update_layout(
                template=TEMPLATE, hovermode="x unified", height=500, margin=dict(l=55, r=20, t=25, b=70),
                xaxis=dict(title="Año", dtick=2), yaxis=dict(title="Tasa por cada 1,000 niñas"),
                legend=dict(orientation="h", y=-0.20, x=0.5, xanchor="center")
            )
            st.plotly_chart(fig_pred, use_container_width=True)

    with col_t:
        with st.container(border=True):
            st.markdown(f"**Proyección ({ent_p})**")
            df_res = pd.DataFrame({
                "Año": anios_fut,
                "Lineal": np.round(pred_lin, 2),
                "Polinomial g2": np.round(pred_pol, 2)
            })
            st.dataframe(df_res, hide_index=True, use_container_width=True)
