# Análisis Demográfico y Estadístico de la Salud Sexual y Reproductiva en México (1990–2030)

Dashboard web interactivo desarrollado con **Python**, **Plotly** y **Streamlit** para explorar indicadores territoriales, históricos, de planeación familiar, uso de métodos anticonceptivos y proyecciones estadísticas de la fecundidad en menores en México.

## Contenido del Dashboard

El tablero cuenta con navegación lateral desplegable organizada en 5 secciones:

1. **Inicio y Contexto:** Resumen ejecutivo con indicadores clave (ENADID 2023 y CONAPO 2024), análisis de brechas y referencias bibliográficas.
2. **Panorama Territorial:**
   - Mapa municipal interactivo de fecundidad adolescente con filtro de focos rojos (>20%) y selector de mapas base.
   - Comparativo estatal entre la Tasa Global de Fecundidad (TGF) y la Tasa Específica de Fecundidad Adolescente (TEFA) en 2023.
3. **Fecundidad en Menores (1990–2025):**
   - Evolución de tasas (12–14 años), razón de fecundidad (10–14 años) y nacimientos por edad exacta, filtrable por entidad federativa.
   - Evolución histórica del agente que atendió el parto en menores.
   - Perfil sociodemográfico comparativo (1990 vs. 2024) de madres menores y padres.
4. **Anticoncepción y Planeación:**
   - Planeación de embarazos (2009–2023) por estado y grupo de edad.
   - Demanda satisfecha de métodos anticonceptivos (2014–2023) por características sociodemográficas.
   - Necesidad insatisfecha de anticonceptivos (NIA 2023) para espaciar y limitar embarazos por entidad.
   - Prevalencia de uso por método anticonceptivo y grupo de edad (ranking + mapa de calor).
   - Participación masculina en anticoncepción (2014–2023).
5. **Pronóstico (2026–2030):**
   - Modelo predictivo de la tasa de fecundidad en menores de 12 a 14 años a nivel nacional y estatal, con validación histórica (2023–2025) mediante MAE comparando regresión lineal y polinomial de grado 2.

## Estructura del Proyecto

```text
.
├── app/
│   ├── app.py                                           # Aplicación principal de Streamlit
│   └── generar_dashboard.ipynb                          # Notebook generador de la app
├── data/                                                # Bases de datos en formato CSV
├── AnalisisDemograficoyEstadisticosdelaSaludSexual.ipynb # Notebook de análisis exploratorio
├── requirements.txt                                     # Dependencias del proyecto
└── README.md                                            # Documentación
