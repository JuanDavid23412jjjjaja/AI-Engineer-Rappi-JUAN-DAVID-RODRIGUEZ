# AI-Engineer-Rappi-JUAN-DAVID-RODRIGUEZ

# Sistema de Análisis Inteligente para Operaciones Rappi

Este proyecto fue desarrollado como parte del caso técnico para el rol de AI Engineer en Rappi. La solución consiste en un sistema de IA de dos componentes diseñado para democratizar el acceso a datos y automatizar la generación de insights.

**Autor:** JUAN-DAVID-RODRIGUEZ

---

## 🚀 Entregables

### 1. Bot Conversacional de Datos
Un chatbot interactivo construido con Streamlit y potenciado por el modelo Gemini de Google. Permite a los usuarios realizar consultas en lenguaje natural sobre las métricas operacionales.

**Características:**
- **Procesamiento de Lenguaje Natural:** Entiende una amplia gama de preguntas complejas.
- **Memoria Conversacional:** Mantiene el contexto a lo largo de la conversación para preguntas de seguimiento.
- **Sugerencias Proactivas:** Guía al usuario cuando las preguntas son ambiguas.
- **Interfaz de Usuario Pulida:** Incluye una barra lateral con información del proyecto y un tema visual alineado con la marca.

### 2. Sistema de Insights Automáticos
Un script que utiliza las mismas herramientas de análisis del bot para generar proactivamente un reporte ejecutivo en formato Markdown.

**Características:**
- **Detección Automática:** Identifica anomalías, tendencias preocupantes y oportunidades de negocio.
- **Reporte Estructurado:** Presenta los hallazgos con un resumen ejecutivo y recomendaciones accionables.

---

## 🛠️ Arquitectura y Decisiones Técnicas

La solución se basa en una arquitectura de **Agente de IA con Herramientas**.
- **Frontend:** Streamlit, por su rapidez para prototipar interfaces de datos interactivas.
- **Cerebro (IA):** Google Gemini Pro 1.5, utilizando su capacidad de "Function Calling" para interactuar con el código Python.
- **Backend (Herramientas):** Un conjunto de funciones en Python que usan la librería `pandas` para realizar los análisis de datos. Estas herramientas son robustas y están diseñadas para manejar errores de interpretación del LLM.
- **Instrucciones de Sistema (System Prompt):** Se utilizó un prompt de sistema detallado para guiar el comportamiento del bot, asegurando que actúe como un analista experto y evite errores comunes.

---

## ⚙️ Cómo Ejecutar la Solución

1.  **Clonar el repositorio:**
    ```bash
    git clone [URL de tu repositorio]
    cd [nombre-del-repositorio]
    ```
2.  **Instalar las dependencias:**
    ```bash
    pip install -r requirements.txt
    ```
3.  **Configurar la API Key:**
    Abre el archivo `app.py` y reemplaza el placeholder `"TU_API_KEY_VA_AQUÍ"` con tu API Key de Google.

4.  **Ejecutar el Bot Conversacional:**
    ```bash
    streamlit run app.py
    ```
5.  **Generar el Reporte de Insights:**
    ```bash
    python generate_report.py > reporte.md
    ```
