## SYPAROS V50 - TIME TRAVEL & DYNAMIC VIEW
import streamlit as st
import pandas as pd
import Syparos013
import copy
from datetime import datetime
import io
def generar_excel_sistema_syparos(sistema, p):
    # 1. Generar nombre con marca de tiempo
    ahora = datetime.now().strftime("%Y%m%d_%H%M")
    nombre_archivo = f"Syparos_Sistema_{ahora}.xlsx"
    
    output = io.BytesIO()
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        
        # --- HOJA 1: CONFIGURACIÓN COMPLETA (INPUTS DE LA INTERFAZ) ---
        try:
            config_data = {
                "Categoría": ["GENERAL", "GENERAL"] + ["RECURSOS"]*6 + ["PORTFOLIO"]*6 + ["SISTEMA"]*4,
                "Parámetro": [
                    "Fecha Exportación", "Nombre Sistema",
                    "Recursos (I)", "Skill Groups (nSG)", "V. Inicial", "Costo Base", "Costo Top", "Niveles Pericia",
                    "Total Proyectos", "WIP (Ratio)", "DP Mínimo", "DP Máximo", "Peso Mín Tarea", "Peso Máx Tarea",
                    "Estrategia", "Eficiencia (E)", "Ticks Ejecutados", "Límite Ticks"
                ],
                "Valor": [
                    datetime.now().strftime("%d/%m/%Y %H:%M"), "Syparos V50",
                    p.get('I', 0), p.get('nSG', 0), p.get('v_ini', 0), p.get('c_base', 0), 
                    p.get('c_top', 0), p.get('niveles_pericia', 0),
                    p.get('nproy', 0), p.get('ratio_carga', 0), p.get('DPmin', 0), 
                    p.get('DPmax', 0), p.get('pesomintar', 0), p.get('pesomaxtar', 0),
                    p.get('metodo', 'N/A'), p.get('Einicial', 0), 
                    getattr(sistema, 'tick', 0), p.get('max_ticks', 0)
                ]
            }
            pd.DataFrame(config_data).to_excel(writer, sheet_name='Config_Inputs', index=False)
        except Exception as e:
            pd.DataFrame({"Error": [str(e)]}).to_excel(writer, sheet_name='Error_Report')

        # --- HOJA 2: HISTÓRICO DEL SISTEMA ---
        if hasattr(sistema, 'hist_sistema') and isinstance(sistema.hist_sistema, pd.DataFrame):
            if not sistema.hist_sistema.empty:
                sistema.hist_sistema.sort_values(by='tick').to_excel(writer, sheet_name='Historico_Sistema', index=False)
        
        # --- HOJA 3: CAPACIDAD DE RECURSOS ---
        if hasattr(sistema, 'recursos') and sistema.recursos:
            recursos_list = []
            for r in sistema.recursos.values():
                grupos = ", ".join(list(r.skill_dict.keys())) if hasattr(r, 'skill_dict') else "N/A"
                recursos_list.append({
                    'ID': r.id, 
                    'Skill Groups': grupos,
                    'Coste_H': getattr(r, 'coste_h', 0),
                    'Cip_Total': getattr(r, 'Cip', 0),
                    'Clib_Total': getattr(r, 'Clib', 0),
                    'Estado_Final': getattr(r, 'estado', 'N/A')
                })
            pd.DataFrame(recursos_list).to_excel(writer, sheet_name='Capacidad_Recursos', index=False)
            
        # --- HOJA 4: SKILL MATRIX (DETALLE DE PERICIA) ---
        if hasattr(sistema, 'recursos') and sistema.recursos:
            matrix_data = []
            for r in sistema.recursos.values():
                fila = {'Recurso_ID': r.id}
                if hasattr(r, 'skill_dict'):
                    fila.update(r.skill_dict)
                matrix_data.append(fila)
            pd.DataFrame(matrix_data).fillna(0).sort_values(by='Recurso_ID').to_excel(writer, sheet_name='Skill_Matrix', index=False)

    return output.getvalue(), nombre_archivo

st.set_page_config(layout="wide", page_title="Syparos V24")


# --- 1. INICIALIZACIÓN DE ESTADOS ---
if 'capacidad_guardada' not in st.session_state: st.session_state.capacidad_guardada = None
if 'proyectos_guardados' not in st.session_state: st.session_state.proyectos_guardados = None
if 'sistema_activo' not in st.session_state: st.session_state.sistema_activo = None

st.title("🚀 Syparos: Simulador de Escenarios")

# --- 2. SIDEBAR ---
with st.sidebar:
    st.header("⚙️ Configuración")
    t_rec, t_port, t_sis = st.tabs(["👥 Rec.", "📂 Port.", "🚀 Sist."])
    
    with t_rec:
        I = st.number_input("Recursos Totales (I)", value=10)
        nSG = st.number_input("Skill Groups (nSG)", value=4)
        v_ini = st.slider("Versatilidad Inicial", 0.0, 1.0, 0.4)
        st.divider()
        c_base = st.number_input("Costo Base (c_base)", value=25)
        c_top = st.number_input("Costo Top (c_top)", value=50)
        niveles_pericia = st.number_input("Niveles Pericia", value=3)
        
    with t_port:
        nproy = st.number_input("Total Proyectos", value=50)
        ratio_carga = st.number_input("Ratio Carga (WIP)", value=2.0)
        DPmin = st.number_input("DP Mínimo", value=500)
        DPmax = st.number_input("DP Máximo", value=2500)
        pesomintar = st.number_input("Peso Mín Tarea", value=0.1000, format="%.4f")
        pesomaxtar = st.number_input("Peso Máx Tarea", value=0.2500, format="%.4f")
        
    with t_sis:
        Einicial = st.number_input("Eficiencia Inicial (E)", value=0.8, format="%.2f")
        metodo = st.selectbox("Estrategia", ["alarma","sg", "proyecto", "aleatorio"])
        max_ticks = st.number_input("Límite de Ticks (Seguridad)", value=500, step=100)
        # --- NUEVA LÓGICA DE ACTUALIZACIÓN ---
        if st.session_state.sistema_activo is not None:
            sis = st.session_state.sistema_activo
            # Inyectamos los valores directamente al objeto existente
            sis.E = Einicial
            sis.metodo_asignacion = metodo
            sis.max_ticks = max_ticks
            # Opcional: un pequeño mensaje para confirmar que se ha aplicado
            st.caption(f"✅ Configuración aplicada: E={Einicial}, Estrategia={metodo}")

    # --- BLOQUE DE EXPORTACIÓN UNIFICADO ---
    if st.session_state.sistema_activo is not None:
        sis_temp = st.session_state.sistema_activo
        if not sis_temp.hist_sistema.empty:
            st.markdown("---")
            st.subheader("📊 Reporte Automático")
            
            if st.button("🚀 Generar y Guardar Excel", use_container_width=True):
                try:
                    # 1. CAPTURAR INPUTS: Aquí mapeamos los valores de la interfaz
                    # Asegúrate de que estas variables (I, nSG, etc.) existen en tu script
                    inputs_actuales = {
                        'I': I, 'nSG': nSG, 'v_ini': v_ini, 'c_base': c_base, 'c_top': c_top, 
                        'niveles_pericia': niveles_pericia, 'nproy': nproy, 'ratio_carga': ratio_carga, 
                        'DPmin': DPmin, 'DPmax': DPmax, 'pesomintar': pesomintar, 'pesomaxtar': pesomaxtar,
                        'metodo': metodo, 'Einicial': Einicial, 'max_ticks': max_ticks
                    }

                    # 2. Generamos el contenido pasando el objeto Y el diccionario
                    contenido_binario, nombre_fichero = generar_excel_sistema_syparos(sis_temp, inputs_actuales)
                    
                    # 3. Definimos la ruta de guardado
                    path_destino = r"C:\Backup_Disco_Carlos\AREAS\Universidad\No_carcavas\Syparos\outputs"
                    
                    # 4. Creamos la carpeta si no existe
                    import os
                    if not os.path.exists(path_destino):
                        os.makedirs(path_destino)
                    
                    # 5. Escritura física en el disco duro
                    full_path = os.path.join(path_destino, nombre_fichero)
                    with open(full_path, "wb") as f:
                        f.write(contenido_binario)
                    
                    # 6. Feedback visual
                    st.success(f"✅ ¡Archivo guardado con éxito!")
                    st.info(f"📍 Ruta: {full_path}")
                    
                except Exception as e:
                    st.error(f"❌ Error al guardar: {e}")
                    # Imprime el error en consola para ver qué variable falta
                    print(f"Error detallado: {e}")

# --- 3. BOTONES DE ACCIÓN (Nueva Arquitectura Syparos) ---
c1, c2, c3 = st.columns(3)

with c1:
    if st.button("👥 1. Definir Recursos", use_container_width=True):
        st.session_state.capacidad_guardada = Syparos013.estructura_recursos(
            I, nSG, v_ini, c_base, c_top, niveles_pericia
        )
        # 2. BORRADO TOTAL del sistema anterior para forzar una nueva carga
        st.session_state.sistema_activo = None
        st.success("✅ Recursos definidos.")
        st.rerun()

with c2:
    if st.button("📂 2. Definir Portfolio", use_container_width=True):
        # Aquí solo generamos la "demanda bruta" de proyectos
        st.session_state.proyectos_guardados = Syparos013.generar_proyectos(
            nproy, nSG, DPmin, DPmax, pesomintar, pesomaxtar
        )
        # 2. BORRADO TOTAL del sistema anterior
        st.session_state.sistema_activo = None
            
        st.success("✅ Portfolio de proyectos generado.")
        st.rerun()

with c3:
    # Habilitado solo si existen los dos ingredientes previos
    sim_ready = (st.session_state.get('capacidad_guardada') is not None and 
                 st.session_state.get('proyectos_guardados') is not None)
    
    if st.button("🚀 3. Cargar y Simular", use_container_width=True, type="primary", disabled=not sim_ready):
        with st.spinner("Cargando sistema Syparos y simulando..."):
            # 1. Creamos el contenedor del sistema vacío
            portfolio_para_simular = copy.deepcopy(st.session_state.proyectos_guardados)
            recursos_para_simular = copy.deepcopy(st.session_state.capacidad_guardada)
            sis_instancia = Syparos013.Sistema()
            sis_instancia.max_ticks_val = max_ticks
            sis_instancia.E = Einicial
            
            # 2. CARGA INICIAL (Paso Crítico): Aquí es donde el budget se calcula
            # según el ratio_carga y método actuales.
            st.session_state.sistema_activo = Syparos013.carga_sistema(
                sis_instancia, 
                recursos_para_simular, 
                portfolio_para_simular, 
                ratio_carga, 
                metodo,Einicial
            )

            # 3. Sincronizamos parámetros finales
            sis = st.session_state.sistema_activo

            
            # 4. SIMULACIÓN
            st.session_state.sistema_activo = Syparos013.ejecutar_modelo(sis, st.empty())
            
        st.success("✅ Sistema cargado y simulación completada.")
        st.rerun()

# --- 4. NAVEGACIÓN TEMPORAL (TIME TRAVEL) ---
t_sel = 0
fase_query = "post" 

if st.session_state.sistema_activo:
    sis = st.session_state.sistema_activo
    hist = sis.hist_sistema
    
    if not hist.empty:
        st.divider()
        # Usamos una proporción 5:1 para que el slider sea casi toda la pantalla
        col_slider, col_fase = st.columns([5, 1])
        
        with col_slider:
            max_t = int(hist['tick'].max())
            # El slider ahora tiene mucho más recorrido visual
            t_sel = st.slider("🕒 Inspeccionar Tick:", 0, max_t, max_t)
        
        with col_fase:
            # Radio horizontal y pequeño para no romper el layout
            fase_sel = st.radio(
                "📸 Foto:",
                ["PRE", "POST"],
                index=1,
                horizontal=True,
                help="PRE: Inicio del intervalo. POST: Tras asignar trabajo."
            )
            fase_query = fase_sel.lower()

        # Una pequeña línea de estado para confirmar dónde estamos parados
        st.caption(f"📍 Mostrando resultados del **Tick {t_sel}** en fase **{fase_query.upper()}**")
        

# --- 5. PANEL DE PESTAÑAS ---
if st.session_state.capacidad_guardada or st.session_state.sistema_activo:
    
    # Definición segura
    sis = st.session_state.sistema_activo 
    
    # Definimos los 8 nombres con sus respectivos iconos
    tabs = st.tabs([
        "🏗️ Estructura",    # index 0
        "📊 Sistema",       # index 1
        "📂 Proyectos",     # index 2
        "👥 Skill Groups",  # index 3
        "🛠️ Recursos",      # index 4
        "📑 Tareas",        # index 5
        "📈 Visualización", # index 6
        "🎯 Decisor"         # index 7 (¡Esta es la que faltaba!)
    ])



    # --- TAB 0: ESTRUCTURA (Siempre disponible si hay recursos) ---
    with tabs[0]:
        st.subheader("Configuración Inicial del Modelo")
        c1, c2 = st.columns([1, 2])
        
        with c1:
            st.markdown("**👥 Skill Matrix**")
            if st.session_state.capacidad_guardada:
                st.dataframe(st.session_state.capacidad_guardada.matrix_df, height=400, use_container_width=True)
            else:
                st.info("Paso 1: Genera recursos para ver la matriz.")

        with c2:
            st.markdown("**📂 Portfolio Base**")
            # Intentamos sacar los proyectos de donde estén disponibles
            proy_data = None
            if sis:
                proy_data = sis.proyectos
            elif st.session_state.proyectos_guardados:
                proy_data = st.session_state.proyectos_guardados
            
            if proy_data:
                df_base = pd.DataFrame([{"ID": k, "DP": v.DP} for k, v in proy_data.items()])
                st.dataframe(df_base, height=400, use_container_width=True)
            else:
                st.info("Paso 2: Estructura el portfolio para ver los datos.")

    # --- PROTECCIÓN PARA TABS DE RESULTADOS ---
    # Si sis es None, no ejecutamos el código que pide 'hist_sistema'
    if sis is None:
        for i in range(1, 6):
            with tabs[i]:
                st.warning("⚠️ Datos no disponibles. Debes ejecutar la simulación (Paso 3).")
    else:
        # Aquí dentro ya es SEGURO usar sis.hist_sistema
# --- TAB 1: SISTEMA (Gráfico + Tabla Dinámica) ---
        with tabs[1]:
            st.subheader("📊 Análisis Evolutivo del Sistema")
            h_sis = getattr(sis, 'hist_sistema', pd.DataFrame())
            
            if not h_sis.empty:
                # 1. Filtro de fase para el gráfico (evitar dientes de sierra)
                h_sis_plot = h_sis[h_sis['fase'] == 'pre'] if 'fase' in h_sis.columns else h_sis

                # 2. Selector de variables
                cols_disponibles = [c for c in h_sis_plot.columns if c not in ['tick', 'fase', 'metodo', 'estrategia']]
                vars_sel = st.multiselect(
                    "Variables para visualizar:",
                    options=sorted(cols_disponibles),
                    default=[c for c in ['DP', 'Ec', 'rtc'] if c in cols_disponibles],
                    key="ms_sistema_din"
                )

                # 3. Renderizado del Gráfico
                if vars_sel:
                    df_graf = h_sis_plot[h_sis_plot['tick'] <= t_sel].set_index('tick')[vars_sel]
                    st.line_chart(df_graf)
                
                # --- NUEVA SECCIÓN: TABLA DINÁMICA ---
                st.divider()
                st.subheader(f"📋 Datos detallados en Tick {t_sel}")
                
                # Filtramos el historial para mostrar solo la foto del tick seleccionado
                # Filtramos por tick
                df_tick_full = h_sis[h_sis['tick'] == t_sel]
                
                if not df_tick_full.empty:
                    # Dividimos en dos columnas para ver el cambio instantáneo
                    c1, c2 = st.columns(2)
                    
                    with c1:
                        st.caption("🟢 FASE: PRE (Inicio)")
                        df_pre = df_tick_full[df_tick_full['fase'] == 'pre']
                        if not df_pre.empty:
                            # Transponemos (.T) para que sea más fácil leer KPIs hacia abajo
                            st.dataframe(df_pre.T.style.format(precision=3), use_container_width=True)
                        else:
                            st.info("No hay datos PRE")
        
                    with c2:
                        st.caption("🔵 FASE: POST (Fin)")
                        df_post = df_tick_full[df_tick_full['fase'] == 'post']
                        if not df_post.empty:
                            st.dataframe(df_post.T.style.format(precision=3), use_container_width=True)
                        else:
                            st.info("No hay datos POST")
                else:
                    st.info(f"No hay datos registrados para el Tick {t_sel}")
            else:
                st.info("No hay historial disponible.")

        # --- TAB 2: PROYECTOS (Con iconos) ---
        # --- TAB 2: PROYECTOS (Con iconos) ---
 # --- TAB 2: PROYECTOS (100% Basado en Historial) ---
        with tabs[2]:
            st.subheader(f"📂 Estado del Portfolio en Tick {t_sel}")
            
            # 1. Recuperamos el DataFrame del historial
            df_h_proy = getattr(sis, 'hist_proyectos', getattr(sis, 'hist_proy', pd.DataFrame()))
            
            if not df_h_proy.empty:
                # 2. Extraemos la foto fija del tick seleccionado (fase pre para evitar ruido)
                df_tick_act = df_h_proy[(df_h_proy['tick'] == t_sel) & (df_h_proy['fase'] == 'pre')].copy()
                
                if not df_tick_act.empty:
                    
                    # 1. Definimos el mapeo para la columna alarma
                    mapa_alarma = {
                        "on": "🚨 ON",
                        "off": "✅ ok"
                    }
                    # 2. Mapeamos los iconos (usando .get para evitar errores si viene un None o vacío)
                    df_tick_act['Alarma_Visual'] = df_tick_act['alarma'].map(lambda x: mapa_alarma.get(str(x).lower().strip(), f"⚪ {x}"))
                    # 3. Mapeo de iconos directamente sobre el estado grabado
                    # No calculamos nada, solo "traducimos" el texto a icono para que sea visual
                    mapa_iconos = {
                        "done": "✅ Done",
                        "IP": "🚀 IP",
                        "bloqueado": "🔒 Bloqueado",
                        "espera": "⏳ Espera"
                    }
                    
                    # Creamos una columna visual basada en el estado REAL del historial
                    df_tick_act['Estado_Visual'] = df_tick_act['estado'].map(lambda x: mapa_iconos.get(x, f"❓ {x}"))
                    
                    # 4. Seleccionamos y renombramos columnas para la tabla limpia
                    # Mostramos exactamente lo que se grabó en ese tick
                    columnas_ver = {
                        "proyecto_id": "ID",
                        "DP": "Demanda (DP)",
                        "DPracum": "DPracum",
                        "Estado_Visual": "Estado",
                        "progperc": "% Progreso",
                        "realizado": "Realizado",
                        "tini": "Inicio",
                        "tfin": "Fin",
                        "Frlead":"Frlead",
                        "Frcrit":"Frcrit",
                        "Alarma_Visual":"Alarma"
                    }
                    
                    # Solo mostramos las columnas que existan en el histórico
                    cols_finales = [c for c in columnas_ver.keys() if c in df_tick_act.columns]
                    
                    df_mostrar = df_tick_act[cols_finales].rename(columns=columnas_ver)
                    
                    st.dataframe(df_mostrar, use_container_width=True, hide_index=True)
                else:
                    st.warning(f"No hay registros para el Tick {t_sel} en el historial.")
            else:
                st.info("💡 Lanza la simulación para generar el histórico de proyectos.")

            # --- SECCIÓN DEL GRÁFICO (Sigue debajo) ---
            # ... (aquí el código del gráfico que ya lee de df_h_proy) ...

            # 2. SECCIÓN DE ANÁLISIS EVOLUTIVO (GRÁFICO DINÁMICO)
            st.divider()
            st.subheader("📈 Evolución Temporal de Proyectos")

            # Intentamos capturar el histórico (ajusta el nombre si es distinto en tu clase)
            df_h = getattr(sis, 'hist_proyectos', getattr(sis, 'hist_proy', None))

            if df_h is not None and not df_h.empty:
                # Filtramos fase 'pre' para que las líneas sean limpias
                df_h_plot = df_h[df_h['fase'] == 'pre'].copy()
                
                # --- SELECTORES ---
                c1, c2 = st.columns([2, 1])
                
                with c1:
                    # Selector de Proyectos
                    ids_p = sorted(df_h_plot['proyecto_id'].unique())
                    all_p = st.checkbox("Seleccionar todos los proyectos", key="all_p_check")
                    
                    sel_p = ids_p if all_p else st.multiselect(
                        "Proyectos a visualizar:", 
                        options=ids_p, 
                        default=ids_p[:3] if len(ids_p) > 3 else ids_p,
                        key="ms_proy"
                    )
                
                with c2:
                    # Selector de Variable (Métrica)
                    cols_omitir = ['tick', 'fase', 'proyecto_id', 'estado', 'alarma', 'tini', 'tfin']
                    metrics = [c for c in df_h_plot.columns if c not in cols_omitir]
                    
                    sel_metric = st.selectbox(
                        "Métrica:", 
                        options=metrics, 
                        index=metrics.index('realizado') if 'realizado' in metrics else 0,
                        key="sb_metric_proy"
                    )

                # --- RENDERIZADO DEL GRÁFICO ---
                if sel_p:
                    # Filtramos por los proyectos seleccionados y pivotamos
                    df_pivot = df_h_plot[df_h_plot['proyecto_id'].isin(sel_p)].pivot(
                        index='tick', 
                        columns='proyecto_id', 
                        values=sel_metric
                    )
                    st.line_chart(df_pivot)
                else:
                    st.info("Selecciona al menos un proyecto para ver el gráfico.")
            else:
                st.info("💡 Ejecuta la simulación para ver la evolución de Syparos.")
   # --- TAB 3: SKILL GROUPS (Protegido dentro del else) ---
   # --- TAB 3: SKILL GROUPS ---
        # --- TAB 3: SKILL GROUPS (Comparativa Blindada) ---
        with tabs[3]:
            st.subheader(f"👥 Estado de Skill Groups en Tick {t_sel}")
            
            df_sg_raw = getattr(sis, 'hist_skill_groups', pd.DataFrame())
            
            if not df_sg_raw.empty:
                # 1. --- SECCIÓN DE TABLAS COMPARATIVAS ---
                col_pre, col_post = st.columns(2)
                
                with col_pre:
                    st.caption("🟢 FASE: PRE (Planificación/Entrada)")
                    df_pre_snap = df_sg_raw[(df_sg_raw['tick'] == t_sel) & (df_sg_raw['fase'] == 'pre')]
                    if not df_pre_snap.empty:
                        st.dataframe(df_pre_snap, use_container_width=True, hide_index=True)
                    else:
                        st.info("No hay datos PRE para este tick.")
        
                with col_post:
                    st.caption("🔵 FASE: POST (Ejecución/Salida)")
                    df_post_snap = df_sg_raw[(df_sg_raw['tick'] == t_sel) & (df_sg_raw['fase'] == 'post')]
                    if not df_post_snap.empty:
                        st.dataframe(df_post_snap, use_container_width=True, hide_index=True)
                    else:
                        st.warning("Pendiente de procesar POST...")
        
                st.divider()
                
                # 2. --- SECCIÓN DE EVOLUCIÓN (GRÁFICOS) ---
                st.subheader("📈 Evolución Temporal")
                
                # IMPORTANTE: El gráfico siempre usa 'pre' para evitar el "serrucho" visual, 
                # a menos que quieras ver el impacto del POST en la línea.
                df_sg_evol = df_sg_raw[df_sg_raw['fase'] == 'pre'].copy() 
        
                # --- SELECTORES DINÁMICOS ---
                c1, c2 = st.columns([2, 1])
                
                with c1:
                    ids_sg = sorted(df_sg_evol['sg_id'].unique())
                    all_sg = st.checkbox("Seleccionar todos los Skill Groups", key="all_sg_check")
                    sel_sg = ids_sg if all_sg else st.multiselect(
                        "Filtrar Grupos:", 
                        options=ids_sg, 
                        default=ids_sg[:2] if len(ids_sg) > 2 else ids_sg,
                        key="ms_sg_din"
                    )
                
                with c2:
                    cols_omitir = ['tick', 'fase', 'sg_id', 'metodo', 'estrategia', 'fase_bin']
                    metrics_sg = [c for c in df_sg_evol.columns if c not in cols_omitir]
                    def_idx = metrics_sg.index('DP') if 'DP' in metrics_sg else 0
                    sel_var_sg = st.selectbox("Métrica Evolutiva:", options=metrics_sg, index=def_idx, key="sb_var_sg")
        
                # --- RENDERIZADO ---
                if sel_sg:
                    df_sg_filt = df_sg_evol[df_sg_evol['sg_id'].isin(sel_sg)]
                    
                    df_piv_sg = df_sg_filt.pivot_table(
                        index='tick', 
                        columns='sg_id', 
                        values=sel_var_sg, 
                        aggfunc='mean'
                    )
                    st.line_chart(df_piv_sg)
            else:
                st.info("💡 No hay datos históricos de Skill Groups disponibles.")

        # --- TAB 4: RECURSOS (Protegido dentro del else) ---
        with tabs[4]:
            st.subheader(f"🛠️ Ocupación de Recursos en Tick {t_sel} ({fase_query.upper()})")
            df_res_raw = getattr(sis, 'hist_recursos', pd.DataFrame())
            
            if not df_res_raw.empty:
                # CAMBIO CLAVE: Usamos fase_query del slider superior
                if 'fase' in df_res_raw.columns: 
                    df_res = df_res_raw[df_res_raw['fase'] == fase_query].copy()
                else:
                    df_res = df_res_raw.copy()
                    
                # Mostramos la foto del tick seleccionado
                st.dataframe(
                    df_res[df_res['tick'] == t_sel], 
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("No hay datos históricos de recursos.")

        # --- TAB 5: TAREAS (Corregido y Blindado) ---
        with tabs[5]:
            st.subheader(f"📑 Auditoría de Tareas en Tick {t_sel} ({fase_query.upper()})")
            
            if sis.proyectos:
                id_sel = st.selectbox("Selecciona Proyecto:", options=list(sis.proyectos.keys()), key="audit_tasks_final")
                p_obj = sis.proyectos[id_sel]
                
                df_hist_tick = sis.hist_tareas[
                    (sis.hist_tareas['tick'] == t_sel) & 
                    (sis.hist_tareas['proyecto_id'] == id_sel) &
                    (sis.hist_tareas['fase'] == fase_query) # <--- Sincronizado con el Slider
                ]
                # 2. Si está vacío pero el proyecto ya terminó, buscamos su última foto
                if df_hist_tick.empty and p_obj.estado == "done":
                    ultimo_tick_proyecto = sis.hist_tareas[sis.hist_tareas['proyecto_id'] == id_sel]['tick'].max()
                    df_hist_tick = sis.hist_tareas[
                        (sis.hist_tareas['tick'] == ultimo_tick_proyecto) & 
                        (sis.hist_tareas['proyecto_id'] == id_sel)
                        ]
                
                t_data = []
                for tid, t in p_obj.tareas.items():
                    # --- LÓGICA DE PRECEDENTES DEFINITIVA ---
                    if hasattr(t, 'precedentes') and t.precedentes:
                        nombres_precedentes = []
                        for p in t.precedentes:
                            # Intentamos obtener el ID del objeto, si no, usamos el objeto convertido a string
                            if hasattr(p, 'id'):
                                nombres_precedentes.append(str(p.id))
                            elif hasattr(p, 'tarea_id'):
                                nombres_precedentes.append(str(p.tarea_id))
                            else:
                                nombres_precedentes.append("Tarea_ID_Desconocido")
                                
                        txt_precedentes = ", ".join(nombres_precedentes)
                    else:
                        txt_precedentes = "-"
                    # 1. Estado del proyecto en este tick
                    df_hist_proy_tick = sis.hist_proyectos[
                        (sis.hist_proyectos['tick'] == t_sel) & 
                        (sis.hist_proyectos['proyecto_id'] == id_sel)
                    ]
                    estado_proy_en_tick = df_hist_proy_tick['estado'].values[0] if not df_hist_proy_tick.empty else "bloqueado"
        
                    # 2. Fila de la tarea en el historial
                    fila_tarea = df_hist_tick[df_hist_tick['tarea_id'] == tid]
        
                    # --- LÓGICA DE ESTADOS (Ya la tienes bien, la mantenemos) ---
                    if estado_proy_en_tick == "done":
                        est = "✅ Fin"
                    elif estado_proy_en_tick == "bloqueado":
                        est = "💤 Waiting"
                    else:
                        if t.tick_done is not None and t.tick_done <= t_sel:
                            est = "✅ Fin"
                        elif not fila_tarea.empty: # <--- COMPROBACIÓN ESENCIAL
                            # Ahora sí es seguro usar .values[0]
                            estado_val = fila_tarea['estado'].values[0]
                            if estado_val == "IP":
                                est = "🚀 IP"
                            elif estado_val == "disponible":
                                est = "⏳ Listo"
                            else:
                                est = "🔒 Bloq"
                        else:
                            # Si la fila está vacía en el historial para este tick
                            est = "🔒 Bloq"
        
                    # --- OBTENCIÓN DE VALORES NUMÉRICOS (CORREGIDO) ---
                    if not fila_tarea.empty:
                        # CASO A: La tarea tuvo actividad en este tick
                        val_realizado = fila_tarea['realizado'].values[0]
                        val_coste     = fila_tarea['coste'].values[0]
                        val_DP        = fila_tarea['DP'].values[0]
                        val_DPracum   = fila_tarea['DPracum'].values[0]
                       
                    else:
                        # CASO B: Sin registro en historial (porque terminó antes o aún no empieza)
                        if est == "✅ Fin":
                            val_realizado = 100
                            val_coste     = t.coste
                            val_DP        = 0
                            val_DPracum   = t.DP
                            
                            
                        else:
                            # Waiting, Listo o Bloqueado (sin actividad este tick)
                            val_realizado = 0
                            val_coste     = 0
                            val_DP        = t.DP # Mostramos su DP objetivo
                            val_DPracum   = 0
                          
        
                    def fmt_miles(valor):
                        return f"{int(round(valor, 0)):,}".replace(",", ".")
        
                    t_data.append({
                        "ID": tid, 
                        "SG": t.skill_group,
                        "Precedentes": txt_precedentes,
                        "Estado": est,
                        "DP": f"{int(round(val_DP, 0))}",
                        "DPracum": f"{int(round(val_DPracum, 0))}",
                        "Realizado": f"{int(round(val_realizado, 0))}%",
                        "Budget": f"{fmt_miles(t.budget)} €",
                        "Coste Hist.": f"{fmt_miles(val_coste)} €"
                    })
                    
                st.table(pd.DataFrame(t_data))
                
        with tabs[6]:
            st.header("📈 Comparativa de Simulaciones Syparos")
            st.markdown("""
            Esta sección permite cargar archivos **.xlsx** generados previamente para comparar cómo 
            evolucionan las métricas según diferentes configuraciones de sistema.
            """)
        
            # --- CARGADOR DE ARCHIVOS ---
            archivos_subidos = st.file_uploader(
                "Arrastra aquí tus archivos de la carpeta /outputs", 
                type=["xlsx"], 
                accept_multiple_files=True,
                help="Puedes seleccionar varios archivos manteniendo pulsado Ctrl o Cmd."
            )
        
            if archivos_subidos:
                lista_dataframes = []
                
                for excel in archivos_subidos:
                    try:
                        # Leemos específicamente el histórico
                        df_aux = pd.read_excel(excel, sheet_name='Historico_Sistema')
                        # Usamos el nombre del archivo como identificador de la serie
                        df_aux['Simulación'] = excel.name 
                        lista_dataframes.append(df_aux)
                    except Exception as e:
                        st.error(f"Error al leer {excel.name}: Asegúrate de que es un reporte válido de Syparos.")
        
                if lista_dataframes:
                    # Unimos todos los excels en una tabla maestra
                    df_master = pd.concat(lista_dataframes, ignore_index=True)
                    
                    col1, col2 = st.columns([2, 1])
                    
                    with col1:
                        # --- SELECTOR DE MÉTRICA ---
                        # Filtramos solo columnas que tengan sentido graficar (numéricas)
                        metricas_disponibles = df_master.select_dtypes(include=['number']).columns.tolist()
                        if 'tick' in metricas_disponibles: metricas_disponibles.remove('tick')
                        
                        metrica = st.selectbox("Selecciona la métrica a comparar:", metricas_disponibles)
        
                    # --- GRÁFICO INTERACTIVO (Plotly) ---
                    import plotly.express as px
        
                    fig = px.line(
                        df_master, 
                        x="tick", 
                        y=metrica, 
                        color="Simulación",
                        title=f"Evolución Temporal: {metrica}",
                        template="plotly_white",
                        line_shape="linear"
                    )
                    
                    fig.update_layout(
                        xaxis_title="Tiempo (Ticks)",
                        yaxis_title=metrica,
                        hovermode="x unified",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                    )
        
                    st.plotly_chart(fig, use_container_width=True)
        
                    # --- TABLA DE INDICADORES CLAVE (KPIs) ---
                    st.subheader("🏁 Resumen de Valores Finales")
                    # Obtenemos el último tick de cada simulación para comparar el cierre
                    df_final = df_master.groupby('Simulación').last().reset_index()
                    st.dataframe(df_final[['Simulación', metrica, 'tick']], use_container_width=True)
            else:
                st.warning("👈 Por favor, carga al menos dos archivos Excel para empezar la comparativa.")
                # --- TAB 4: RECURSOS (Protegido dentro del else) ---
                # --- TAB 7: DECISOR (100% DINÁMICO) ---
        with tabs[7]:
                    st.header("🎯 Panel de Decisión Dinámico (Vía Historial)")
                    
                    if st.session_state.sistema_activo is not None:
                        sis = st.session_state.sistema_activo
                        
                        st.info(f"Visualizando decisión para el **Tick {t_sel}**")
                        st.divider()
                
                        # 1. SELECTOR DE RECURSO
                        id_res = st.selectbox("👤 Analizar Recurso:", options=sorted(list(sis.recursos.keys())), key="sb_res_decisor")
                        recurso_obj = sis.recursos[id_res]
                
                        # 2. ACCESO AL HISTORIAL DE SKILL GROUPS
                        df_h_sgs = getattr(sis, 'hist_skill_groups', pd.DataFrame()) 
                        sgs_recurso = []
                        
                       # --- BLOQUE DE CÁLCULO DE MÁRGENES (Sincronizado) ---
                        if not df_h_sgs.empty and 'tick' in df_h_sgs.columns:
                            # 1. Definimos el nombre una sola vez
                            df_pre = df_h_sgs[df_h_sgs['fase'] == 'pre'] if 'fase' in df_h_sgs.columns else df_h_sgs
                            
                            for sg_id in recurso_obj.skill_dict.keys():
                                # 2. Ahora el nombre coincide perfectamente
                                fila_sg = df_pre[(df_pre['tick'] == t_sel) & (df_pre['sg_id'] == sg_id)]
                                valor_margen = fila_sg['margen'].values[0] if not fila_sg.empty else 0.0
                                sgs_recurso.append({'id': sg_id, 'margen': float(valor_margen)})
                        else:
                            # Fallback si no hay datos aún
                            sgs_recurso = [{'id': sg_id, 'margen': 0.0} for sg_id in recurso_obj.skill_dict.keys()]
                        
                        # --- BLOQUE DE VISUALIZACIÓN (FUERA DE LOS IF/ELSE ANTERIORES) ---
                        # 3. ORDENACIÓN (Estrategia Syparos)
                        sgs_ordenados = sorted(sgs_recurso, key=lambda x: x['margen'])
                
                        for sg in sgs_ordenados:
                            # Título del expansor con el margen actual
                            with st.expander(f"📁 SG: {sg['id']} | 💰 Margen (t={t_sel}): {round(sg['margen'], 2)}", expanded=True):
                                
                                # 4. CONSULTA AL HISTORIAL DE TAREAS
                                df_h_tareas = getattr(sis, 'hist_tareas', pd.DataFrame())
                                
                                if not df_h_tareas.empty:
                                    tareas_en_t = df_h_tareas[
                                        (df_h_tareas['tick'] == t_sel) & 
                                        (df_h_tareas['fase'] == 'pre') & # <--- FORZAMOS PRE AQUÍ
                                        (df_h_tareas['tarea_SG'] == sg['id']) &
                                        (df_h_tareas['estado'].isin(['disponible', 'disp']))
                                    ].copy()
            
                                    if not tareas_en_t.empty:
                                        df_h_proy = getattr(sis, 'hist_proyectos', pd.DataFrame())
                                        
                                        def get_info_completa_proy(row):
                                            p_id = row['proyecto_id']
                                            dato_p = df_h_proy[(df_h_proy['tick'] == t_sel) & (df_h_proy['proyecto_id'] == p_id)]
                                            if not dato_p.empty:
                                                col_prog = 'progperc' if 'progperc' in dato_p.columns else 'prog'
                                                prog = round(dato_p[col_prog].values[0], 1)
                                                val_alarma = str(dato_p['alarma'].values[0]).lower().strip()
                                                txt_alarma = "🚨 ON" if val_alarma == "on" else "🟢 OFF"
                                                return pd.Series([prog, txt_alarma])
                                            return pd.Series([0.0, "🟢 OFF"])
            
                                        tareas_en_t[['Prog_%', 'Alarma']] = tareas_en_t.apply(get_info_completa_proy, axis=1)
                                        tareas_en_t = tareas_en_t.sort_values(by='Prog_%', ascending=False)
            
                                        cols_mostrar = ['proyecto_id', 'tarea_id', 'Prog_%', 'Alarma', 'DPracum']
                                        st.dataframe(
                                            tareas_en_t[cols_mostrar].style.apply(lambda row: [
                                                'background-color: #fce4e4' if row.Alarma == "🚨 ON" else '' for _ in row
                                            ], axis=1).background_gradient(subset=['Prog_%'], cmap='RdYlGn', vmin=0, vmax=100),
                                            use_container_width=True, hide_index=True
                                        )
                                    else:
                                        st.write("✅ Sin tareas pendientes para este SG.")
                                else:
                                    st.error("No se encontró el historial de tareas.")
                    else:
                        st.info("💡 Ejecuta una simulación para habilitar el Decisor Dinámico.")