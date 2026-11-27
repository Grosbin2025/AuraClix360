import streamlit as st
import requests
import pandas as pd
import folium
import time

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from streamlit_folium import st_folium
from streamlit_searchbox import st_searchbox




st.set_page_config(
    page_title="AuraClix360",
    page_icon="🌎",
    layout="wide"
)




st.markdown("""
<style>

.titulo-principal {
    text-align: center;
    font-size: 52px;
    font-weight: bold;
    margin-bottom: 0;
}

.subtitulo {
    text-align: center;
    font-size: 20px;
    margin-bottom: 25px;
    color: #666;
}

.icono-clima {
    text-align: center;
    font-size: 90px;
    margin-top: 10px;
}

</style>
""", unsafe_allow_html=True)




def buscar_ubicacion(nombre):
    """Busca lugares mientras el usuario escribe."""
    if not nombre or len(nombre.strip()) < 2:
        return []

    try:
        url = "https://geocoding-api.open-meteo.com/v1/search"
        parametros = {
            "name": nombre,
            "count": 10,
            "language": "es",
            "format": "json"
        }
        
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AuraClix360/1.0"}
        
        respuesta = requests.get(url, params=parametros, headers=headers, timeout=10)
        respuesta.raise_for_status()
        datos = respuesta.json()
        return datos.get("results", [])
    except Exception:
        return []


def crear_nombre_ubicacion(lugar):
    """Crea un nombre completo y claro para cada resultado."""
    nombre = lugar.get("name", "")
    admin1 = lugar.get("admin1", "")
    admin2 = lugar.get("admin2", "")
    pais = lugar.get("country", "")

    partes = [nombre]

    if admin1 and admin1.lower() != nombre.lower():
        partes.append(admin1)

    if (admin2 and admin2.lower() != nombre.lower()
            and admin2.lower() != admin1.lower()):
        partes.append(admin2)

    if pais and pais.lower() != nombre.lower():
        partes.append(pais)

    return ", ".join(partes)


def obtener_sugerencias(busqueda):
    """Función utilizada por el buscador automático."""
    resultados = buscar_ubicacion(busqueda)
    return [crear_nombre_ubicacion(lugar) for lugar in resultados]


def obtener_lugar_seleccionado(nombre_seleccionado):
    """Encuentra el lugar exacto seleccionado por el usuario."""
    if not nombre_seleccionado:
        return None

    nombre_busqueda = nombre_seleccionado.split(",")[0]
    resultados = buscar_ubicacion(nombre_busqueda)

    for lugar in resultados:
        if crear_nombre_ubicacion(lugar) == nombre_seleccionado:
            return lugar

    return None


def identificar_tipo_ubicacion(lugar):
    """Identifica si el resultado es país, departamento o ciudad."""
    codigo = lugar.get("feature_code", "")
    nombre = lugar.get("name", "")
    departamento = lugar.get("admin1", "")
    pais = lugar.get("country", "")

    codigos_pais = ["PCLI", "PCLD", "PCLS", "TERR"]
    codigos_departamento = ["ADM1", "ADM2", "ADM3", "ADM4"]

    if codigo in codigos_pais:
        return "pais"
    elif codigo in codigos_departamento:
        return "departamento"
    elif nombre and pais and nombre.lower() == pais.lower():
        return "pais"
    elif nombre and departamento and nombre.lower() == departamento.lower():
        return "departamento"

    return "ciudad"


def obtener_nombre_tipo(tipo):
    if tipo == "pais":
        return "🌎 País"
    elif tipo == "departamento":
        return "🗺️ Departamento o región"
    return "📍 Ciudad"


def obtener_ubicacion_completa(lugar):
    """Construye la ubicación según el tipo detectado."""
    nombre = lugar.get("name", "")
    departamento = lugar.get("admin1", "")
    pais = lugar.get("country", "")
    tipo = identificar_tipo_ubicacion(lugar)

    if tipo == "pais":
        return pais if pais else nombre

    elif tipo == "departamento":
        partes = [nombre]
        if pais:
            partes.append(pais)
        return ", ".join(partes)

    else:
        partes = [nombre]
        if departamento and departamento.lower() != nombre.lower():
            partes.append(departamento)
        if pais:
            partes.append(pais)
        return ", ".join(partes)




def buscar_limites_geograficos(nombre):
    """Busca límites geográficos usando Nominatim."""
    url = "https://nominatim.openstreetmap.org/search"
    parametros = {
        "q": nombre,
        "format": "jsonv2",
        "polygon_geojson": 1,
        "limit": 1
    }
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AuraClix360/1.0"}
    respuesta = requests.get(url, params=parametros, headers=headers, timeout=15)
    respuesta.raise_for_status()
    resultados = respuesta.json()

    if resultados:
        return resultados[0]
    return None


def mostrar_mapa_inteligente(ubicacion, latitud, longitud, tipo):
    resultado = None
    try:
        resultado = buscar_limites_geograficos(ubicacion)
    except Exception:
        resultado = None

    mapa = folium.Map(
        location=[latitud, longitud],
        zoom_start=8,
        control_scale=True
    )

    if resultado:
        geojson = resultado.get("geojson")
        boundingbox = resultado.get("boundingbox")

        if geojson:
            try:
                folium.GeoJson(
                    geojson,
                    tooltip=ubicacion,
                    style_function=lambda feature: {
                        "fillOpacity": 0.2,
                        "weight": 2
                    }
                ).add_to(mapa)
            except Exception:
                pass

        if boundingbox:
            try:
                sur = float(boundingbox[0])
                norte = float(boundingbox[1])
                oeste = float(boundingbox[2])
                este = float(boundingbox[3])
                mapa.fit_bounds([[sur, oeste], [norte, este]])
            except Exception:
                pass

    if tipo == "pais":
        icono = "globe"
    elif tipo == "departamento":
        icono = "flag"
    else:
        icono = "map-marker"

    folium.Marker(
        location=[latitud, longitud],
        tooltip=ubicacion,
        popup=ubicacion,
        icon=folium.Icon(icon=icono)
    ).add_to(mapa)

    st_folium(mapa, width=None, height=500, returned_objects=[])




def obtener_clima(latitud, longitud):
    url = "https://api.open-meteo.com/v1/forecast"
    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "apparent_temperature,"
            "weather_code,"
            "wind_speed_10m,"
            "is_day"
        ),
        "daily": (
            "weather_code,"
            "temperature_2m_max,"
            "temperature_2m_min"
        ),
        "timezone": "auto",
        "forecast_days": 7
    }
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AuraClix360/1.0"}
    
    respuesta = requests.get(url, params=parametros, headers=headers, timeout=15)
    respuesta.raise_for_status()
    return respuesta.json()


def obtener_estado_clima(codigo):
    if codigo == 0:
        return "Cielo despejado"
    elif codigo in [1, 2, 3]:
        return "Parcialmente nublado"
    elif codigo in [45, 48]:
        return "Neblina"
    elif codigo in [51, 53, 55, 56, 57]:
        return "Llovizna"
    elif codigo in [61, 63, 65, 66, 67]:
        return "Lluvia"
    elif codigo in [71, 73, 75, 77]:
        return "Nieve"
    elif codigo in [80, 81, 82]:
        return "Chubascos"
    elif codigo in [95, 96, 99]:
        return "Tormenta"
    return "Condición variable"


def obtener_icono_clima(codigo, es_dia):
    if codigo == 0:
        return "☀️" if es_dia else "🌙"
    elif codigo in [1, 2, 3]:
        return "🌤️" if es_dia else "☁️"
    elif codigo in [45, 48]:
        return "🌫️"
    elif codigo in [51, 53, 55, 56, 57]:
        return "🌦️"
    elif codigo in [61, 63, 65, 66, 67]:
        return "🌧️"
    elif codigo in [71, 73, 75, 77]:
        return "❄️"
    elif codigo in [80, 81, 82]:
        return "🌦️"
    elif codigo in [95, 96, 99]:
        return "⛈️"
    return "🌤️"


def obtener_recomendacion(codigo, temperatura):
    if codigo >= 95:
        return "⚠️ Se recomienda tomar precauciones por posibles tormentas."
    elif codigo in [61, 63, 65, 66, 67, 80, 81, 82]:
        return "☔ Hay condiciones de lluvia. Lleva un paraguas."
    elif temperatura >= 35:
        return "🥤 La temperatura es alta. Mantente hidratado."
    elif temperatura <= 15:
        return "🧥 La temperatura es baja. Usa ropa adecuada."
    elif codigo == 0:
        return "😎 El clima está favorable para actividades al aire libre."
    return "🌤️ Consulta las condiciones antes de realizar actividades."


def obtener_alerta_climatica(codigo, temperatura, viento):
    if codigo >= 95:
        return ("error", "⛈️ Alerta: se registran condiciones de tormenta.")
    elif codigo in [65, 66, 67, 81, 82]:
        return ("warning", "🌧️ Atención: se registran condiciones de lluvia intensa.")
    elif viento >= 50:
        return ("warning", "🌬️ Atención: se registran vientos fuertes.")
    elif temperatura >= 38:
        return ("warning", "🌡️ Atención: temperatura elevada.")
    return ("success", "✅ No se detectaron condiciones meteorológicas destacadas.")


def mostrar_alerta(tipo, mensaje):
    if tipo == "error":
        st.error(mensaje)
    elif tipo == "warning":
        st.warning(mensaje)
    else:
        st.success(mensaje)




def obtener_sismos():
   
    url = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    
    parametros = {
        "format": "geojson",
        "minmagnitude": 2.5,
        "orderby": "time",
        "limit": 200  
    }
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    datos = None
    
    
    for intento in range(3):
        try:
            respuesta = requests.get(url, params=parametros, headers=headers, timeout=20)
            respuesta.raise_for_status()
            datos = respuesta.json()
            break  
        except Exception:
            if intento < 2:  
                time.sleep(2)
            else:
                raise Exception("No se pudo conectar con el servidor de sismos (USGS). Revisa tu conexión a internet o intenta de nuevo en unos minutos.")
    
    if not datos:
        return []

    sismos = []
    for evento in datos.get("features", []):
        propiedades = evento.get("properties", {})
        coordenadas = evento.get("geometry", {}).get("coordinates", [])

        if len(coordenadas) >= 3:
            fecha = datetime.fromtimestamp(
                propiedades.get("time") / 1000,
                tz=timezone.utc
            )
            sismos.append({
                "Magnitud": propiedades.get("mag"),
                "Lugar": propiedades.get("place"),
                "Profundidad (km)": coordenadas[2],
                "Fecha UTC": fecha.strftime("%d/%m/%Y %H:%M"),
                "Latitud": coordenadas[1],
                "Longitud": coordenadas[0]
            })
    return sismos


def clasificar_sismo(magnitud):
    if magnitud >= 6:
        return "🔴 Actividad sísmica alta", "error"
    elif magnitud >= 4.5:
        return "🟠 Actividad sísmica moderada", "warning"
    return "🟢 Actividad sísmica menor", "success"




with st.sidebar:
    st.markdown("## 🌎 AuraClix360")
    st.caption("Plataforma global de monitoreo")
    st.divider()

    st.markdown("### 🧭 Menú")
    opcion = st.radio(
        "Selecciona una sección",
        ["🌦️ Monitoreo Climático", "🌍 Actividad Sísmica"],
        label_visibility="collapsed"
    )

    st.divider()
    st.caption("UTH · Computación en la Nube · 2026")




st.markdown(
    '<div class="titulo-principal">🌎 AuraClix360</div>',
    unsafe_allow_html=True
)
st.markdown(
    """
    <div class="subtitulo">
    Plataforma global de monitoreo climático y actividad sísmica
    </div>
    """,
    unsafe_allow_html=True
)
st.divider()




if opcion == "🌦️ Monitoreo Climático":

    st.subheader("🌦️ Consulta el clima en cualquier lugar")
    st.write("Escribe el nombre de una **ciudad, departamento o país** y selecciona el resultado.")

    
    with st.container(border=True):
        ubicacion_seleccionada = st_searchbox(
            search_function=obtener_sugerencias,
            placeholder="🔍 Buscar ubicación...",
            key="buscador_ubicaciones"
        )

    
    if ubicacion_seleccionada:

        lugar = obtener_lugar_seleccionado(ubicacion_seleccionada)

        if lugar:

            nombre = lugar.get("name", "")
            latitud = lugar.get("latitude")
            longitud = lugar.get("longitude")
            tipo_ubicacion = identificar_tipo_ubicacion(lugar)
            nombre_tipo = obtener_nombre_tipo(tipo_ubicacion)
            ubicacion_completa = obtener_ubicacion_completa(lugar)

            try:
                with st.spinner("🌦️ Consultando información climática..."):
                    datos_clima = obtener_clima(latitud, longitud)

                clima = datos_clima["current"]
                codigo = clima["weather_code"]
                es_dia = (clima["is_day"] == 1)
                icono = obtener_icono_clima(codigo, es_dia)
                estado = obtener_estado_clima(codigo)

                # Hora local
                try:
                    zona_horaria = datos_clima["timezone"]
                    hora_local = datetime.now(ZoneInfo(zona_horaria))
                    hora_formateada = hora_local.strftime("%d/%m/%Y - %I:%M %p")
                except Exception:
                    hora_formateada = "Hora no disponible"

                
                with st.container(border=True):
                    st.markdown(f"### 📍 {ubicacion_completa}")
                    st.write(f"🔎 **Tipo detectado:** {nombre_tipo}")

                st.divider()

               
                st.subheader(f"🌡️ Clima actual en {nombre}")

                col_icono, col_info = st.columns([1, 3])

                with col_icono:
                    st.markdown(
                        f'<div class="icono-clima">{icono}</div>',
                        unsafe_allow_html=True
                    )

                with col_info:
                    st.markdown(f"### {estado}")
                    momento = "☀️ Actualmente es de día" if es_dia else "🌙 Actualmente es de noche"
                    st.write(f"**{momento}**")
                    st.write(f"🕒 **Hora local:** {hora_formateada}")
                    st.write(
                        f"🌡️ **Sensación térmica:** "
                        f"{clima['apparent_temperature']} °C"
                    )

               
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("🌡️ Temperatura", f"{clima['temperature_2m']} °C")
                with col2:
                    st.metric("💧 Humedad", f"{clima['relative_humidity_2m']} %")
                with col3:
                    st.metric("🌬️ Viento", f"{clima['wind_speed_10m']} km/h")

                st.divider()

                
                col_alerta, col_reco = st.columns(2)

                with col_alerta:
                    st.markdown("#### 🚨 Estado de alerta")
                    tipo_alerta, mensaje_alerta = obtener_alerta_climatica(
                        codigo,
                        clima["temperature_2m"],
                        clima["wind_speed_10m"]
                    )
                    mostrar_alerta(tipo_alerta, mensaje_alerta)

                with col_reco:
                    st.markdown("#### 💡 Recomendación")
                    st.info(
                        obtener_recomendacion(
                            codigo,
                            clima["temperature_2m"]
                        )
                    )

                st.divider()

                
                st.subheader("🗺️ Mapa inteligente")
                with st.spinner("🗺️ Preparando mapa..."):
                    mostrar_mapa_inteligente(
                        ubicacion_completa,
                        latitud,
                        longitud,
                        tipo_ubicacion
                    )

                st.divider()

               
                st.subheader("📅 Pronóstico de los próximos 7 días")

                diario = datos_clima["daily"]

                df_pronostico = pd.DataFrame({
                    "Fecha": pd.to_datetime(diario["time"]),
                    "Temperatura máxima": diario["temperature_2m_max"],
                    "Temperatura mínima": diario["temperature_2m_min"]
                })

                st.line_chart(df_pronostico.set_index("Fecha"))

                
                st.markdown("#### Detalle del pronóstico")
                columnas = st.columns(7)
                dias = ["Lunes", "Martes", "Miércoles", "Jueves",
                        "Viernes", "Sábado", "Domingo"]

                for i in range(7):
                    fecha = datetime.strptime(diario["time"][i], "%Y-%m-%d")
                    codigo_dia = diario["weather_code"][i]
                    icono_dia = obtener_icono_clima(codigo_dia, True)

                    with columnas[i]:
                        with st.container(border=True):
                            st.markdown(f"**{dias[fecha.weekday()]}**")
                            st.markdown(
                                f"<div style='text-align:center;font-size:40px;'>"
                                f"{icono_dia}</div>",
                                unsafe_allow_html=True
                            )
                            st.caption(f"🔺 {diario['temperature_2m_max'][i]} °C")
                            st.caption(f"🔻 {diario['temperature_2m_min'][i]} °C")

            except Exception as error:
                st.error(f"❌ Ocurrió un error: {error}")




else:  

    st.subheader("🌍 Monitoreo de actividad sísmica")
    st.write(
        "Consulta los eventos sísmicos recientes registrados "
        "alrededor del mundo."
    )

    with st.container(border=True):
        magnitud_minima = st.slider(
            "⚙️ Mostrar sismos desde una magnitud de:",
            min_value=2.5,
            max_value=8.0,
            value=2.5,
            step=0.5
        )

        if st.button("🔄 Actualizar información sísmica", use_container_width=True):

            try:
                with st.spinner("🌍 Consultando actividad sísmica..."):
                    sismos = obtener_sismos()

                if sismos:
                    df_sismos = pd.DataFrame(sismos)
                    df_filtrado = df_sismos[
                        df_sismos["Magnitud"] >= magnitud_minima
                    ]

                    if not df_filtrado.empty:
                        total = len(df_filtrado)
                        magnitud_maxima = df_filtrado["Magnitud"].max()

                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("🌍 Eventos encontrados", total)
                        with col2:
                            st.metric("⚠️ Mayor magnitud", magnitud_maxima)

                        st.divider()

                        tipo, nivel = clasificar_sismo(magnitud_maxima)
                        if nivel == "error":
                            st.error(tipo)
                        elif nivel == "warning":
                            st.warning(tipo)
                        else:
                            st.success(tipo)

                      
                        st.subheader("📋 Sismos recientes")
                        columnas_tabla = [
                            "Magnitud", "Lugar",
                            "Profundidad (km)", "Fecha UTC"
                        ]
                        st.dataframe(
                            df_filtrado[columnas_tabla],
                            use_container_width=True,
                            hide_index=True
                        )

                        
                        st.divider()
                        st.subheader("🗺️ Ubicación de los eventos")

                        datos_mapa = df_filtrado[["Latitud", "Longitud"]].rename(
                            columns={"Latitud": "lat", "Longitud": "lon"}
                        )
                        st.map(datos_mapa)

                    else:
                        st.info("No se encontraron sismos con esa magnitud.")

            except Exception as error:
                st.error(f"❌ Error al consultar los sismos: {error}")




st.divider()
st.caption(
    "🌎 AuraClix360 | Plataforma global de monitoreo climático y sísmico | "
    "Proyecto de Computación en la Nube | UTH 2026"
)