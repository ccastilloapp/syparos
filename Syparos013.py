""" MODELO ESTABLE CON COSTES
==========================
IMPORT
==========================
"""
import numpy as np
import pandas as pd
import networkx as nx
import random
import math
import statistics
from collections import defaultdict
import matplotlib.pyplot as plt
from datetime import datetime
import io
pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', None)
pd.set_option('display.max_rows', None)

"""
==========================
DEFINIMOS ENTIDADES
==========================
"""
class Recurso:
    def __init__(self, id_recurso, skill_dict):
        self.id = id_recurso
        self.skill_dict = skill_dict  # dict {SG: nivel}
        self.recurso_dict = {}
        # Estado dinámico
        self.estado = "libre"
        self.sg_actual = None
        self.tarea_actual = None      # Objeto Tarea
        self.tarea_actual_id = None   # ID de la tarea
        self.proyecto_actual = None    # Objeto Proyecto (Crucial para sumar DPr)
        self.proyecto_actual_id = None # ID del proyecto

        # Factores de Rendimiento (Iniciados en 1 para evitar ceros accidentales)
        self.rend_pericia = 1.0
        self.rend_fluc = 1.0
        self.rend_retraso = 1.0
        self.rend_prep = 1.0
        self.rend = 0.0
        self.DPr = 0.0
        self.coste_h=0.0
        self.Cip=0.0
        self.Clib=0.0
        self.Crtick=0.0
        
   
        
        
class SG:
    def __init__(self, id_sg, recursos):
        self.id_sg = id_sg
        self.DP=0
        self.DPr=0
        self.estado="libre"
        # Lista de IDs de recursos que pueden trabajar aquí
        self.recursos = recursos

        # Estado dinámico
        self.recursos_asignados = []       # recursos trabajando ahora
        self.I = 0           # capacidad prevista (horas/tick)
        self.aI = 0        # horas realmente completadas
        self.B = 0
        self.Br = self.B
        self.margen = 0
        self.consB=0
        self.consBacum=0
        self.DPracum=0
        self.prog=0
        self.progperc=0
        self.coste_h=0
        self.coste=0
        
class Tarea:
    def __init__(self, tarea_id, proyecto_id, DP, skill_group):
        # Aseguramos que proyecto_id sea numérico para el ID global
        p_id_numeric = int(str(proyecto_id).replace("P_", "")) if isinstance(proyecto_id, str) else proyecto_id
        self.tarea_id_global = p_id_numeric * 1000 + tarea_id
        self.tarea_id = tarea_id
        self.proyecto_id = proyecto_id
        self.DP = DP
        self.skill_group = skill_group
        self.estado = "bloqueada"
        self.recurso_asignado = None
        self.setup = 0
        self.DPr = 0
        self.DPracum = 0
        self.rend = 0
        self.tick_bloq = None
        self.tick_disp = None
        self.tick_IP = None
        self.tick_done = None
        self.realizado=0
        self.budget = 0
        self.coste = 0
        self.Cip = 0.0
        self.Clib = 0.0
        self.precedentes = [] # Añadimos esto para que no de error

class Proyecto:
    def __init__(self, proyecto_id, sistema=None): # <--- sistema opcional
        self.proyecto_id = proyecto_id
        self.dmin=0
        self.leadtime=0
        self.tareas={}
        self.estado = "bloqueado"
        self.DP = 0 
        self.prog=0
        self.progperc=0
        self.realizado=0
        self.leadratio=0
        self.aI=0
        # Quitamos el cálculo directo de Fmed aquí para evitar errores de división por cero
        self.Fmed = 0
        self.Frlead=0
        self.Frcrit=0
        self.tini=None
        self.tfin=None
        self.days2deadline=None
        self.deliv_ratio=0
        self.DPr=0
        self.DPracum=0
        self.rend=0
        self.alarma="off"
        self.budget=0
        self.coste=0
    def agregar_tarea(self, tarea):
        self.tareas[tarea.tarea_id] = tarea
        
class Sistema:
    def __init__(self):
        self.I=10
        self.nSG=3
        self.versatilidad_ini=0.4
        self.ratio_carga=2
        self.DPminproy=500
        self.DPmaxproy=2500
        self.pesomintar=10
        self.pesomaxtar=50
        self.nproymax=50
        self.metodo="sg"
        self.Einicial=0.8
        self.max_ticks_val=500
        self.jornada=8
        self.versatilidad=0
        self.contador_id=None
        self.sg_names=[]
        self.proyectos = {}  # diccionario: {id_proyecto: Proyecto}
        self.DP = 0 
        self.rtc = 0 
        self.Er = 0.05
        self.rtr = 0
        self.B = 0
        self.D=0
        self.Ec=self.DP/self.D if self.D > 0 else 0.05
        self.consB=0
        self.DPr=0
        self.DPracum=0
        self.realizado=0
        self.consBacum=0
        self.margen=0
        self.prog=0
        self.progperc=0
        self.Boc=0
        self.Bor=0
        self.Bmod=0
        self.next_tarea_id = 1
        self.skill_groups={}
        self.recursos={}
        self.rend=0
        self.tick=0
        self.tini=0
        self.next_tarea_id=1
        self.proyectos_done=0
        self.budget=0
        self.Cip=0.0
        self.Clib=0.0
        self.coste=0
        self.hist_recursos = pd.DataFrame()
        self.hist_skill_groups = pd.DataFrame()
        self.hist_tareas = pd.DataFrame()
        self.hist_proyectos = pd.DataFrame()
        self.hist_sistema = pd.DataFrame()

            
        
            
    def update_sistema(self):
        # 1. Identificar proyectos en ejecución (IP)
        # El DP solo desaparece cuando el proyecto sale de este grupo
        proyectos_ip = [p for p in self.proyectos.values() if p.estado == "IP"]
        
        # 2. Calcular DP total del sistema activo
        # Sumamos el DP de todos los proyectos IP (independientemente de tareas 'done')
        self.DP = sum(p.DP for p in proyectos_ip)
        
        # 3. Métricas globales del sistema
        if self.DP > 0:
            self.D = self.I * self.rtc
            self.B = self.D - self.DP 
            self.Ec = self.DP / self.D if self.D > 0 else 0
            self.Boc = self.B * (1 - self.Ec)
        else:
            self.D = self.B = self.Ec = self.Boc = 0
          
        # 4. Actualizar métricas de cada proyecto
        for proyecto in proyectos_ip:
            # Aquí el DP es el del proyecto completo
            proyecto.Fmed = proyecto.DP / proyecto.leadtime if proyecto.leadtime > 0 else 0   
                 
        # 5. Actualizar Skill Groups (SGs)
        for sg_id, sg_obj in self.skill_groups.items():
            # 🚩 PASO SÓLIDO: DP del SG = Suma de TODAS las tareas de proyectos IP en este grupo
            # No filtramos por t.estado != "done"
            tareas_sg_activas = [
                t for p in proyectos_ip 
                for t in p.tareas.values() 
                if str(t.skill_group) == sg_id
            ]
            
            # El DP del grupo es constante mientras los proyectos no terminen
            sg_obj.DP = sum(t.DP for t in tareas_sg_activas)
            
            # Capacidad Planificada (I) proporcional a la carga comprometida
            if self.DP > 0:
                sg_obj.I = (sg_obj.DP / self.DP) * self.I
            else:
                sg_obj.I = 0
            
            # El Buffer (B) refleja el compromiso total vs capacidad
            sg_obj.B = (sg_obj.I * self.rtc) - sg_obj.DP
            
            # Limpiamos solo la producción real para el tick actual
            sg_obj.aI = 0
        


    def generar_proyecto(self, proyecto_id):
            # 1️⃣ DP OBJETIVO
            H_objetivo = random.uniform(self.DPminproy, self.DPmaxproy)
            
            # 2️⃣ Número de tareas (basado en peso medio)
            peso_medio = (self.pesomintar + self.pesomaxtar) / 2
            n_tareas = max(1, int(1 / peso_medio))
            
            # 3️⃣ Pesos aleatorios
            pesos_relativos = [random.uniform(0.5, 1.5) for _ in range(n_tareas)]
            suma_pesos_relativos = sum(pesos_relativos)
            
            proyecto = Proyecto(proyecto_id=proyecto_id, sistema=self)
            proyecto.tini = self.tick
            
            # 4️⃣ Creación de tareas
            tareas = []
            dp_acumulado = 0
            for i in range(n_tareas):
                if i == n_tareas - 1:
                    horas = int(H_objetivo - dp_acumulado)
                else:
                    proporcion = pesos_relativos[i] / suma_pesos_relativos
                    horas = int(proporcion * H_objetivo)
                    dp_acumulado += horas
                
                horas = max(1, horas)
                sg = random.choice(self.sg_names)
                
                # Usamos el atributo de clase para IDs correlativos
                self.next_tarea_id += 1
                tarea = Tarea(
                    tarea_id=self.next_tarea_id, 
                    proyecto_id=proyecto_id, 
                    DP=horas, 
                    skill_group=sg
                )
                
                tarea.setup = random.uniform(0.05, 0.15)
                tareas.append(tarea)
                
            # 5️⃣ Precedencias
            max_precedentes = 2
            for tarea in tareas:
                posibles_precedentes = [t for t in tareas if t.tarea_id < tarea.tarea_id]
                if posibles_precedentes:
                    n_pre = random.randint(1, min(max_precedentes, len(posibles_precedentes)))
                    tarea.precedentes = random.sample(posibles_precedentes, n_pre)
                    tarea.estado = "bloqueada"
                    tarea.tick_bloq = self.tick
                else:
                    tarea.precedentes = []
                    tarea.estado = "disponible"
                    tarea.tick_disp = self.tick
                proyecto.agregar_tarea(tarea)
        
            # 6️⃣ Camino Crítico (CCPM) con NetworkX
            # 
            G = nx.DiGraph()
            for tarea in tareas:
                if not tarea.precedentes:
                    G.add_edge("start", tarea, weight=tarea.DP)
                else:
                    for pre in tarea.precedentes:
                        G.add_edge(pre, tarea, weight=tarea.DP)
        
            path_objs = nx.dag_longest_path(G, weight="weight")
            proyecto.camino_critico = [t for t in path_objs if t != "start"]
            proyecto.dmin = nx.dag_longest_path_length(G, weight="weight")
            proyecto.DP = sum(t.DP for t in tareas)
            
            # 🚩 PASO FIRME: Solo devolvemos el objeto, no lo registramos aquí 
            # para evitar conflictos con la lógica de carga inicial.
            return proyecto
        
    

    def leadtimes_iniciales(self):
            # 1️⃣ Filtrar proyectos en curso
            proyectos_ip = [p for p in self.proyectos.values() if p.estado == "IP"]
            if not proyectos_ip:
                return
    
            # 2️⃣ Parámetros de carga del sistema
            self.DP = sum(p.DP for p in proyectos_ip)
            
            # d_promedio: Media ponderada de la duración mínima según el peso del proyecto
            d_promedio = (sum(p.DP * p.dmin for p in proyectos_ip) / self.DP) if self.DP > 0 else 1.0
            
            self.Ec = self.Einicial
            # RTC: Capacidad de tiempo de recursos
            self.rtc = self.DP / (self.I * self.Ec) if (self.I * self.Ec) > 0 else 1.0
            
            for proyecto in proyectos_ip:
                # Factor de estiramiento por saturación (Ley de Little implícita)
                factor = self.rtc / d_promedio if d_promedio > 0 else 1.0
                proyecto.leadtime = max(proyecto.dmin * factor, proyecto.dmin)
                
                # 3️⃣ Eficiencia del Proyecto (Basada en el Bor del sistema)
                divisor_efi = self.I * proyecto.leadtime
                ratio_bor = self.Bor / divisor_efi if divisor_efi > 0 else 0
                efi_proyecto = max(1 - (ratio_bor)**0.5, 0.1)
                
                proyecto.budget = 0.0 
                
                for tarea in proyecto.tareas.values():
                    # --- SOLUCIÓN PASO FIRME: Acceso directo por nombre ---
                    # tarea.skill_group ya es "SG_1", "SG_2", etc.
                    tsg_name = tarea.skill_group 
                    sg_obj = self.skill_groups.get(tsg_name) # <--- Usamos el nombre como llave
                    
                    if sg_obj:
                        coste_previsto_h = sg_obj.coste_h
                    else:
                        # Fallback de seguridad por si el nombre no existe
                        coste_previsto_h = 25.0 
                    
                    # 4️⃣ BUDGET ESTÁTICO: (Esfuerzo * Coste) / Eficiencia
                    # Refleja el coste real ponderado por la ineficiencia esperada
                    tarea.budget = round(float((tarea.DP * coste_previsto_h) / efi_proyecto), 2)
                    
                    # Acumulamos en el presupuesto total del proyecto
                    proyecto.budget += tarea.budget
    
            # budget total del sistema
            self.budget = sum(p.budget for p in proyectos_ip)
                
    def leadtime_nuevo(self, proyecto_id):
            # 1️⃣ Identificar el resto de proyectos en curso
            proyectos_ip = [
                p for p in self.proyectos.values()
                if p.estado == "IP" and p.proyecto_id != proyecto_id
            ]
            
            # 2️⃣ Cálculos de demanda y coeficientes para la nueva solución
            DP_resto = sum(p.DP for p in proyectos_ip)
            DP_sumpond = sum(p.DP * p.leadtime for p in proyectos_ip)
            
            a = self.DP
            b = self.Bor
            coeficientes = [a, -(2*a + b), a]
            
            # Resolver ecuación de eficiencia (Esol)
            Esol = next((r.real for r in np.roots(coeficientes) if np.isreal(r) and 0 < r.real < 1), None)
            
            if Esol is None: Esol = self.Einicial # Fallback de seguridad
            
            Dsol = a / Esol
            self.rtc = Dsol / self.I if self.I > 0 else 1.0
            
            # 3️⃣ Calcular y asignar el nuevo Leadtime al proyecto entrante
            proyecto = self.proyectos[proyecto_id]
            lt_nuevo = (self.rtc * self.DP - DP_sumpond) / proyecto.DP if proyecto.DP > 0 else proyecto.dmin
            proyecto.leadtime = max(lt_nuevo, proyecto.dmin)
           
    
            # ==========================================================
            # 4️⃣ CÁLCULO DE BUDGET PARA EL NUEVO PROYECTO
            # ==========================================================
            # Calculamos la eficiencia específica para este presupuesto
            divisor_efi = self.I * proyecto.leadtime
            ratio_bor = self.Bor / divisor_efi if divisor_efi > 0 else 0
            efi_proyecto = max(1 - (ratio_bor)**0.5, 0.1) # Mínimo 10% eficiencia
            
            proyecto.budget = 0.0 
            
            for tarea in proyecto.tareas.values():
                # Obtener el índice del Skill Group (ej: "SG_1" -> 0)
                try:
                    # Usamos str() para asegurar que split funcione aunque venga como objeto
                    idx_sg = int(str(tarea.skill_group).split('_')[1]) - 1
                except (IndexError, ValueError, AttributeError):
                    idx_sg = 0 
                
                # Obtener el objeto SG real (donde guardamos el coste_h en estructura_recursos)
                sg_obj = self.skill_groups.get(idx_sg)
                coste_previsto_h = sg_obj.coste_h if sg_obj else 25.0 # Fallback 25.0
                
                # Budget Estático de la tarea: (Esfuerzo * Coste) / Eficiencia
                tarea.budget = round(float((tarea.DP * coste_previsto_h) / efi_proyecto), 2)
                
                # Acumular en el total del proyecto
                proyecto.budget += tarea.budget
            # ==========================================================
    
            # 5️⃣ Reset de consumos acumulados para la nueva versión del sistema
            for sg in self.skill_groups.values():
                sg.consBacum = 0
                
            for p in self.proyectos.values(): 
                if p.estado == "IP":
                    p.consBacum = 0.0
                    
                
   

    def asignar_tareas(self, metodo):
        """
        Asigna recursos en estado 'libre' a tareas en estado 'disponible'
        basándose en el método de prioridad seleccionado.
        """
        # 1. Identificar capacidad disponible (Recursos "libre")
        recursos_libres = [
            r for r in self.recursos.values()
            if r.estado == "libre"
        ]
    
        if not recursos_libres:
            return
        
        # 2. Comprobar si hay proyectos en alarma para forzar prioridad
        hay_alarma = any(
            p.estado == "IP" and getattr(p, 'alarma', 'off') == "on"
            for p in self.proyectos.values()
        )
        
        # Si hay alarma, el método 'proyecto' manda (salvo que sea aleatorio)
        if hay_alarma and metodo != "aleatorio":
            metodo = "proyecto"
    
        # --- ESTRATEGIA A: PRIORIDAD POR SKILL GROUP (SG) ---
        if metodo == "sg":
            # Ordenamos los grupos por su margen de seguridad
            sgs_ordenados = sorted(
                self.skill_groups.values(),
                key=lambda sg: getattr(sg, 'margen', 0)
            )
    
            for sg in sgs_ordenados:
                sg_id = sg.id_sg
    
                # Tareas del SG que están "disponible" (listas para empezar)
                tareas = sorted(
                    [
                        t for p in self.proyectos.values() if p.estado == "IP"
                        for t in p.tareas.values()
                        if str(t.skill_group) == sg_id and t.estado == "disponible"
                    ],
                    key=lambda t: self.proyectos[t.proyecto_id].progperc
                )
    
                # Recursos que saben trabajar en este SG, ordenados por pericia
                recursos_aptos = sorted(
                    [r for r in recursos_libres if r.skill_dict.get(sg_id, 0) > 0],
                    key=lambda r: r.skill_dict.get(sg_id, 0),
                    reverse=True
                )
    
                while tareas and recursos_aptos:
                    tarea = tareas.pop(0)
                    recurso = recursos_aptos.pop(0)
                    self._asignar(tarea, recurso, sg_id)
                    recursos_libres.remove(recurso) # Ya no está "libre", ahora es "IP"
    
        # --- ESTRATEGIA B: PRIORIDAD POR PROYECTO ---
        elif metodo == "proyecto":
            proyectos = sorted(
                [p for p in self.proyectos.values() if p.estado == "IP"],
                key=lambda p: getattr(p, 'leadratio', 0),
                reverse=True
            )
    
            for p in proyectos:
                # Tareas "disponible" del proyecto prioritario
                tareas = [t for t in p.tareas.values() if t.estado == "disponible"]
    
                for tarea in tareas:
                    sg_id = tarea.skill_group
                    # Buscamos recursos entre los que aún quedan "libre"
                    recursos_aptos = [
                        r for r in recursos_libres 
                        if r.skill_dict.get(sg_id, 0) > 0
                    ]
    
                    if not recursos_aptos:
                        continue
    
                    # Elegimos al mejor para este proyecto crítico
                    recurso = max(recursos_aptos, key=lambda r: r.skill_dict.get(sg_id, 0))
                    self._asignar(tarea, recurso, sg_id)
                    recursos_libres.remove(recurso)
    
        # --- ESTRATEGIA C: ALEATORIO ---
        elif metodo == "aleatorio":
            import random
            tareas = [
                t for p in self.proyectos.values() if p.estado == "IP"
                for t in p.tareas.values()
                if t.estado == "disponible"
            ]
            
            random.shuffle(tareas)
            random.shuffle(recursos_libres)
    
            for tarea in tareas:
                sg_id = tarea.skill_group
                recursos_aptos = [r for r in recursos_libres if r.skill_dict.get(sg_id, 0) > 0]
    
                if not recursos_aptos:
                    continue
    
                recurso = random.choice(recursos_aptos)
                self._asignar(tarea, recurso, sg_id)
                recursos_libres.remove(recurso)
                
        # --- ESTRATEGIA D: Alarma ---
        elif metodo == "alarma":
            # 1. Separamos proyectos en IP que tengan tareas disponibles
            proyectos_ip = [p for p in self.proyectos.values() if p.estado == "IP"]
            
            # Subgrupo A: Proyectos con Alarma ON
            proyectos_alarma = sorted(
                [p for p in proyectos_ip if getattr(p, 'alarma', 'off').lower() == 'on'],
                key=lambda p: getattr(p, 'leadratio', 0),
                reverse=True
            )
            
            # Subgrupo B: Resto de proyectos (Alarma OFF)
            proyectos_normales = [p for p in proyectos_ip if getattr(p, 'alarma', 'off').lower() != 'on']

            # --- PASO A: Atender primero las Urgencias (Alarmas) ---
            for p in proyectos_alarma:
                tareas_disp = [t for t in p.tareas.values() if t.estado == "disponible"]
                for tarea in tareas_disp:
                    sg_id = tarea.skill_group
                    recursos_aptos = [r for r in recursos_libres if r.skill_dict.get(sg_id, 0) > 0]
                    
                    if recursos_aptos:
                        # Asignamos al mejor recurso disponible para sacar la urgencia rápido
                        recurso = max(recursos_aptos, key=lambda r: r.skill_dict.get(sg_id, 0))
                        self._asignar(tarea, recurso, sg_id)
                        recursos_libres.remove(recurso)
                        if not recursos_libres: return # Salimos si no hay más gente

            # --- PASO B: Si sobran recursos, atender por Margen de SG ---
            if recursos_libres:
                # Obtenemos los márgenes actuales (asumiendo que tienes self.hist_skill_groups o similar)
                # Si no, ordenamos los SGs por el que tenga el margen más bajo (cuello de botella)
                sgs_ordenados = sorted(
                    self.skill_groups.keys(), 
                    key=lambda sg: getattr(self.skill_groups[sg], 'margen', 0)
                )

                for sg_id in sgs_ordenados:
                    # Buscamos tareas de ese SG en los proyectos que NO están en alarma
                    tareas_sg = []
                    for p in proyectos_normales:
                        for t in p.tareas.values():
                            if t.estado == "disponible" and t.skill_group == sg_id:
                                # Guardamos la tarea y el leadratio de su proyecto para desempatar
                                tareas_sg.append({'tarea': t, 'lr': getattr(p, 'leadratio', 0)})
                    
                    # Ordenamos las tareas de este SG por el LeadRatio del proyecto (el más crítico primero)
                    tareas_sg = sorted(tareas_sg, key=lambda x: x['lr'], reverse=True)

                    for item in tareas_sg:
                        tarea = item['tarea']
                        recursos_aptos = [r for r in recursos_libres if r.skill_dict.get(sg_id, 0) > 0]
                        
                        if recursos_aptos:
                            recurso = max(recursos_aptos, key=lambda r: r.skill_dict.get(sg_id, 0))
                            self._asignar(tarea, recurso, sg_id)
                            recursos_libres.remove(recurso)
                            if not recursos_libres: return

    def _asignar(self, tarea, recurso, sg_id):
        """
        Realiza el vínculo físico entre tarea y recurso.
        """
        # 1. El recurso deja de estar "libre" para estar "IP"
        recurso.estado = "IP" 
        
        # 2. La tarea deja de estar "disponible" para estar "IP"
        tarea.estado = "IP"
        
        # 3. Guardar referencias mutuas
        recurso.tarea_actual = tarea  
        recurso.tarea_actual_id = tarea.tarea_id
        recurso.proyecto_actual_id = tarea.proyecto_id
        recurso.sg_actual = sg_id
        
        tarea.recurso_asignado = recurso.id # Guardamos el ID del recurso
        
        # 4. Capturar el nivel de pericia en el momento de la asignación
        recurso.nivel_actual = recurso.skill_dict.get(sg_id, 0)
        
        # 5. Marcar tiempos de inicio real
        tarea.tick_IP = self.tick
        if not hasattr(tarea, 'tini_real') or tarea.tini_real is None:
            tarea.tini_real = self.tick

        # 6. Registrar al recurso en la lista de trabajo del Skill Group
        if sg_id in self.skill_groups:
            self.skill_groups[sg_id].recursos_asignados.append(recurso)
          
    def calcular_rendimiento_global(self, tick):
            # 1. RESET de contadores
            for sg in self.skill_groups.values():
                sg.DPr = 0.0
                sg.consB = 0.0
            for proyecto in self.proyectos.values():
                proyecto.DPr = 0.0
    
            # 2. CÁLCULO INDIVIDUAL
            for r in self.recursos.values():
                # Inicializamos a 0 por seguridad para que el registro no falle
                r.rend_pericia = r.rend_fluc = r.rend_retraso = r.rend_prep = r.rend = r.DPr = 0.0

                if r.estado == "IP":
                    # A. Lógica dinámica de pericia
                    nivel_actual = r.skill_dict.get(r.sg_actual, 0)
                    n_max = getattr(self, 'niveles_pericia', 3) 
                    
                    distancia = max(0, n_max - nivel_actual)
                    # Penalización del 10% por nivel de distancia
                    r.rend_pericia = max(0.1, 1.0 - (distancia * 0.1)) 
                    
                    # B. Factores aleatorios y de entorno
                    r.rend_fluc = np.random.normal(loc=1.0, scale=0.2)
                    r.rend_retraso = 0 if np.random.random() < 0.001 else 1.0
                    
                    # C. Rendimiento por preparación (Setup)
                    proyecto_r = self.proyectos.get(r.proyecto_actual_id)
                    if proyecto_r:
                        tarea = proyecto_r.tareas.get(r.tarea_actual_id)
                        r.rend_prep = 1 - (tarea.setup if (tarea and hasattr(tarea, 'setup')) else 0.0)
                        
                        # D. Cálculo final de producción
                        r.rend = r.rend_pericia * r.rend_fluc * r.rend_retraso * r.rend_prep
                        tarea.rend=r.rend
                        # Importante: Asegúrate de que self.jornada esté definido (ej: 8)
                        jornada_val = getattr(self, 'jornada', 8)
                        r.DPr = r.rend * jornada_val

                        # E. Sumamos al SG y al Proyecto
                        if r.sg_actual in self.skill_groups:
                            self.skill_groups[r.sg_actual].DPr += r.DPr
                        proyecto_r.DPr += r.DPr
    
            # 3. CÁLCULO DE MÁRGENES (Igual que antes)
            rtc_val = getattr(self, 'rtc', 1.0)
            jornada_val = getattr(self, 'jornada', 8.0)
            for sg in self.skill_groups.values():
                if rtc_val > 0:
                    sg.consB = ((sg.DP / rtc_val) * jornada_val) - sg.DPr
                    
                
    def registrar_estado_recursos(self, tick, fase):
        filas = []
        
        # 0️⃣ RESET Y SINCRONIZACIÓN REAL DE PROYECTOS
        # Limpiamos la referencia para asegurar que solo registramos lo que ocurre HOY
        for r in self.recursos.values():
            r.proyecto_actual_id = None
    
        # Mapeamos qué recurso está en qué proyecto según las tareas "IP"
        for p_id, p in self.proyectos.items():
            if p.estado == "IP":
                for t in p.tareas.values():
                    if t.estado == "IP" and t.recurso_asignado:
                        res_id = t.recurso_asignado
                        if res_id in self.recursos:
                            self.recursos[res_id].proyecto_actual_id = p_id
    
        # 1️⃣ BUCLE DE RECURSOS PARA CÁLCULO Y REGISTRO
        for r in self.recursos.values():
            
            # Aseguramos que los atributos existan (Seguridad V22)
            if not hasattr(r, 'Cip'): r.Cip = 0.0
            if not hasattr(r, 'Clib'): r.Clib = 0.0
            if not hasattr(r, 'Crtick'): r.Crtick = 0.0
            
            # 2️⃣ ACTUALIZACIÓN DE COSTES (Solo en fase "pre" y tick > 0)
            if fase == "pre" and tick > 0:
                # El coste de la jornada de hoy (Coste/hora * horas jornada)
                r.Crtick = float(r.coste_h * self.jornada)
                
                # --- PASO FIRME: ACUMULADORES DIRECTOS ---
                # Si tiene proyecto hoy, sumamos al coste "In-Progress"
                if r.proyecto_actual_id is not None:
                    r.Cip += r.Crtick
                # Si no tiene proyecto hoy, sumamos al coste "Libre" (Desperdicio)
                else:
                    r.Clib += r.Crtick
    
            # 3️⃣ CAPTURA DE VALORES PARA EL HISTÓRICO
            # Usamos getattr por si algún rendimiento no se ha calculado aún
            rend_def = getattr(r, "rend", 0.0)
            rendper_def = getattr(r, "rend_pericia", 0.0)
            rendfluc_def = getattr(r, "rend_fluc", 0.0)
            rendretraso_def = getattr(r, "rend_retraso", 0.0)
            rendprep_def = getattr(r, "rend_prep", 0.0)
            produccion_real = getattr(r, "DPr", 0.0)
            
            # Nivel de pericia en el SG donde está trabajando
            nivel_actual = r.skill_dict.get(r.sg_actual, 0) if (hasattr(r, 'skills') and r.sg_actual) else 0
    
            # 4️⃣ CONSTRUCCIÓN DE LA FILA
            filas.append({
                "tick": tick,
                "fase": fase,
                "recurso_id": r.id,
                "estado": r.estado,
                "sg_actual": r.sg_actual,
                "tarea_actual": r.tarea_actual_id,
                "proyecto_id": r.proyecto_actual_id,
                "nivel_pericia": nivel_actual,
                "rend_per": rendper_def,
                "rend_fluc": rendfluc_def,
                "rend_retraso": rendretraso_def,
                "rend_prep": rendprep_def,
                "rendimiento": rend_def,
                "DPr": produccion_real,
                "coste_h": r.coste_h,
                "Crtick": r.Crtick,
                "Cip": r.Cip,
                "Clib": r.Clib,
                
            })
    
        # 5️⃣ VOLCADO AL DATAFRAME GLOBAL
        if filas:
            nuevo_hist = pd.DataFrame(filas)
            # Concatenamos el nuevo tick al histórico acumulado
            self.hist_recursos = pd.concat([self.hist_recursos, nuevo_hist], ignore_index=True)
        
    def registrar_estado_SGs(self, tick, fase):
            filas = []
            
            # 1️⃣ ACTUALIZACIÓN DE ACUMULADOS (Solo al inicio del día)
            if fase == "pre" and tick > 0:
                for sg in self.skill_groups.values():
                    # DPr (Producción real del tick anterior) se suma al acumulado
                    sg.DPracum += getattr(sg, 'DPr', 0.0)
                    # consB (Consumo de Buffer del tick anterior) se suma al acumulado
                    sg.consBacum += getattr(sg, 'consB', 0.0)
        
            # 2️⃣ BUCLE DE CÁLCULO POR CADA SKILL GROUP
            for sg_id, sg in self.skill_groups.items():
                
                # --- CAPACIDAD REAL (aI) ---
                # Contamos cuántos recursos están "IP" específicamente en este SG
                recursos_activos = [
                    r for r in self.recursos.values()
                    if r.estado == "IP" and r.sg_actual == sg_id
                ]
                sg.aI = len(recursos_activos)
        
                # --- MÉTRICAS DE BUFFER Y MARGEN ---
                # Br = Buffer Remanente (Buffer Total - Buffer Consumido)
                sg.Br = sg.B - sg.consBacum
                # Margen % (Qué porcentaje del colchón de tiempo nos queda)
                sg.margen = (sg.Br / sg.B * 100) if sg.B > 0 else 0
        
                # --- MÉTRICAS DE PROGRESO (Curva S) ---
                # Calculamos el progreso esperado vs real
                # Formula: (Real Acumulado) - (Lo que debería llevar según rtc y tiempo transcurrido)
                tiempo_transcurrido = tick - self.tini
                progreso_esperado = (sg.DP / self.rtc) * tiempo_transcurrido if self.rtc > 0 else 0
                
                sg.prog = sg.DPracum - progreso_esperado
                sg.progperc = (sg.prog / sg.DP * 100) if sg.DP > 0 else 0
                
                # 3️⃣ PREPARACIÓN DE LA FILA PARA EL HISTÓRICO
                filas.append({
                    "tick": tick,
                    "fase": fase,
                    "sg_id": sg_id,
                    "I": sg.I,             # Capacidad nominal (Plantilla)
                    "aI": sg.aI,           # Capacidad asignada (Trabajando)
                    "DP": sg.DP,           # Carga total de trabajo inicial
                    "DPr": sg.DPr,         # Producción en este tick
                    "DPracum": sg.DPracum, # Producción total hasta hoy
                    "consB": sg.consB,     # Consumo de buffer en este tick
                    "consBacum": sg.consBacum,
                    "B": sg.B,             # Buffer inicial total
                    "Br": sg.Br,           # Buffer restante
                    "margen": sg.margen,   # % de salud del SG
                    "progperc": sg.progperc,
                    "coste_h": sg.coste_h
                })
        
            # 4️⃣ VOLCADO AL DATAFRAME
            if filas:
                self.hist_skill_groups = pd.concat(
                    [self.hist_skill_groups, pd.DataFrame(filas)],
                    ignore_index=True
                )
        
    
    def registrar_estado_tareas(self, tick, fase):
        filas = []
        
        # 1️⃣ INICIALIZACIÓN Y BOLSA DE OCIOSIDAD
        if not hasattr(self, '_temp_datos_pre'):
            self._temp_datos_pre = {}
    
        plus_ociosidad_unitario = 0.0
        if fase == "pre" and tick > 0:
            recursos_libres = [r for r in self.recursos.values() if r.estado == "libre"]
            coste_ocioso_total = sum(getattr(r, 'coste_h', 0.0) for r in recursos_libres) * getattr(self, 'jornada', 8.0)
            
            tareas_ip_hoy = [t for p in self.proyectos.values() if p.estado == "IP" 
                             for t in p.tareas.values() if t.estado == "IP"]
            
            if tareas_ip_hoy:
                plus_ociosidad_unitario = coste_ocioso_total / len(tareas_ip_hoy)
    
        # 2️⃣ BUCLE DE REGISTRO
        for proyecto_id, proyecto in self.proyectos.items():
            if proyecto.estado == "bloqueado":
                continue
    
            for tarea_id, tarea in proyecto.tareas.items():
                # 3️⃣ LÓGICA POR FASE
                if fase == "pre":
                    # A. Si hay trabajo, actualizamos el objeto (Solo en PRE)
                    if tick > 0:
                        recursos_asignados = [
                            r for r in self.recursos.values()
                            if r.estado == "IP" and r.proyecto_actual_id == proyecto_id and r.tarea_actual_id == tarea_id
                        ]
                        
                        # Cálculos de costes
                        if not hasattr(tarea, 'Cip'): tarea.Cip = 0.0
                        if not hasattr(tarea, 'Clib'): tarea.Clib = 0.0
                        
                        coste_directo = sum(getattr(r, 'coste_h', 0.0) for r in recursos_asignados) * getattr(self, 'jornada', 8.0)
                        plus_aplicado = plus_ociosidad_unitario if tarea.estado == "IP" else 0.0
                        
                        tarea.Cip += coste_directo
                        tarea.Clib += plus_aplicado
                        tarea.coste = tarea.Cip + tarea.Clib
                        
                        # Avance
                        rendimiento_hoy = sum(getattr(r, 'DPr', 0.0) for r in recursos_asignados)
                        tarea.DPracum = min(tarea.DP, tarea.DPracum + rendimiento_hoy)
                        tarea.realizado = (tarea.DPracum / tarea.DP * 100) if tarea.DP > 0 else 100
    
                    # B. Guardamos en el "congelador" para que el POST use lo mismo
                    self._temp_datos_pre[tarea.tarea_id] = {
                        "DPracum": tarea.DPracum,
                        "realizado": tarea.realizado,
                        "Cip": tarea.Cip if hasattr(tarea, 'Cip') else 0.0,
                        "Clib": tarea.Clib if hasattr(tarea, 'Clib') else 0.0,
                        "coste": tarea.coste if hasattr(tarea, 'coste') else 0.0
                    }
                    v = self._temp_datos_pre[tarea.tarea_id]
                    estado_h = "done" if v["realizado"] >= 100 else tarea.estado
    
                else: # FASE POST
                    # Recuperamos los datos que guardamos en el PRE (Identidad total)
                    v = self._temp_datos_pre.get(tarea.tarea_id, {
                        "DPracum": tarea.DPracum, "realizado": tarea.realizado,
                        "Cip": getattr(tarea, 'Cip', 0.0), "Clib": getattr(tarea, 'Clib', 0.0),
                        "coste": getattr(tarea, 'coste', 0.0)
                    })
                    # En POST el estado sí puede haber cambiado en el objeto (nuevas asignaciones)
                    estado_h = "done" if v["realizado"] >= 100 else tarea.estado
    
                # 4️⃣ FILA HISTÓRICA
                filas.append({
                    "tick": tick,
                    "fase": fase,
                    "proyecto_id": proyecto_id,
                    "tarea_id": tarea.tarea_id,
                    "tarea_SG": getattr(tarea, 'skill_group', 'N/A'), # Evita el KeyError
                    "estado": estado_h,
                    "DPracum": v["DPracum"],
                    "DP": tarea.DP,
                    "Cip": round(v["Cip"], 2),
                    "Clib": round(v["Clib"], 2),
                    "realizado": round(v["realizado"], 2),
                    "coste": round(v["coste"], 2),
                    "budget": getattr(tarea, 'budget', 0.0),
                    "plus_ociosidad_hoy": round(plus_ociosidad_unitario if tarea.estado == "IP" else 0, 2)
                })
    
        # 5️⃣ PERSISTENCIA
        if filas:
            nuevo_df = pd.DataFrame(filas)
            self.hist_tareas = pd.concat([self.hist_tareas, nuevo_df], ignore_index=True)
    def registrar_estado_proyectos(self, tick, fase):
        filas = []
        
        # 1️⃣ ACTUALIZACIÓN DE PRODUCCIÓN ACUMULADA (Fase Pre)
        if fase == "pre" and tick > 0:
            for proyecto in self.proyectos.values():
                if proyecto.estado == "IP":
                    # Sumamos lo producido en el tick anterior
                    proyecto.DPracum += getattr(proyecto, 'DPr', 0.0)
                    proyecto.realizado = (proyecto.DPracum / proyecto.DP * 100) if proyecto.DP > 0 else 0.0
        
        # 2️⃣ BUCLE DE CÁLCULO DE INDICADORES
        for proyecto_id, proyecto in self.proyectos.items():
            # Registramos IP y también los que acaban de terminar para ver la foto final
            if proyecto.estado not in ["IP", "done"]:
                continue

            # Tareas y Recursos
            tareas_ip = [t for t in proyecto.tareas.values() if t.estado == "IP"]
            recursos_ip = [r for r in self.recursos.values() 
                          if r.estado == "IP" and r.proyecto_actual_id == proyecto_id]

            # Rendimiento del proyecto (Suma de rendimientos de sus tareas activas)
            proyecto.rend = sum(t.rend for t in tareas_ip) if tareas_ip else 0
            
            # --- CÁLCULO DE PROGRESO Y CURVA S ---
            # Tiempo en horas desde el inicio
            t_transcurrido_h = (tick - proyecto.tini) * self.jornada
            # Fmed es la velocidad teórica necesaria (DP / leadtime_h)
            proyecto.prog = proyecto.DPracum - (getattr(proyecto, 'Fmed', 0.0) * t_transcurrido_h)
            proyecto.progperc = (proyecto.prog / proyecto.DP * 100) if proyecto.DP > 0 else 0.0

            # --- LÓGICA DE ALARMAS Y PLAZOS (CCPM) ---
            # Tiempo restante en horas hasta el deadline
            tr_h = proyecto.leadtime - t_transcurrido_h
            
            # Esfuerzo crítico (lo que queda por hacer en el tiempo mínimo posible)
            DPleft = max(0, proyecto.DP - proyecto.DPracum)
            crit_tr_h = (1 - (min(proyecto.DPracum, proyecto.DP) / proyecto.DP)) * getattr(proyecto, 'dmin', 1.0) if proyecto.DP > 0 else 0.0
            
            # Velocidades requeridas
            proyecto.Frcrit = DPleft / crit_tr_h if crit_tr_h > 0 else 0.0
            proyecto.Frlead = DPleft / tr_h if tr_h > 0 else (10000.0 if DPleft > 0 else 0.0)
            
            # Ratio de Salud: > 1 significa que necesitas ir más rápido que el plan original
            proyecto.leadratio = proyecto.Frlead / proyecto.Frcrit if proyecto.Frcrit > 0 else 0.0
            proyecto.days2deadline = (proyecto.leadtime / self.jornada) - (tick - proyecto.tini)
            
            # Ratio de Entrega (Eficiencia de cumplimiento)
            proyecto.deliv_ratio=(proyecto.DPracum/proyecto.DP*proyecto.leadtime)/(tick-proyecto.tini)/self.jornada if (tick-proyecto.tini)>0 else 0

            # --- GESTIÓN DE COSTES ACUMULADOS ---
            # Sumamos los costes de todas sus tareas (Cip y Clib)
            proyecto.Cip = sum(getattr(t, 'Cip', 0.0) for t in proyecto.tareas.values())
            proyecto.Clib = sum(getattr(t, 'Clib', 0.0) for t in proyecto.tareas.values())
            proyecto.coste = proyecto.Cip + proyecto.Clib

            # Cambios de estado
            cambio = ""
            if proyecto.Frlead > proyecto.Frcrit and proyecto.estado == "IP":
                proyecto.alarma = "on"
            else:
                proyecto.alarma = "off"

            if proyecto.DPracum >= proyecto.DP > 0 and proyecto.estado == "IP":
                cambio = "done"
                proyecto.tfin = tick
                # Nota: El cambio a "done" físico lo suele hacer la función cerrar_proyectos_terminados

            # 4️⃣ GUARDAR FILA
            filas.append({
                "tick": tick,
                "fase": fase,
                "proyecto_id": proyecto_id,
                "estado": proyecto.estado,
                "aI": len(recursos_ip),
                "DP": proyecto.DP,
                "DPr": getattr(proyecto, 'DPr', 0.0),
                "DPracum": round(proyecto.DPracum, 1),
                "realizado": round(proyecto.realizado, 1),
                "progperc": round(proyecto.progperc, 1),
                "Frlead": round(proyecto.Frlead, 1),
                "Frcrit": round(proyecto.Frcrit, 1),
                "leadratio": round(proyecto.leadratio, 2),
                "days2deadline": round(proyecto.days2deadline, 1),
                "tini":proyecto.tini,
                "tfin":proyecto.tfin,
                "alarma": proyecto.alarma,
                "cambio": cambio,
                "Cip": round(proyecto.Cip, 2),
                "Clib": round(proyecto.Clib, 2),
                "coste": round(proyecto.coste, 2),
                "rend":proyecto.rend,
                "budget": getattr(proyecto, 'budget', 0.0)
            })

        # 5️⃣ AÑADIR AL HISTÓRICO
        if filas:
            self.hist_proyectos = pd.concat([self.hist_proyectos, pd.DataFrame(filas)], ignore_index=True)
        
    
    def registrar_estado_sistema(self, tick, fase):
            # 1️⃣ Identificación de Proyectos Activos
            proyectos_ip = [p for p in self.proyectos.values() if p.estado == "IP"]
            
            # Sincronización del tiempo de inicio (el tick más pequeño de los proyectos activos)
            tinicios = [p.tini for p in proyectos_ip if p.tini is not None]
            self.tini = min(tinicios) if tinicios else tick
    
            # 2️⃣ Agregación de SGs, Tareas y Recursos
            SGs = list(self.skill_groups.values())
            tareas_ip = [t for p in proyectos_ip for t in p.tareas.values() if t.estado == "IP"]
            recursos_ip = [r for r in self.recursos.values() if r.estado == "IP"]
    
            # 3️⃣ Producción y Buffer (Agregados)
            self.DPr = sum(getattr(p, 'DPr', 0.0) for p in proyectos_ip)
            self.DPracum = sum(getattr(p, 'DPracum', 0.0) for p in proyectos_ip)
            self.realizado = (self.DPracum / self.DP * 100) if self.DP > 0 else 0.0
            self.consB = sum(p.consB for p in SGs)
            self.consBacum = sum(getattr(sg, 'consBacum', 0.0) for sg in SGs)
            self.Br = self.B - self.consBacum
            self.Bmod=self.B+self.consBacum
            self.Er=self.DP/(self.DP+self.Bmod)
            self.Bor=self.Bmod*(1-self.Er)
            self.rtr=self.Bor/self.I/(1-self.Er)**2
            self.margen = (self.Br / self.B * 100) if self.B > 0 else 0.0
    
            # --- MÉTRICAS DE COSTE (Cip y Clib) ---
            # El Cip del sistema es la suma de los Cip de todos sus proyectos (Coste Directo)
            self.Cip = sum(getattr(p, 'Cip', 0.0) for p in self.proyectos.values())
            
            # El Clib del sistema es la suma de los Clib de todos sus proyectos (Coste Ociosidad)
            self.Clib = sum(getattr(p, 'Clib', 0.0) for p in self.proyectos.values())
            
            # Coste Total de la inversión hasta el momento
            self.coste = self.Cip + self.Clib
    
            # --- MÉTRICAS DE PROGRESO Y ALARMAS ---
            t_transcurrido = (tick - self.tini)
            self.prog = self.DPracum - (self.DP / self.rtc * t_transcurrido * self.jornada) if self.rtc > 0 else 0.0
            self.progperc = (self.prog / self.DP * 100) if self.DP > 0 else 0.0
            # estados_alarma = [(p.proyecto_id, p.alarma) for p in proyectos_ip]
            # print(f"Tick {tick} - Detalle Alarmas: {estados_alarma}")
            self.proy_alarma = sum(1 for p in proyectos_ip if str(getattr(p, 'alarma', '')).lower() == "on")
    
            # Rendimiento global (Media ponderada por DP)
            sum_dp_tareas = sum(t.DP for t in tareas_ip)
            self.rend = (
                sum(getattr(t, 'rend', 0.0) * t.DP for t in tareas_ip) / sum_dp_tareas
                if sum_dp_tareas > 0 else 0.0
            )
            # # Filtro para no saturar la consola: solo imprime cada 10 ticks en fase 'post'
            # if tick % 10 == 0 and fase == "pre":
            #     print("-" * 60)
            #     print(f"📊 [AUDITORÍA] Tick: {tick} | Fase: {fase}")
            #     print(f"   >>> RTC ACTUAL: {self.rtc}")
            #     print(f"   >>> Proyectos IP: {len(proyectos_ip)}")
            #     print(f"   >>> DP Sistema: {self.DP}")
            #     print("-" * 60)
            # 4️⃣ Registro de la Fila
            fase_bin = 1 if fase == "post" else 0
            fila = {
                "tick": tick,
                "fase": fase,
                "fase_bin":fase_bin,
                "estado": "IP" if proyectos_ip else "done",
                "tini": self.tini,
                "DP": self.DP,
                "DPr":self.DPr,
                "DPracum": math.ceil(self.DPracum),
                "B":self.B,
                "Bmod":self.Bmod,
                "Ec":self.Ec,
                "Er":self.Er,
                "rtc":self.rtc,
                "rtr":self.rtr,
                "Boc":self.Boc,
                "Bor":self.Bor,
                "realizado": round(self.realizado, 1),
                "margen": round(self.margen, 1),
                "rend": round(self.rend, 3),
                "n_proyectos_ip": len(proyectos_ip),
                "aI": len(recursos_ip),
                "proy_alarma": self.proy_alarma,
                "budget": getattr(self, 'budget', 0.0),
                
                # --- LAS CLAVES FINANCIERAS ---
                "Cip": round(self.Cip, 2),   # Inversión en valor añadido
                "Clib": round(self.Clib, 2), # Inversión en capacidad ociosa
                "coste": round(self.coste, 2) # Factura total de Syparos
            }
            # 2️⃣ LÓGICA DE ACTUALIZACIÓN RETROSPECTIVA
            # Si estamos en fase POST, buscamos la fila PRE de este mismo tick para marcar el evento
            if fase == "post" and not self.hist_sistema.empty:
                # Buscamos el índice de la fila que es de este tick y era fase 'pre'
                idx_pre = self.hist_sistema[
                    (self.hist_sistema['tick'] == tick) & 
                    (self.hist_sistema['fase'] == 'pre')
                ].index
                
                if not idx_pre.empty:
                    # Marcamos en la fila PRE que este tick tuvo evento POST
                    self.hist_sistema.at[idx_pre[0], 'fase_bin'] = 1
    
            self.hist_sistema = pd.concat(
                [self.hist_sistema, pd.DataFrame([fila])],
                ignore_index=True
            )
 
    def cerrar_tareas_terminadas(self, tick):
        # 1. Identificar tareas que terminan
        terminadas = []
        for proy in self.proyectos.values():
            if proy.estado != "IP": continue
            for tar in proy.tareas.values():
                if tar.estado == "IP" and tar.DPracum >= tar.DP:
                    terminadas.append(tar)
    
        # 2. Procesar cierres y liberar recursos
        for tar in terminadas:
            tar.estado = "done"
            tar.tick_done = tick
            if tar.recurso_asignado:
                res = self.recursos[tar.recurso_asignado]
                res.estado = "libre"
                res.proyecto_actual_id = None
                res.tarea_actual_id = None
                tar.recurso_asignado = None
    
        # 3. Lógica de Disponibilidad (Sin latencia)
        # Recorremos todos los proyectos para ver quién puede empezar ahora
        for proy in self.proyectos.values():
            cambio = True
            while cambio:
                cambio = False
                for t in proy.tareas.values():
                    # REGLA DE ORO: Si está bloqueada pero sus padres son 'done', pasa a disponible
                    if t.estado == "bloqueada":
                        if all(p.estado == "done" for p in t.precedentes):
                            t.estado = "disponible"
                            t.tick_disp = tick
                            cambio = True # Re-evaluamos el proyecto por si esta libera a otra
        
    def cerrar_proyectos_terminados(self, tick):
            self.proyectos_terminados_tick = []
            evento = 0
            jornada = getattr(self, 'jornada', 8.0)
            
            for proyecto in self.proyectos.values():
                # 🔒 Solo procesamos proyectos que estaban en marcha
                if proyecto.estado != "IP":
                    continue
            
                # ✅ ¿Están todas las tareas terminadas?
                if all(t.estado == "done" for t in proyecto.tareas.values()):
                    
                    # 1️⃣ Marcar tiempos finales
                    proyecto.tfin = tick
                    proyecto.estado = "done"
                    
                    # Tiempo total invertido en horas (desde tini hasta tfin)
                    t_total_h = (proyecto.tfin - proyecto.tini) * jornada
                    
                    # 2️⃣ Métricas de Desempeño Final
                    # deliv_ratio: Eficiencia en el cumplimiento del plazo
                    if t_total_h > 0:
                        # (Progreso Real / Progreso Esperado según leadtime original)
                        proyecto.deliv_ratio = (proyecto.DPracum / proyecto.DP * proyecto.leadtime) / t_total_h
                        # Fr: Frecuencia de entrega real (Producción por hora invertida)
                        proyecto.Fr = proyecto.DPracum / t_total_h
                    else:
                        proyecto.deliv_ratio = 1.0
                        proyecto.Fr = 0.0
    
                    # 3️⃣ Contabilidad Final (Cip + Clib)
                    # Sumamos la foto final de todas sus tareas
                    proyecto.Cip = sum(getattr(t, 'Cip', 0.0) for t in proyecto.tareas.values())
                    proyecto.Clib = sum(getattr(t, 'Clib', 0.0) for t in proyecto.tareas.values())
                    proyecto.coste_total = proyecto.Cip + proyecto.Clib
                    
                    # 4️⃣ Actualización de contadores globales
                    self.proyectos_done += 1
                    self.proyectos_terminados_tick.append(proyecto.proyecto_id)
                    
                    evento = 1
            
            return evento
            
    def plot_sistema_historico(self, variable, title=None):
        """
        Representa en un gráfico tick vs variable del histórico del sistema.
    
        Args:
            sistema: objeto sistema que tenga el DataFrame self.hist_sistema
            variable: str, nombre de la columna a graficar
            title: str opcional, título del gráfico
        """
        # Comprobar que existe la columna
        if variable not in self.hist_sistema.columns:
            raise ValueError(f"La columna '{variable}' no existe en hist_sistema")
    
        # Extraer datos
        df = self.hist_sistema
        ticks = df['tick']
        valores = df[variable]
    
        # Graficar
        plt.figure(figsize=(10,5))
        plt.plot(ticks, valores, marker='o', linestyle='-', color='blue')
        plt.xlabel("Tick")
        plt.ylabel(variable)
        plt.title(title if title else f"{variable} vs Tick")
        plt.grid(True)
        plt.show()
        #sistema.plot_sistema_historico('consBacum')
        
    def plot_variable_proyectos(self, variable, title=None):
        """
        Representa una variable para todos los proyectos del sistema.
    
        Args:
            variable: str, nombre de la columna en hist_proyectos
            title: título opcional del gráfico
        """
        import matplotlib.pyplot as plt
    
        df = self.hist_proyectos
    
        if variable not in df.columns:
            raise ValueError(f"La columna '{variable}' no existe en hist_proyectos")
    
        plt.figure(figsize=(12,6))
    
        for proyecto_id in df['proyecto_id'].unique():
            df_p = df[df['proyecto_id'] == proyecto_id]
    
            plt.plot(
                df_p['tick'],
                df_p[variable],
                marker='o',
                linestyle='-',
                label=f"Proyecto {proyecto_id}"
            )
    
        plt.xlabel("Tick")
        plt.ylabel(variable)
        plt.title(title if title else f"{variable} por proyecto")
        plt.legend()
        plt.grid(True)
        plt.show()
        #sistema.plot_variable_proyectos(variable='consBacum')
        #listado valores proyectos
        #[(p.proyecto_id, p.deliv_ratio) for p in sistema.proyectos.values()]
        #np.mean([p.deliv_ratio for p in sistema.proyectos.values()])
        
    
    def plot_proyectoid_variable(self, proyecto_id, variable):
    
        df = self.hist_proyectos
    
        # filtrar proyecto
        df_p = df[df["proyecto_id"] == proyecto_id]
    
        # graficar
        plt.plot(df_p["tick"], df_p[variable])
        plt.xlabel("Tick")
        plt.ylabel(variable)
        plt.title(f"Proyecto {proyecto_id} — {variable}")
        plt.show()
        #sistema.plot_proyectoid_variable(1,"leadratio")
 
 
    def plot_sg_historico(sistema, variable, sg_ids=None, title=None):
        df = sistema.hist_skill_groups
    
        if sg_ids is None:
            sg_ids = df["sg_id"].unique()
    
        for sg_id in sg_ids:
            df_sg = df[df["sg_id"] == sg_id]
            plt.plot(df_sg["tick"], df_sg[variable], label=f"SG {sg_id}")
    
        plt.xlabel("Tick")
        plt.ylabel(variable)
        if title:
            plt.title(title)
        plt.legend()
        plt.show()
        #sistema.plot_sg_historico('aI', sg_ids=['SG_1', 'SG_2'])
        
    def imprimir_estado_tick(self, tick):
        
        print(f"\n--- portflio en tick {tick} ---")
    
        df_tick = self.hist_sistema[self.hist_sistema["tick"] == tick]
 
        print(df_tick)    
        
        print(f"\n--- proyectos en tick {tick} ---")
    
        df_tick = self.hist_proyectos[self.hist_proyectos["tick"] == tick]
 
        print(df_tick)  
        
 
 
        
         
    
        print(f"\nTareas en tick {tick}")
        print("-" * 40)
    
        estados = ["bloqueada", "disponible", "IP", "done"]
    
        for estado in estados:
    
            print(f"\n--- {estado.upper()} ---")
    
            for proyecto in self.proyectos.values():
                for tarea in proyecto.tareas.values():
    
                    en_estado = False
    
                    if estado == "bloqueada":
                        en_estado = (
                            tarea.tick_bloq is not None and tarea.tick_bloq <= tick and
                            (tarea.tick_disp is None or tarea.tick_disp > tick)
                        )
    
                    elif estado == "disponible":
                        en_estado = (
                            tarea.tick_disp is not None and tarea.tick_disp <= tick and
                            (tarea.tick_IP is None or tarea.tick_IP > tick)
                        )
    
                    elif estado == "IP":
                        en_estado = (
                            tarea.tick_IP is not None and tarea.tick_IP <= tick and
                            (tarea.tick_done is None or tarea.tick_done > tick)
                        )
    
                    elif estado == "done":
                        en_estado = (
                            tarea.tick_done is not None and tarea.tick_done <= tick
                        )
    
                    if en_estado:
                        print(
                            f"Proyecto {proyecto.proyecto_id} | "
                            f"Tarea {tarea.tarea_id} | "
                            f"SG {tarea.skill_group}"
                        )
 
        print(f"\n--- SGs en tick {tick} ---")
    
        df_tick = self.hist_skill_groups[self.hist_skill_groups["tick"] == tick]
 
        print(df_tick)  
        
        
        print(f"\n--- RECURSOS en tick {tick} ---")
    
        df_tick = self.hist_recursos[self.hist_recursos["tick"] == tick]
 
        print(df_tick)




        # """
        # ==========================
        # ENTRADA DE DATOS
        # ==========================
        # """
        # I=10
        # versatilidad_ini=0.5
        # nSG=4
        # ratio_carga=2
        # DPminproy=500;DPmaxproy=2500
        # pesomintar=0.1;pesomaxtar=0.25
        # min_skill=1; max_skill=3
        # nproymax=25; nproy_IP=I*ratio_carga
        # Einicial=0.75
        # metodo="sg"


    
def estructura_recursos(I, nSG, v_ini, c_base, c_top, niveles_pericia):
    """
    Genera un contenedor de CAPACIDAD independiente (Recursos + Skill Groups).
    No depende de la clase Sistema para su construcción.
    """
    
    versatilidad_ini = v_ini
    c_base=25;c_top=50; niveles_pericia=3
    # 1. Definimos un contenedor interno limpio (o una Clase si prefieres)
    class Capacidad:
        def __init__(self):
            self.recursos = {}      # Objetos Recurso
            self.skill_groups = {}  # Objetos SG
            self.matrix_df = None   # DataFrame para visualización
            self.sg_names = []
            self.I = I
            self.nSG = nSG
            self.versatilidad_ini=versatilidad_ini

    cap = Capacidad()
    cap.sg_names = [f"SG_{i+1}" for i in range(nSG)]
    resource_names = [f"R_{i+1}" for i in range(I)]

    # --- 2. Costes de los Skill Groups ---
    rango_coste = c_top - c_base
    valor_medio_pericia = (1 + niveles_pericia) / 2
    multiplicador_pericia_sistema = 1 + (valor_medio_pericia * 0.10)
    
    for idx in range(nSG):
        nombre_id = cap.sg_names[idx]
        factor_destreza_sg = 1 - (idx / (nSG - 1)) if nSG > 1 else 1.0
        coste_base_sg = (c_base + (rango_coste * factor_destreza_sg)) * multiplicador_pericia_sistema
        
        # Creamos el objeto SG y lo guardamos en nuestro contenedor
        sg_obj = SG(id_sg=nombre_id, recursos=[])
        sg_obj.coste_h = round(float(coste_base_sg), 2)
        sg_obj.I = 0 
        cap.skill_groups[nombre_id] = sg_obj

   # --- 3. Skill Matrix (MODIFICADO PARA GARANTIZAR COBERTURA) ---
    skill_matrix = np.zeros((I, nSG), dtype=int)
    
    # 1º: Aseguramos que CADA SG tenga al menos un recurso (los primeros nSG recursos)
    for j in range(nSG):
        if j < I: # Por si acaso tienes más SGs que Recursos
            skill_matrix[j, j] = np.random.randint(1, niveles_pericia + 1)
    
    # 2º: El resto de recursos (del nSG en adelante) se asignan al azar como antes
    for i in range(nSG, I):
        sg_idx = np.random.randint(nSG)
        skill_matrix[i, sg_idx] = np.random.randint(1, niveles_pericia + 1)
    
    # 3º: Rellenamos la versatilidad restante
    objetivo_activos = int(versatilidad_ini * I * nSG)
    faltan = objetivo_activos - np.count_nonzero(skill_matrix)
    
    if faltan > 0:
        ceros = np.argwhere(skill_matrix == 0)
        np.random.shuffle(ceros)
        for i, sg_idx in ceros[:faltan]:
            skill_matrix[i, sg_idx] = np.random.randint(1, niveles_pericia + 1)
    
    # Guardamos la matriz para visualización
    cap.matrix_df = pd.DataFrame(skill_matrix, index=resource_names, columns=cap.sg_names)

    # --- 4. Creación de Objetos Recurso ---
    for i in range(I):
        res_name = resource_names[i]
        habilidades = skill_matrix[i, :]
        indices_activas = np.where(habilidades > 0)[0]
        
        skills_dict = {cap.sg_names[j]: int(skill_matrix[i, j]) for j in indices_activas}
        
        if len(indices_activas) > 0:
            idx_top = np.min(indices_activas)
            nombre_sg_principal = cap.sg_names[idx_top]
            coste_base_recurso = cap.skill_groups[nombre_sg_principal].coste_h
            plus_v = 1 + (((len(indices_activas) - 1) / (nSG - 1)) * 0.30) if nSG > 1 else 1.0
            coste_final_recurso = round(coste_base_recurso * plus_v, 2)
            
            # Actualizamos el SG correspondiente
            cap.skill_groups[nombre_sg_principal].recursos.append(res_name)
            cap.skill_groups[nombre_sg_principal].I += 1
        else:
            coste_final_recurso = round(c_base * multiplicador_pericia_sistema, 2)
            nombre_sg_principal = None

        # CREACIÓN DEL OBJETO (Corregido: no usamos diccionarios intermedios inexistentes)
        r_obj = Recurso(id_recurso=res_name, skill_dict=skills_dict)
        r_obj.coste_h = coste_final_recurso
        r_obj.sg_actual = nombre_sg_principal
        
        cap.recursos[res_name] = r_obj
        capacidad=cap

    return capacidad  # Ahora devuelves un objeto puro de CAPACIDAD
 
# En Syparos001.py (Fuera de la clase)
def carga_sistema(sistema, capacidad, proyectos_crudos, ratio_carga, metodo,Einicial):
    """
    Toma los recursos y los proyectos y los ensambla en el objeto sistema.
    """
    # 1. ENSAMBLAJE: Pasamos los datos de capacidad al chasis del sistema
    sistema.recursos = capacidad.recursos
    sistema.skill_groups = capacidad.skill_groups
    sistema.matrix_df = capacidad.matrix_df
    sistema.I = capacidad.I
    sistema.nSG = capacidad.nSG
    sistema.Einicial=Einicial
    
    # Guardamos los proyectos crudos en el sistema
    sistema.proyectos = proyectos_crudos
    sistema.ratio_carga = ratio_carga
    sistema.metodo = metodo

    # Calculamos DP total inicial
    sistema.DP = sum(p.DP for p in sistema.proyectos.values()) if sistema.proyectos else 0
       
    # --- 1️⃣ RESET DE ESTADOS DE RECURSOS ---
    for r in sistema.recursos.values():
        r.estado = "libre"
        r.proyecto_actual_id = None
        r.tarea_actual_id = None

    # --- 2️⃣ CARGA INICIAL (WIP Inicial) ---
    n_iniciales = int(sistema.I * sistema.ratio_carga)
    
    # Ordenamos IDs para activar los primeros (ej: Proyecto_0, Proyecto_1...)
    ids_proyectos = sorted(list(sistema.proyectos.keys()), 
                          key=lambda x: int(x.split('_')[1]) if '_' in x else 0)
    
    for i, p_id in enumerate(ids_proyectos):
        proyecto = sistema.proyectos[p_id]
        if i < n_iniciales:
            proyecto.estado = "IP" # In Progress
            proyecto.tini = sistema.tick
            # Ponemos sus tareas iniciales como disponibles
            for t in proyecto.tareas.values():
                if not t.precedentes:
                    t.estado = "disponible"
        else:
            proyecto.estado = "bloqueado" # Esperando en la cola

    sistema.contador_id = n_iniciales + 1

    # --- 3️⃣ ARRANQUE DEL MOTOR ---
    # Nota: Si estas funciones también están fuera de la clase, 
    # llámalas como Syparos001.nombre_funcion(sistema)
    
    if hasattr(sistema, 'leadtimes_iniciales'): 
        sistema.leadtimes_iniciales() 
    
    if hasattr(sistema, 'update_sistema'): 
        sistema.update_sistema()

    # Llamada a la asignación inicial
    # Asegúrate de que asignar_tareas acepte el objeto sistema
    sistema.asignar_tareas(metodo=sistema.metodo)
    
    return sistema # <--- CRÍTICO para Streamlit



import random
import networkx as nx

def generar_proyectos(nproymax, nSG, DPminproy, DPmaxproy, pesomintar, pesomaxtar):
    proyectos_dic = {}
    sg_names = [f"SG_{i+1}" for i in range(int(nSG))]
    next_tarea_id = 1
    
    for i in range(1, nproymax + 1):
        p_id = f"P_{i}"
        proyecto = Proyecto(proyecto_id=p_id, sistema=None)
        
        # --- PASO 1: CREAR (Nacen bloqueadas por el __init__) ---
        h_objetivo = random.uniform(DPminproy, DPmaxproy)
        peso_proyecto = random.uniform(pesomintar, pesomaxtar)
        n_tareas = max(1, int(1 / peso_proyecto))
        
        # Reparto proporcional del DP
        pesos_relativos = [random.uniform(0.5, 1.5) for _ in range(n_tareas)]
        suma_pesos = sum(pesos_relativos)
        
        tareas_del_proyecto = []
        dp_acumulado = 0
        
        for j in range(n_tareas):
            if j == n_tareas - 1:
                dp_tarea = int(h_objetivo - dp_acumulado)
            else:
                proporcion = pesos_relativos[j] / suma_pesos
                dp_tarea = int(proporcion * h_objetivo)
                dp_acumulado += dp_tarea
            
            dp_tarea = max(1, dp_tarea) # Evitamos tareas de 0 horas
            
            # Creamos el objeto (Nace "bloqueada")
            nueva_tarea = Tarea(
                tarea_id=next_tarea_id, 
                proyecto_id=p_id, 
                DP=dp_tarea, 
                skill_group=random.choice(sg_names)
            )
            nueva_tarea.setup = random.uniform(0.05, 0.15)
            
            tareas_del_proyecto.append(nueva_tarea)
            next_tarea_id += 1

        # --- PASO 2: ASIGNAR PRECEDENTES ---
        for idx, t_actual in enumerate(tareas_del_proyecto):
            if idx > 0: 
                posibles = tareas_del_proyecto[:idx]
                # 80% de probabilidad de tener dependencia
                if random.random() < 0.8: 
                    n_pre = random.randint(1, min(2, len(posibles)))
                    t_actual.precedentes = random.sample(posibles, n_pre)

        # --- PASO 3: CAMBIAR ESTADO (Evaluación post-estructura) ---
        for t_eval in tareas_del_proyecto:
            if not t_eval.precedentes:
                t_eval.estado = "disponible"
            else:
                t_eval.estado = "bloqueada"
            
            # Registro oficial en el objeto proyecto
            proyecto.agregar_tarea(t_eval)

        # --- PASO 4: CÁLCULOS FINALES ---
        G = nx.DiGraph()
        for t_graph in tareas_del_proyecto:
            if not t_graph.precedentes:
                G.add_edge("start", t_graph, weight=t_graph.DP)
            else:
                for pre in t_graph.precedentes:
                    G.add_edge(pre, t_graph, weight=t_graph.DP)
        
        path_objs = nx.dag_longest_path(G, weight="weight")
        proyecto.camino_critico = [t for t in path_objs if t != "start"]
        proyecto.dmin = nx.dag_longest_path_length(G, weight="weight")
        proyecto.DP = sum(t.DP for t in tareas_del_proyecto)
        
        proyectos_dic[p_id] = proyecto
        
    return proyectos_dic


def ejecutar_modelo(sistema, status_placeholder=None): 
    """
    TU VERSIÓN ORIGINAL RESTAURADA (Con monitor y registros completos)
    """
    # 0. Sincronizamos Einicial por si cambió en el slider
    # sistema.Einicial ya debe venir actualizado desde la app
    
    # 1. REGISTRO INICIAL (TICK 0)
    sistema.registrar_estado_recursos(sistema.tick, fase="pre")
    sistema.registrar_estado_tareas(sistema.tick, fase="pre")
    sistema.registrar_estado_SGs(sistema.tick, fase="pre")
    sistema.registrar_estado_proyectos(sistema.tick, fase="pre")
    sistema.registrar_estado_sistema(sistema.tick, fase="pre")
    
    # 2. CONFIGURACIÓN DE INICIO
    sistema.tick = 1
    evento = 0
    contador_id = sistema.contador_id if sistema.contador_id else 1
    MAX_TICKS = sistema.max_ticks_val 
    
    # Monitorización inicial
    proyectos_ya_activos = [pid for pid, p in sistema.proyectos.items() if p.estado == "IP"]
    ultimo_proyecto_activado = max(proyectos_ya_activos) if proyectos_ya_activos else "Ninguno"

    # 3. BUCLE PRINCIPAL
    while any(p.estado != "done" for p in sistema.proyectos.values()) and sistema.tick < MAX_TICKS:
        
        # A. CÁLCULO DE PRODUCCIÓN
        sistema.calcular_rendimiento_global(sistema.tick)
        
        # B. REGISTRO Y SUMA DE TRABAJO (Tus registros completos)
        sistema.registrar_estado_recursos(sistema.tick, fase="pre")
        sistema.registrar_estado_tareas(sistema.tick, fase="pre")
        sistema.registrar_estado_SGs(sistema.tick, fase="pre")
        sistema.registrar_estado_proyectos(sistema.tick, fase="pre")
        sistema.registrar_estado_sistema(sistema.tick, fase="pre")
        
        # C. CIERRE DE TAREAS Y PROYECTOS
        eventarea = sistema.cerrar_tareas_terminadas(sistema.tick)
        eventproy = sistema.cerrar_proyectos_terminados(sistema.tick)
        
       # --- D. ACTIVACIÓN DE NUEVOS PROYECTOS (DEBUG MODE) ---
        proyectos_ip = [p for p in sistema.proyectos.values() if p.estado == "IP"]
        limite_wip = sistema.I * sistema.ratio_carga
        N_PROY = len(sistema.proyectos)

        # 1. ¿Hay proyectos pendientes en la cola?
        if contador_id <= N_PROY:
            
            # 2. ¿Hay hueco físico en el WIP?
            hueco_disponible = len(proyectos_ip) < limite_wip
            
            
            if hueco_disponible:
                p_id_str = f"P_{contador_id}"
                
                # 3. ¿El ID generado existe realmente?
                if p_id_str in sistema.proyectos:
                    
                    
                    sistema.proyectos[p_id_str].estado = "IP"
                    sistema.proyectos[p_id_str].tini = sistema.tick
                    ultimo_proyecto_activado = p_id_str 
                    
                    sistema.update_sistema()
                    
                    # AQUÍ ES DONDE DEBERÍA SALIR TU OTRO PRINT
                    sistema.leadtime_nuevo(proyecto_id=p_id_str) 
                    
                    contador_id += 1
                    sistema.contador_id = contador_id
                    evento = 1
                else:
                    print(f"⚠️ ERROR: El ID {p_id_str} no existe en sistema.proyectos")
        # E. ACTUALIZACIÓN Y RE-ASIGNACIÓN
        sistema.update_sistema()
        sistema.asignar_tareas(metodo=sistema.metodo)
        
        # F. REGISTRO POST
        if eventarea == 1 or eventproy == 1 or evento == 1:
            sistema.registrar_estado_recursos(sistema.tick, fase="post")
            sistema.registrar_estado_tareas(sistema.tick, fase="post")
            sistema.registrar_estado_SGs(sistema.tick, fase="post")
            sistema.registrar_estado_proyectos(sistema.tick, fase="post")
            sistema.registrar_estado_sistema(sistema.tick, fase="post")
        
        # G. MONITOR PARA STREAMLIT (Tu HTML original)
        if status_placeholder is not None and sistema.tick % 5 == 0:
            status_placeholder.markdown(f"""
            <div style="padding:10px; border-left: 5px solid #ff4b4b; background-color: #f0f2f6;">
                <strong>⏱️ Cronómetro:</strong> Tick <code>{sistema.tick}</code><br>
                <strong>🚀 Proyecto más reciente:</strong> <code>ID {ultimo_proyecto_activado}</code><br>
                <strong>📊 Proyectos en curso:</strong> <code>{len(proyectos_ip)}</code>
            </div>
            """, unsafe_allow_html=True)

        # H. AVANCE DE TIEMPO
        sistema.tick += 1
        evento = 0

    # 4. FINALIZACIÓN
    sistema.contador_id = contador_id
    return sistema

    #return sistema # Opcional, ya que se modifica por referencia
    # """
    # ==========================
    # GUARDAR EN EXCEL
    # ==========================
    # """
    
    # params = {
    #     "I": I,
    #     "nSG": nSG,
    #     "versatilidad": sistema.versatilidad,
    #     "ratio_carga": ratio_carga,
    #     "DPminproy":DPminproy,
    #     "DPmaxproy":DPmaxproy,
    #     "pesomintar":pesomintar,
    #     "pesomaxtar":pesomaxtar,
    # }
    # df_params = pd.DataFrame(list(params.items()), columns=["Parametro", "Valor"])
    # with pd.ExcelWriter("historicos.xlsx") as writer:
    #     df_params.to_excel(writer, sheet_name="Parametros", index=False)
    #     sistema.hist_sistema.to_excel(writer, sheet_name="sistema", index=False)
    #     sistema.hist_proyectos.to_excel(writer, sheet_name="Proyectos", index=False)
    #     sistema.hist_skill_groups.to_excel(writer, sheet_name="SGs", index=False)
    #     sistema.hist_recursos.to_excel(writer, sheet_name="Recursos", index=False)
        
    # #for proyecto in sistema.proyectos.values(): proyecto.estado = "Disponible"

##script de prueba

# sis=Sistema()
# capacidad = sis.estructura_recursos(25,50,3)
# sis.generar_proyectos()
# sis.estructura_sistema(capacidad)
# sistema=sis



