## SYPAROS V50 - TIME TRAVEL & DYNAMIC VIEW
import streamlit as st
import pandas as pd
import Syparos_app26
import copy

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
        metodo = st.selectbox("Estrategia", ["sg", "proyecto", "aleatorio"])
        max_ticks = st.number_input("Límite de Ticks (Seguridad)", value=500, step=100)

# --- 3. BOTONES DE ACCIÓN ---
c1, c2, c3 = st.columns(3)

with c1:
    if st.button("👥 1. Generar Recursos", use_container_width=True):
        st.session_state.capacidad_guardada = Syparos_app26.estructura_recursos(
            I, nSG, v_ini, c_base, c_top, niveles_pericia
        )
        st.session_state.sistema_activo = None 
        st.success("Recursos generados")
        st.rerun()

with c2:
    btn_port_ready = st.session_state.capacidad_guardada is not None
    if st.button("📂 2. Generar y Estructurar Portfolio", use_container_width=True, disabled=not btn_port_ready):
        with st.spinner("Generando y calculando budgets..."):
            proyectos_crudos = Syparos_app26.generar_proyectos(nproy, nSG, DPmin, DPmax, pesomintar, pesomaxtar)
            sis_temp = Syparos_app26.Sistema()
            st.session_state.sistema_activo = Syparos_app26.estructura_sistema(
                sis_temp, st.session_state.capacidad_guardada, proyectos_crudos, ratio_carga, metodo
            )
            st.session_state.proyectos_guardados = st.session_state.sistema_activo.proyectos
        st.success(f"Portfolio estructurado para {nSG} SGs")
        st.rerun()

with c3:
    sim_ready = st.session_state.sistema_activo is not None
    if st.button("🚀 3. Simular", use_container_width=True, type="primary", disabled=not sim_ready):
        with st.spinner("Simulando..."):
            st.session_state.sistema_activo = Syparos_app26.ejecutar_modelo(
                st.session_state.sistema_activo, I, nSG, v_ini, ratio_carga, DPmin, DPmax, 
                pesomintar, pesomaxtar, nproy, metodo, Einicial, max_ticks, st.empty()
            )
        st.success("Simulación completada")
        st.rerun()

# --- 4. NAVEGACIÓN TEMPORAL (TIME TRAVEL) ---
t_sel = 0
if st.session_state.sistema_activo:
    hist = st.session_state.sistema_activo.hist_sistema
    if not hist.empty:
        st.divider()
        st.subheader("⏳ Línea de Tiempo de la Simulación")
        max_t = int(hist['tick'].max())
        t_sel = st.slider("Selecciona Tick para inspeccionar:", 0, max_t, max_t)
        

# --- 5. PANEL DE PESTAÑAS ---
if st.session_state.capacidad_guardada or st.session_state.sistema_activo:
    
    # Definición segura
    sis = st.session_state.sistema_activo 
    
    tabs = st.tabs(["🏗️ Estructura", "📊 Sistema", "📂 Proyectos", "👥 Skill Groups", "🛠️ Recursos", "📑 Tareas"])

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
                df_base = pd.DataFrame([{"ID": k, "DP": v.DP, "Budget": getattr(v, 'budget', 0)} for k, v in proy_data.items()])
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
                # Aquí mostramos tanto 'pre' como 'post' si existen, para ver el cambio interno
                df_tabla_tick = h_sis[h_sis['tick'] == t_sel].copy()
                
                if not df_tabla_tick.empty:
                    # Formateamos decimales para que no salgan 10 números tras la coma
                    st.dataframe(
                        df_tabla_tick.style.format(precision=3, thousands=".", decimal=","),
                        use_container_width=True
                    )
                else:
                    st.info(f"No hay datos registrados para el Tick {t_sel}")
            else:
                st.info("No hay historial disponible.")

        # --- TAB 2: PROYECTOS (Con iconos) ---
        with tabs[2]:
            st.subheader(f"📂 Estado del Portfolio en Tick {t_sel}")
            data_p = []
            for k, v in sis.proyectos.items():
                t_ini = getattr(v, 'tini', None)
                t_fin = getattr(v, 'tfin', None)
                
                # Lógica de 3 estados con iconos
                if t_fin is not None and t_fin <= t_sel:
                    status = "✅ Done"
                elif t_ini is not None and t_ini <= t_sel:
                    status = "🚀 IP"
                else:
                    status = "🔒 Bloqueado"
                
                data_p.append({
                    "ID": k, 
                    "DP": v.DP, 
                    "Estado": status, 
                    "Inicio": t_ini, 
                    "Fin": t_fin
                })
            
            df_p = pd.DataFrame(data_p)
            st.dataframe(df_p, use_container_width=True)
   # --- TAB 3: SKILL GROUPS (Protegido dentro del else) ---
        with tabs[3]:
            st.subheader(f"👥 Carga por Skill Group en Tick {t_sel}")
            # Usamos getattr por seguridad extra
            df_sg = getattr(sis, 'hist_skill_groups', pd.DataFrame())
            
            if not df_sg.empty:
                if 'fase' in df_sg.columns: 
                    df_sg = df_sg[df_sg['fase'] == 'pre']
                
                st.dataframe(df_sg[df_sg['tick'] == t_sel], use_container_width=True)
                
                # Gráfica comparativa
                ids = sorted(df_sg['sg_id'].unique())
                sel_sg = st.multiselect("Comparar SGs:", ids, default=ids[:2], key="ms_sg_tab")
                if sel_sg:
                    df_piv = df_sg[(df_sg['tick'] <= t_sel) & (df_sg['sg_id'].isin(sel_sg))]
                    st.line_chart(df_piv.pivot_table(index='tick', columns='sg_id', values='DP', aggfunc='mean'))
            else:
                st.info("No hay datos históricos de Skill Groups.")

        # --- TAB 4: RECURSOS (Protegido dentro del else) ---
        with tabs[4]:
            st.subheader(f"🛠️ Ocupación de Recursos en Tick {t_sel}")
            df_res = getattr(sis, 'hist_recursos', pd.DataFrame())
            
            if not df_res.empty:
                if 'fase' in df_res.columns: 
                    df_res = df_res[df_res['fase'] == 'pre']
                st.dataframe(df_res[df_res['tick'] == t_sel], use_container_width=True)
            else:
                st.info("No hay datos históricos de recursos.")

        # --- TAB 5: TAREAS (Protegido dentro del else) ---
        with tabs[5]:
            st.subheader(f"📑 Auditoría de Tareas en Tick {t_sel}")
            if sis.proyectos:
                id_sel = st.selectbox("Selecciona Proyecto:", options=list(sis.proyectos.keys()), key="audit_tasks_final")
                p_obj = sis.proyectos[id_sel]
                t_data = []
                for tid, t in p_obj.tareas.items():
                    # Lógica de estados
                    if t.tick_done and t.tick_done <= t_sel: est = "✅ Fin"
                    elif t.tick_IP and t.tick_IP <= t_sel: est = "🚀 IP"
                    elif t.tick_disp and t.tick_disp <= t_sel: est = "⏳ Listo"
                    else: est = "🔒 Bloq"
                    
                    t_data.append({
                        "ID": tid, 
                        "SG": t.skill_group, 
                        "Estado": est, 
                        "Avance": "100%" if est == "✅ Fin" else "..."
                    })
                st.table(pd.DataFrame(t_data))