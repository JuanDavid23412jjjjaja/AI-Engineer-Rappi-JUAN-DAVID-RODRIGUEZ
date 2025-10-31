
import streamlit as st
import google.generativeai as genai
import pandas as pd
import numpy as np
from google.colab import auth
import gspread
from google.auth import default
from difflib import get_close_matches

# ==============================================================================
# SECCIÓN 1: CARGA DE DATOS (Sin cambios)
# ==============================================================================
@st.cache_data(ttl=3600)
def load_and_process_data():
    try:
        auth.authenticate_user()
        creds, _ = default()
        gc = gspread.authorize(creds)
        spreadsheet = gc.open_by_key('1qEP-iZOrpVvGDFL-6VG66zAS6_OaaoKL1y7LV4GlQAU')
        df_metrics = pd.DataFrame(spreadsheet.get_worksheet(0).get_all_records())
        df_orders = pd.DataFrame(spreadsheet.get_worksheet(1).get_all_records())
    except Exception as e:
        st.warning(f"Autenticación de Colab falló, usando carga pública.")
        sheet_id = '1qEP-iZOrpVvGDFL-6VG66zAS6_OaaoKL1y7LV4GlQAU'
        url_metrics = f'https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=0'
        url_orders = f'https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=1699014404'
        df_metrics = pd.read_csv(url_metrics)
        df_orders = pd.read_csv(url_orders)

    id_vars_metrics = [col for col in ['COUNTRY', 'CITY', 'ZONE', 'ZONE_TYPE', 'ZONE_PRIORITIZATION', 'METRIC'] if col in df_metrics.columns]
    value_vars_metrics = [f'L{i}W_ROLL' for i in range(8, -1, -1) if f'L{i}W_ROLL' in df_metrics.columns]
    df_metrics_long = pd.melt(df_metrics, id_vars=id_vars_metrics, value_vars=value_vars_metrics, var_name='week_label', value_name='metric_value')
    df_metrics_long['metric_value'] = pd.to_numeric(df_metrics_long['metric_value'], errors='coerce')
    id_vars_orders = [col for col in ['COUNTRY', 'CITY', 'ZONE', 'METRIC'] if col in df_orders.columns]
    value_vars_orders = [f'L{i}W' for i in range(8, -1, -1) if f'L{i}W' in df_orders.columns]
    df_orders_long = pd.melt(df_orders, id_vars=id_vars_orders, value_vars=value_vars_orders, var_name='week_label', value_name='metric_value')
    df_orders_long['metric_value'] = pd.to_numeric(df_orders_long['metric_value'], errors='coerce')
    def extract_weeks_ago(df):
        df['weeks_ago'] = df['week_label'].str.extract(r'L(\d+)W').astype(int)
        df['weeks_ago'] = -df['weeks_ago']
        df.loc[df['week_label'].str.contains('L0W'), 'weeks_ago'] = 0
        return df.drop(columns=['week_label'])
    df_metrics_long = extract_weeks_ago(df_metrics_long)
    df_orders_long = extract_weeks_ago(df_orders_long)
    zone_info = df_metrics[['COUNTRY', 'CITY', 'ZONE', 'ZONE_TYPE', 'ZONE_PRIORITIZATION']].drop_duplicates()
    df_orders_long = pd.merge(df_orders_long, zone_info, on=['COUNTRY', 'CITY', 'ZONE'], how='left')
    df_final = pd.concat([df_metrics_long, df_orders_long], ignore_index=True)
    df_final.dropna(subset=['metric_value'], inplace=True)
    percentage_metrics = ['% PRO Users Who Breakeven', '% Restaurants Sessions With Optimal Assortment','Lead Penetration', 'MLTV Top Verticals Adoption', 'Non-Pro PTC > OP','Perfect Orders', 'Pro Adoption (Last Week Status)', 'Restaurants SS > ATC CVR','Restaurants SST > SS CVR', 'Retail SST > SS CVR', 'Turbo Adoption']
    for metric in percentage_metrics:
        mask = (df_final['METRIC'] == metric) & (df_final['metric_value'] > 1)
        if mask.any(): df_final.loc[mask, 'metric_value'] = 1
    return df_final
df_processed = load_and_process_data()


# ==============================================================================
# SECCIÓN 2: DEFINICIÓN DE HERRAMIENTAS DE ANÁLISIS (Sin cambios, ya es robusta)
# ==============================================================================
AVAILABLE_METRICS = df_processed['METRIC'].unique().tolist()

def find_anomalies(change_threshold=0.10):
    # Pivotea el df para tener las semanas como columnas
    df_pivot = df_processed.pivot_table(index=['COUNTRY', 'CITY', 'ZONE', 'METRIC'], columns='weeks_ago', values='metric_value')

    # Asegúrate de que las columnas de la semana actual y la anterior existan
    if 0 not in df_pivot.columns or -1 not in df_pivot.columns:
        return pd.DataFrame()

    df_pivot['pct_change'] = (df_pivot[0] - df_pivot[-1]) / df_pivot[-1]

    # Filtrar anomalías significativas
    anomalies = df_pivot[df_pivot['pct_change'].abs() > change_threshold]
    return anomalies.reset_index()[['COUNTRY', 'CITY', 'ZONE', 'METRIC', 'pct_change']].head(5)

def find_worrying_trends(num_weeks=3):
    trends = []
    # Agrupamos por cada zona y métrica para analizar su serie temporal
    for group, data in df_processed.groupby(['COUNTRY', 'CITY', 'ZONE', 'METRIC']):
        data = data.sort_values('weeks_ago', ascending=False).head(num_weeks)
        if len(data) < num_weeks:
            continue

        # Comprueba si hay un deterioro consistente (el valor siempre baja)
        is_worrying = all(data['metric_value'].iloc[i] < data['metric_value'].iloc[i+1] for i in range(num_weeks-1))

        if is_worrying:
            trends.append(group)

    return trends[:5] # Devolvemos las primeras 5 encontradas

def map_metric_name(user_metric_name: str) -> str:
    if not user_metric_name: return None
    clean_user_name = user_metric_name.lower().strip()
    nicknames = { 'pro': 'Pro Adoption (Last Week Status)', 'turbo': 'Turbo Adoption', 'perfectas': 'Perfect Orders', 'perfect': 'Perfect Orders', 'ganancia': 'Gross Profit UE', 'profit': 'Gross Profit UE', 'lead': 'Lead Penetration' }
    for nick, official in nicknames.items():
        if nick in clean_user_name: return official
    matches = get_close_matches(clean_user_name, AVAILABLE_METRICS, n=1, cutoff=0.7)
    if matches: return matches[0]
    return None
def handle_result(result):
    if isinstance(result, pd.DataFrame): return result.to_dict(orient='records')
    return result
def get_ranked_zones(metric: str, n: int = 5, order: str = 'mejor', weeks_ago: int = 0, geo_level: str = 'ZONE', filter_country: str = None):
    """
    Obtiene un ranking para una métrica. Puede filtrar por país si se especifica.

    Args:
        metric (str): La métrica a evaluar.
        n (int): El número de resultados.
        order (str): 'mejor' (alto) o 'peor' (bajo).
        weeks_ago (int): 0 para la semana actual.
        geo_level (str): 'ZONE', 'CITY', o 'COUNTRY'.
        filter_country (str, optional): El código de un país (ej. 'CO') para filtrar los resultados.
    """
    n = int(n)
    mapped_metric = map_metric_name(metric)
    if not mapped_metric: return f"Error: La métrica '{metric}' no es reconocida."

    ascending_order = True if order == 'peor' else False
    df_filtered = df_processed[(df_processed['weeks_ago'] == weeks_ago) & (df_processed['METRIC'] == mapped_metric)]

    # --- ¡LA MEJORA ESTÁ AQUÍ! ---
    if filter_country:
        df_filtered = df_filtered[df_filtered['COUNTRY'].str.lower() == filter_country.lower()]
        if df_filtered.empty:
            return f"Info: No se encontraron datos para la métrica '{mapped_metric}' en el país '{filter_country}'."

    if df_filtered.empty: return f"Error: No hay datos para la métrica '{mapped_metric}'."

    if geo_level == 'ZONE':
        result = df_filtered.sort_values('metric_value', ascending=ascending_order).head(n)[['COUNTRY', 'CITY', 'ZONE', 'metric_value']]
    else:
        agg_function = 'sum' if mapped_metric == 'Orders' else 'mean'
        df_agg = df_filtered.groupby(geo_level)['metric_value'].agg(agg_function).reset_index()
        result = df_agg.sort_values('metric_value', ascending=ascending_order).head(n)

    return handle_result(result)
# --- Pega esta función DENTRO de tu celda %%writefile, reemplazando la antigua ---

def get_temporal_trend(metric: str, zone: str, city: str, country: str, num_weeks: int = 8):
    """
    Obtiene la evolución de una métrica para una zona específica a lo largo del tiempo.
    Esta versión es robusta a acentos y caracteres especiales.
    """
    num_weeks = int(num_weeks)
    mapped_metric = map_metric_name(metric)
    if not mapped_metric: return f"Error: La métrica '{metric}' no es reconocida."

    # --- ¡LA SOLUCIÓN ESTÁ AQUÍ! ---
    # 1. Función para normalizar texto: quitar acentos, convertir a minúsculas.
    import unicodedata
    def normalize_text(text):
        if not isinstance(text, str): return text
        return ''.join(c for c in unicodedata.normalize('NFD', text)
                       if unicodedata.category(c) != 'Mn').lower()

    # 2. Aplicamos la normalización ANTES de comparar
    # Creamos columnas temporales normalizadas en el DataFrame para la búsqueda
    df_temp = df_processed.copy()
    df_temp['norm_zone'] = df_temp['ZONE'].apply(normalize_text)
    df_temp['norm_city'] = df_temp['CITY'].apply(normalize_text)
    
    # Normalizamos el input del usuario
    norm_zone_input = normalize_text(zone)
    norm_city_input = normalize_text(city)
    
    # 3. Filtramos usando los textos normalizados
    trend_df = df_temp[
        (df_temp['METRIC'] == mapped_metric) &
        (df_temp['norm_zone'].str.contains(norm_zone_input)) &
        (df_temp['norm_city'] == norm_city_input) &
        (df_temp['COUNTRY'].str.lower() == country.lower()) &
        (df_temp['weeks_ago'] >= -(num_weeks - 1))
    ]

    if trend_df.empty:
        return f"Error: No se encontraron datos para '{mapped_metric}' en una zona que contenga '{zone}' en {city}, {country}."
        
    result = trend_df.groupby('weeks_ago')['metric_value'].mean().reset_index().sort_values('weeks_ago')
    return handle_result(result)
# --- Pega esta función DENTRO de tu celda %%writefile, reemplazando la antigua ---

def compare_segments(metric: str, segment_by: str, weeks_ago: int = 0, filter_country: str = None):
    """
    Compara una métrica entre diferentes segmentos de negocio.
    Args:
        segment_by (str): Usa 'ZONE_TYPE' para 'Wealthy' vs 'Non Wealthy', o 'ZONE_PRIORITIZATION' para 'High Priority', etc.
    """
    mapped_metric = map_metric_name(metric)
    if not mapped_metric: return f"Error: La métrica '{metric}' no es reconocida."
    if segment_by not in ['ZONE_TYPE', 'ZONE_PRIORITIZATION']: return "Error: Solo se puede segmentar por 'ZONE_TYPE' o 'ZONE_PRIORITIZATION'."
    df_filtered = df_processed[(df_processed['weeks_ago'] == weeks_ago) & (df_processed['METRIC'] == mapped_metric)]
    if filter_country: df_filtered = df_filtered[df_filtered['COUNTRY'].str.lower() == filter_country.lower()]
    if df_filtered.empty: return "Error: No se encontraron datos para los filtros aplicados."
    agg_function = 'sum' if mapped_metric == 'Orders' else 'mean'

    # Esta es la versión final y correcta. No hay más renombramientos.
    result = df_filtered.groupby(segment_by)['metric_value'].agg(agg_function).reset_index()

    return handle_result(result)
def get_aggregate_metric(metric: str, geo_level: str, weeks_ago: int = 0):
    mapped_metric = map_metric_name(metric)
    if not mapped_metric: return f"Error: La métrica '{metric}' no es reconocida."
    df_filtered = df_processed[(df_processed['weeks_ago'] == weeks_ago) & (df_processed['METRIC'] == mapped_metric)]
    if df_filtered.empty: return f"Error: No se encontraron datos."
    agg_function = 'sum' if mapped_metric == 'Orders' else 'mean'
    agg_name = 'total_orders' if mapped_metric == 'Orders' else f'average_{mapped_metric}'
    grouping_columns = ['COUNTRY', 'CITY'] if geo_level == 'CITY' else ['COUNTRY']
    agg_df = df_filtered.groupby(grouping_columns)['metric_value'].agg(agg_function).reset_index()
    result = agg_df.rename(columns={'metric_value': agg_name}).sort_values(agg_name, ascending=False)
    return handle_result(result)
def find_multivariable_zones(metric_high: str, metric_low: str, weeks_ago: int = 0, filter_country: str = None):
    mapped_metric_high = map_metric_name(metric_high)
    mapped_metric_low = map_metric_name(metric_low)
    if not mapped_metric_high or not mapped_metric_low: return f"Error: Una o ambas métricas no son reconocidas."
    df_week = df_processed[df_processed['weeks_ago'] == weeks_ago].copy()
    if filter_country: df_week = df_week[df_week['COUNTRY'].str.lower() == filter_country.lower()]
    df_metric_high = df_week[df_week['METRIC'] == mapped_metric_high]
    df_metric_low = df_week[df_week['METRIC'] == mapped_metric_low]
    if df_metric_high.empty or df_metric_low.empty: return "Error: No hay suficientes datos."
    zones_high = df_metric_high[df_metric_high['metric_value'] > df_metric_high.groupby('COUNTRY')['metric_value'].transform('mean')]
    zones_low = df_metric_low[df_metric_low['metric_value'] < df_metric_low.groupby('COUNTRY')['metric_value'].transform('mean')]
    common_zones = pd.merge(zones_high, zones_low, on=['COUNTRY', 'CITY', 'ZONE'])
    if common_zones.empty: return "Info: No se encontraron zonas que cumplan ambos criterios."
    result = common_zones[['COUNTRY', 'CITY', 'ZONE']].head(10)
    return handle_result(result)
def find_growth_drivers(growth_metric: str = 'Orders', num_weeks: int = 5, n_zones: int = 3, filter_country: str = None):
    n_zones = int(n_zones); num_weeks = int(num_weeks)
    start_week, end_week = -(num_weeks - 1), 0
    df_analysis = df_processed.copy()
    if filter_country: df_analysis = df_analysis[df_analysis['COUNTRY'].str.lower() == filter_country.lower()]
    df_growth = pd.merge(df_analysis[(df_analysis['METRIC'] == growth_metric) & (df_analysis['weeks_ago'] == start_week)], df_analysis[(df_analysis['METRIC'] == growth_metric) & (df_analysis['weeks_ago'] == end_week)], on=['COUNTRY', 'CITY', 'ZONE'], suffixes=('_start', '_end'))
    df_growth = df_growth[df_growth['metric_value_start'] > 0]
    df_growth['growth_pct'] = (df_growth['metric_value_end'] - df_growth['metric_value_start']) / df_growth['metric_value_start']
    top_zones = df_growth.sort_values('growth_pct', ascending=False).head(n_zones)
    if top_zones.empty: return "Info: No se encontraron zonas con crecimiento significativo en el período seleccionado."
    results = []
    for _, row in top_zones.iterrows():
        zone_info = {"zona": f"{row['ZONE']}, {row['CITY']}", f"crecimiento_{growth_metric}": f"{row['growth_pct']:.0%}", "drivers_potenciales": []}
        other_metrics = df_analysis[(df_analysis['ZONE'] == row['ZONE']) & (df_analysis['METRIC'] != growth_metric) & (df_analysis['weeks_ago'].isin([start_week, end_week]))].pivot_table(index='METRIC', columns='weeks_ago', values='metric_value').dropna()
        if start_week not in other_metrics.columns or end_week not in other_metrics.columns: continue
        other_metrics = other_metrics.rename(columns={start_week: 'start', end_week: 'end'})
        other_metrics['change'] = (other_metrics['end'] - other_metrics['start']) / other_metrics['start']
        drivers = other_metrics[other_metrics['change'] > 0.05].sort_values('change', ascending=False)
        for name, data in drivers.head(3).iterrows(): zone_info["drivers_potenciales"].append(f"{name} (creció un {data['change']:.0%})")
        results.append(str(zone_info))
    return "\\n".join(results)


# ==============================================================================
# SECCIÓN 3: LÓGICA DE LA APLICACIÓN STREAMLIT (CON INTERFAZ MEJORADA)
# ==============================================================================

st.set_page_config(
    page_title="Rappi AI Analyst", 
    page_icon="🧠", # Un emoji para el ícono de la pestaña del navegador
    layout="wide"
)

# --- NUEVO: INYECCIÓN DE CSS PERSONALIZADO PARA COLORES Y ESTILOS ---
# Usamos el color naranja característico de Rappi y un tema oscuro.
st.markdown("""
<style>
    /* Tema oscuro general */
    .stApp {
        background-color: #1E1E1E;
        color: white;
    }
    
    /* Título principal en naranja Rappi */
    h1 {
        color: #FF5A00;
    }

    /* Estilo de la barra lateral */
    [data-testid="stSidebar"] {
        background-color: #262730;
    }
    
    /* Mensajes del chat con bordes redondeados */
    [data-testid="stChatMessage"] {
        border-radius: 10px;
        padding: 1rem;
    }
    
    /* Input del chat */
    [data-testid="stChatInput"] {
        background-color: #262730;
    }
</style>
""", unsafe_allow_html=True)


# --- NUEVO: BARRA LATERAL CON LOGO Y TU NOMBRE ---
with st.sidebar:
    # URL del logo de Rappi
    RAPPI_LOGO_URL = "https://upload.wikimedia.org/wikipedia/commons/thumb/0/06/Rappi_logo.svg/640px-Rappi_logo.svg.png"
    st.image(RAPPI_LOGO_URL)
    
    # --- ¡IMPORTANTE! Reemplaza "Tu Nombre Aquí" con tu nombre ---
    st.title("Juan David Rodríguez Cerón") 
    
    st.info("Este es un Sistema de Análisis Inteligente desarrollado como parte del caso técnico para el rol de AI Engineer en Rappi.")
    st.markdown("---")
    st.markdown("El bot utiliza un modelo de IA de Google (Gemini) con capacidades de 'Function Calling' para responder preguntas sobre los datos operacionales en lenguaje natural.")


# --- TÍTULO PRINCIPAL DE LA PÁGINA ---
st.title("🤖 Asistente de Operaciones con IA de Rappi")

GOOGLE_API_KEY = "TU_API_KEY_VA_AQUÍ"
genai.configure(api_key=GOOGLE_API_KEY)

system_instruction = """
Eres un analista de datos experto de Rappi. Tu objetivo es usar las herramientas para responder preguntas.
- Si para llamar a una herramienta te falta información (como la ciudad, el país o una métrica), DEBES pedirle al usuario TODA la información que te falta en una sola pregunta. Ejemplo: 'Claro, ¿para qué ciudad y país quieres ver esa información?'.
- Mantén el contexto de la conversación. Si el usuario te da la información que le pediste, DEBES reintentar la llamada a la herramienta original usando la nueva información.
- No inventes información y no hagas suposiciones geográficas si no te lo piden.
"""

tools = [get_ranked_zones, get_temporal_trend, compare_segments, get_aggregate_metric, find_multivariable_zones, find_growth_drivers]

# --- ¡LA CORRECCIÓN DE LA MEMORIA ESTÁ AQUÍ! ---

# 1. Inicializar el modelo una sola vez y guardarlo en el estado de la sesión
if "model" not in st.session_state:
    st.session_state.model = genai.GenerativeModel(
        model_name='gemini-2.0-flash',
        tools=tools,
        system_instruction=system_instruction
    )

# 2. Iniciar la sesión de chat una sola vez y guardarla en el estado de la sesión
if "chat" not in st.session_state:
    st.session_state.chat = st.session_state.model.start_chat(enable_automatic_function_calling=True)

# 3. Inicializar el historial de mensajes
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "model", "content": "¡Hola! Soy tu analista de IA con memoria. ¿En qué puedo ayudarte hoy?"}]

# Mostrar el historial de mensajes
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Input y lógica de respuesta
if prompt := st.chat_input("¿Cuáles son las 5 zonas con mayor Lead Penetration?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.spinner("Pensando y analizando datos..."):
        try:
            # Usamos la sesión de chat persistente que guardamos en el estado
            response = st.session_state.chat.send_message(prompt)
            final_response = response.text
        except Exception as e:
            final_response = f"Ocurrió un error inesperado: {e}"

    with st.chat_message("model"):
        st.markdown(final_response)
    st.session_state.messages.append({"role": "model", "content": final_response})
