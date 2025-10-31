# --- CELDA FINAL Y AUTOCONTENIDA PARA GENERAR EL REPORTE ---

import pandas as pd
import numpy as np

# --- 1. COPIAMOS LAS DEFINICIONES DE LAS FUNCIONES DIRECTAMENTE AQUÍ ---
#    Esto garantiza que el script usa la versión 100% correcta de las funciones,
#    sin depender de la memoria del notebook.

def find_anomalies(metric_list=None, change_threshold=0.10):
    df_pivot = df_processed.pivot_table(index=['COUNTRY', 'CITY', 'ZONE', 'METRIC'], columns='weeks_ago', values='metric_value')
    if 0 not in df_pivot.columns or -1 not in df_pivot.columns:
        return pd.DataFrame()
    df_pivot['pct_change'] = (df_pivot[0] - df_pivot[-1]) / (df_pivot[-1] + 1e-6)
    if metric_list:
        anomalies = df_pivot[df_pivot.index.get_level_values('METRIC').isin(metric_list)].copy()
    else:
        anomalies = df_pivot.copy()
    anomalies = anomalies[anomalies['pct_change'].abs() > change_threshold]
    anomalies = anomalies.replace([np.inf, -np.inf], np.nan).dropna(subset=['pct_change'])
    anomalies = anomalies.sort_values('pct_change', ascending=True)
    return anomalies.reset_index()[['COUNTRY', 'CITY', 'ZONE', 'METRIC', 'pct_change']].head(5)

def find_worrying_trends(metric_list, num_weeks=3):
    trends = []
    df_filtered = df_processed[df_processed['METRIC'].isin(metric_list)]
    for group_keys, data in df_filtered.groupby(['COUNTRY', 'CITY', 'ZONE', 'METRIC']):
        data = data.sort_values('weeks_ago', ascending=False)
        recent_data = data.head(num_weeks)
        if len(recent_data) < num_weeks:
            continue
        if not recent_data['metric_value'].diff().dropna().empty and (recent_data['metric_value'].diff().dropna() < 0).all():
            start_val = recent_data['metric_value'].iloc[-1]
            end_val = recent_data['metric_value'].iloc[0]
            change = ((end_val - start_val) / (start_val + 1e-6))
            trends.append({
                "COUNTRY": group_keys[0], "ZONE": group_keys[2], "METRIC": group_keys[3],
                "change_over_period": f"{change:.1%}"
            })
    return pd.DataFrame(trends[:5])

# VERSIÓN CORRECTA Y SIMPLIFICADA DE compare_segments
def compare_segments_report(metric: str, segment_by: str):
    df_filtered = df_processed[(df_processed['weeks_ago'] == 0) & (df_processed['METRIC'] == metric)]
    if df_filtered.empty: return pd.DataFrame()
    agg_function = 'sum' if metric == 'Orders' else 'mean'
    return df_filtered.groupby(segment_by)['metric_value'].agg(agg_function).reset_index()

# VERSIÓN CORRECTA DE find_multivariable_zones
def find_multivariable_zones_report(metric_high: str, metric_low: str, filter_country: str = None):
    df_week = df_processed[df_processed['weeks_ago'] == 0].copy()
    if filter_country: df_week = df_week[df_week['COUNTRY'].str.lower() == filter_country.lower()]
    df_metric_high = df_week[df_week['METRIC'] == metric_high]
    df_metric_low = df_week[df_week['METRIC'] == metric_low]
    if df_metric_high.empty or df_metric_low.empty: return pd.DataFrame()
    zones_high = df_metric_high[df_metric_high['metric_value'] > df_metric_high.groupby('COUNTRY')['metric_value'].transform('mean')]
    zones_low = df_metric_low[df_metric_low['metric_value'] < df_metric_low.groupby('COUNTRY')['metric_value'].transform('mean')]
    common_zones = pd.merge(zones_high, zones_low, on=['COUNTRY', 'CITY', 'ZONE'])
    if common_zones.empty: return pd.DataFrame()
    return common_zones[['COUNTRY', 'CITY', 'ZONE']].head(10)


# --- 2. Generación del Contenido del Reporte ---

key_metrics_for_report = ['Perfect Orders', 'Gross Profit UE', 'Lead Penetration']
top_findings = []

anomalies_df = find_anomalies(metric_list=key_metrics_for_report)
if not anomalies_df.empty:
    worst_anomaly = anomalies_df.iloc[0]
    top_findings.append(f"**Alerta Crítica de Anomalía:** La zona '{worst_anomaly['ZONE']}' tuvo un deterioro del **{worst_anomaly['pct_change']:.0%}** en la métrica '{worst_anomaly['METRIC']}' esta semana.")

worrying_trends_df = find_worrying_trends(metric_list=key_metrics_for_report, num_weeks=3)
if not worrying_trends_df.empty:
    worst_trend = worrying_trends_df.iloc[0]
    top_findings.append(f"**Tendencia Preocupante:** La métrica '{worst_trend['METRIC']}' en la zona '{worst_trend['ZONE']}' ha caído consistentemente durante 3 semanas ({worst_trend['change_over_period']}).")

comparativa_df = compare_segments_report(metric='Pro Adoption (Last Week Status)', segment_by='ZONE_TYPE')
if not comparativa_df.empty:
    try:
        wealthy_adoption = comparativa_df[comparativa_df['ZONE_TYPE']=='Wealthy']['metric_value'].iloc[0]
        non_wealthy_adoption = comparativa_df[comparativa_df['ZONE_TYPE']=='Non Wealthy']['metric_value'].iloc[0]
        top_findings.append(f"**Insight de Segmentación:** Las zonas 'Wealthy' tienen una adopción Pro ({wealthy_adoption:.1%}) significativamente mayor que las 'Non Wealthy' ({non_wealthy_adoption:.1%}).")
    except (KeyError, IndexError): pass

oportunidades_df = find_multivariable_zones_report(metric_high='Pro Adoption (Last Week Status)', metric_low='Turbo Adoption', filter_country='CO')


# --- 3. Impresión del Reporte Final en Markdown ---

print("# 🚀 Reporte Ejecutivo Semanal de Operaciones\n")
print("## 🎯 Resumen Ejecutivo\n")
for i, finding in enumerate(top_findings[:3]): print(f"{i+1}. {finding}")
print("\n---\n")

print("## ⚠️ Anomalías (Cambios drásticos >10% vs. Semana Anterior)\n")
if anomalies_df.empty: print("No se detectaron anomalías significativas.")
else:
    anomalies_df['pct_change'] = anomalies_df['pct_change'].apply(lambda x: f"{x:+.1%}")
    print(anomalies_df.to_markdown(index=False))
print("\n**Recomendación Accionable:** Investigar las causas raíz de los deterioros más significativos.")

print("\n\n## 📉 Tendencias Preocupantes (Deterioro Sostenido por 3 Semanas)\n")
if worrying_trends_df.empty: print("No se detectaron tendencias preocupantes.")
else: print(worrying_trends_df.to_markdown(index=False))
print("\n**Recomendación Accionable:** Asignar un analista para un 'deep dive' en estas zonas.")

print("\n\n## 📊 Benchmarking de Segmentos\n")
if comparativa_df.empty: print("No se pudo generar el análisis de benchmarking.")
else:
    comparativa_df = comparativa_df.rename(columns={'metric_value': 'Adopción Pro Promedio'})
    comparativa_df['Adopción Pro Promedio'] = comparativa_df['Adopción Pro Promedio'].apply(lambda x: f"{x:.1%}")
    print("### Comparativa de Adopción Pro por Tipo de Zona (Global)")
    print(comparativa_df.to_markdown(index=False))
print("\n**Recomendación Accionable:** Diseñar campañas de marketing diferenciadas para el segmento 'Non Wealthy'.")

print("\n\n## 💡 Oportunidades de Crecimiento\n")
if oportunidades_df.empty: print("No se identificaron oportunidades claras de cross-selling.")
else:
    print("### Zonas con Alta Adopción Pro pero Baja Adopción Turbo (Colombia)")
    print(oportunidades_df.to_markdown(index=False))
print("\n**Recomendación Accionable:** Lanzar una campaña piloto de marketing para impulsar Turbo en estas zonas.")
