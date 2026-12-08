import queue
import threading
import tkinter as tk
from datetime import time
from tkinter import filedialog, messagebox, ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from typing import Any

from algorithm.core import ejecutar_algoritmo_genetico
from model.algoritmo import PesosPenalizacion
from model.entradas import Entrada, Equipo, TamanoSala
from model.salidas import Agenda, MetricasGen, ReporteSalida, Reunion
from parser.parseo import (
    cargar_entrada_desde_json,
    dict_a_entrada,
    entrada_a_dict,
    guardar_entrada_en_json,
)
from validation.validadores import ErrorValidacion
from optisala_ag.graphs import make_graph

# Animación
RETARDO_BASE_MS = 350  # a velocidad 1x
VELOCIDADES = {"0.25x": 0.25, "0.5x": 0.5, "1x": 1.0, "2x": 2.0, "4x": 4.0}

# Calendario de salas
PX_POR_MIN = 1.1       # alto en píxeles por minuto
ANCHO_EJE = 56         # ancho de la columna con las horas
ALTO_ENCABEZADO = 38
MARGEN_V = 12
ALTO_LINEA = 13        # alto de una línea de texto (fuente de 8 pt)
PAD_EVENTO = 4

COLOR_ENCABEZADO = "#1b4965"
COLOR_OK = "#d8f3dc"     # 100 % de requisitos
COLOR_AVISO = "#fff3bf"  # >= 75 %
COLOR_MAL = "#ffd6d6"    # < 75 %


def _minutos(hora: time) -> int:
    return hora.hour * 60 + hora.minute


def _recortar(texto: str, max_chars: int) -> str:
    return texto if len(texto) <= max_chars else texto[: max_chars - 1] + "…"


def _entero_opcional(texto: str, nombre: str, minimo: int | None = None) -> int | None:
    """Convierte texto a int; devuelve None si está vacío."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        valor = int(texto)
    except ValueError:
        raise ValueError(f"'{nombre}' debe ser un número entero.") from None
    if minimo is not None and valor < minimo:
        raise ValueError(f"'{nombre}' debe ser al menos {minimo}.")
    return valor


def _asignar_carriles(reuniones: list[Reunion]) -> list[tuple[Reunion, int, int]]:
    """Reparte reuniones de una misma sala en carriles para dibujar traslapes.

    Devuelve ``(reunion, carril, total_carriles_del_grupo)``. Un grupo con más de
    un carril contiene reuniones que se traslapan en la misma sala.
    """
    ordenadas = sorted(
        reuniones,
        key=lambda r: (_minutos(r["hora_inicio"]), _minutos(r["hora_fin"])),
    )
    resultado: list[tuple[Reunion, int, int]] = []
    grupo: list[tuple[Reunion, int]] = []
    carriles: list[int] = []  # minuto de fin de la última reunión de cada carril
    fin_grupo = 0

    for r in ordenadas:
        ini, fin = _minutos(r["hora_inicio"]), _minutos(r["hora_fin"])

        if grupo and ini >= fin_grupo:  # no toca al grupo anterior: se cierra
            resultado += [(g, c, len(carriles)) for g, c in grupo]
            grupo, carriles = [], []

        for c, fin_c in enumerate(carriles):
            if ini >= fin_c:
                carriles[c] = fin
                carril = c
                break
        else:
            carriles.append(fin)
            carril = len(carriles) - 1

        grupo.append((r, carril))
        fin_grupo = fin if len(grupo) == 1 else max(fin_grupo, fin)

    resultado += [(g, c, len(carriles)) for g, c in grupo]
    return resultado


class OptiSalaApp(tk.Tk):
    """Interfaz gráfica principal para configurar y visualizar horarios en OptiSala."""

    def __init__(self) -> None:
        super().__init__()
        self.title("OptiSala - Optimizador de Horarios con Algoritmo Genético")
        self.geometry("1180x760")
        self.minsize(980, 650)

        self.salas_data: list[dict[str, Any]] = []
        self.equipo_comp_data: list[dict[str, Any]] = []
        self.solicitudes_data: list[dict[str, Any]] = []
        self.reporte: ReporteSalida = []
        self._animando = False

        # La vista de resultados dibuja con la entrada que produjo el reporte,
        # no con lo que haya en los formularios (que el usuario puede editar).
        self._entrada_pendiente: Entrada | None = None
        self._entrada_ult: Entrada | None = None
        self._cola: queue.Queue[tuple[str, Any]] = queue.Queue()

        self._configurar_estilos()
        self._construir_barra_superior()
        self._construir_cuaderno_principal()
        self._cargar_datos_ejemplo()


    def _actualizar_estado_paciencia(self) -> None:
        estado = tk.NORMAL if self.var_parada_temprana.get() else tk.DISABLED
        self.ent_paciencia.configure(state=estado)

    def _recolectar_opciones_ejecucion(self) -> dict[str, Any]:
        tam_torneo = _entero_opcional(self.var_tam_torneo.get(), "Tamaño de torneo", minimo=1)
        if tam_torneo is None:
            raise ValueError("'Tamaño de torneo' es obligatorio.")

        parada = self.var_parada_temprana.get()
        paciencia = (
            _entero_opcional(self.var_paciencia.get(), "Paciencia", minimo=1)
            if parada
            else None
        )
        semilla = _entero_opcional(self.var_semilla.get(), "Semilla")

        return {
            "tam_torneo": tam_torneo,
            "parada_temprana": parada,
            "paciencia": paciencia,
            "semilla": semilla,
        }

    # ------------------------------------------------------------------
    # Configuración visual
    # ------------------------------------------------------------------
    def _configurar_estilos(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("Header.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("KPI.TLabel", font=("Segoe UI", 12, "bold"), foreground="#1b4965")
        style.configure("KPITitle.TLabel", font=("Segoe UI", 9), foreground="#555555")
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _construir_barra_superior(self) -> None:
        barra = ttk.Frame(self, padding=(12, 8))
        barra.pack(fill=tk.X)

        ttk.Button(
            barra, text="Cargar JSON...", command=self._accion_cargar_json
        ).pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(
            barra, text="Guardar JSON...", command=self._accion_guardar_json
        ).pack(side=tk.LEFT, padx=6)

        ttk.Button(
            barra, text="Cargar Ejemplo", command=self._cargar_datos_ejemplo
        ).pack(side=tk.LEFT, padx=6)

        self.var_estado = tk.StringVar(value="Listo para configurar o ejecutar.")
        ttk.Label(barra, textvariable=self.var_estado, foreground="#333333").pack(
            side=tk.RIGHT, padx=16
        )

    def _construir_cuaderno_principal(self) -> None:
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.tab_config = ttk.Frame(self.notebook, padding=8)
        self.tab_resultados = ttk.Frame(self.notebook, padding=8)
        self.tab_graficas = ttk.Frame(self.notebook, padding=8)

        self.notebook.add(self.tab_config, text="  1. Configuración de Entrada  ")
        self.notebook.add(self.tab_resultados, text="  2. Resultados y Horarios  ")
        self.notebook.add(self.tab_graficas, text="  3. Gráficas  ")

        self._construir_tab_configuracion()
        self._construir_tab_resultados()
        self._construir_tab_graficas()

    # ------------------------------------------------------------------
    # Pestaña 1: Configuración (Entrada + Parámetros AG + Pesos)
    # ------------------------------------------------------------------
    def _construir_tab_configuracion(self) -> None:
        frm_accion = ttk.Frame(self.tab_config, padding=(0, 8, 0, 0))
        frm_accion.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(frm_accion, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=(0, 8))

        self.btn_ejecutar = ttk.Button(
            frm_accion,
            text="▶  Ejecutar Algoritmo Genético",
            style="Primary.TButton",
            command=self._accion_ejecutar_ag,
        )
        self.btn_ejecutar.pack(side=tk.RIGHT, ipadx=14, ipady=4)

        sub_nb = ttk.Notebook(self.tab_config)
        sub_nb.pack(fill=tk.BOTH, expand=True)

        tab_general = ttk.Frame(sub_nb, padding=12)
        tab_salas = ttk.Frame(sub_nb, padding=12)
        tab_equipo = ttk.Frame(sub_nb, padding=12)
        tab_eventos = ttk.Frame(sub_nb, padding=12)

        sub_nb.add(tab_general, text="General y Parámetros AG")
        sub_nb.add(tab_salas, text="Catálogo de Salas")
        sub_nb.add(tab_equipo, text="Equipo Compartido")
        sub_nb.add(tab_eventos, text="Solicitudes de Eventos")

        self._construir_subtab_general(tab_general)
        self._construir_subtab_salas(tab_salas)
        self._construir_subtab_equipo(tab_equipo)
        self._construir_subtab_eventos(tab_eventos)

    def _construir_subtab_general(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)
        parent.columnconfigure(1, weight=1)
        parent.columnconfigure(2, weight=1)

        # Columna 1: Horario del espacio
        frm_horario = ttk.LabelFrame(parent, text="Horario y Bloques", padding=12)
        frm_horario.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.vars_general: dict[str, tk.StringVar] = {
            "hora_inicio": tk.StringVar(value="08:00"),
            "hora_fin": tk.StringVar(value="18:00"),
            "duracion_bloque": tk.StringVar(value="30"),
            "t_reunion": tk.StringVar(value="15"),
        }
        campos_horario = [
            ("Hora inicio (HH:MM):", "hora_inicio"),
            ("Hora fin (HH:MM):", "hora_fin"),
            ("Duración bloque (min):", "duracion_bloque"),
            ("Tiempo transición (min):", "t_reunion"),
        ]
        for idx, (etiqueta, clave) in enumerate(campos_horario):
            ttk.Label(frm_horario, text=etiqueta).grid(row=idx, column=0, sticky="w", pady=5)
            ttk.Entry(frm_horario, textvariable=self.vars_general[clave], width=16).grid(
                row=idx, column=1, sticky="e", padx=(8, 0), pady=5
            )

        # Columna 2: Parámetros del Algoritmo Genético
        frm_ag = ttk.LabelFrame(parent, text="Parámetros del Algoritmo Genético", padding=12)
        frm_ag.grid(row=0, column=1, sticky="nsew", padx=8)

        self.vars_ag: dict[str, tk.StringVar] = {
            "population_size": tk.StringVar(value="80"),
            "max_gens": tk.StringVar(value="150"),
            "cross_chance": tk.StringVar(value="0.85"),
            "mut_chance": tk.StringVar(value="0.15"),
            "elite_size": tk.StringVar(value="4"),
            "guardar_n": tk.StringVar(value="3"),
        }
        campos_ag = [
            ("Tamaño población:", "population_size"),
            ("Generaciones máximas:", "max_gens"),
            ("Prob. cruce (0.0 - 1.0):", "cross_chance"),
            ("Prob. mutación (0.0 - 1.0):", "mut_chance"),
            ("Tamaño élite:", "elite_size"),
            ("Agendas a guardar (guardar_n):", "guardar_n"),
        ]
        for idx, (etiqueta, clave) in enumerate(campos_ag):
            ttk.Label(frm_ag, text=etiqueta).grid(row=idx, column=0, sticky="w", pady=5)
            ttk.Entry(frm_ag, textvariable=self.vars_ag[clave], width=16).grid(
                row=idx, column=1, sticky="e", padx=(8, 0), pady=5
            )

        # Columna 3: Pesos de penalización
        frm_pesos = ttk.LabelFrame(parent, text="Pesos de Penalización", padding=12)
        frm_pesos.grid(row=0, column=2, sticky="nsew", padx=(8, 0))

        self.vars_pesos: dict[str, tk.StringVar] = {
            "traslape_sala": tk.StringVar(value="100.0"),
            "traslape_equipo": tk.StringVar(value="90.0"),
            "sobrecupo": tk.StringVar(value="80.0"),
            "fuera_de_horario": tk.StringVar(value="80.0"),
            "incumplimiento_transicion": tk.StringVar(value="60.0"),
            "equipo_faltante": tk.StringVar(value="50.0"),
            "desperdicio_capacidad": tk.StringVar(value="1.0"),
            "tamano_preferido": tk.StringVar(value="10.0"),
        }
        campos_pesos = [
            ("Traslape sala:", "traslape_sala"),
            ("Traslape equipo:", "traslape_equipo"),
            ("Sobrecupo:", "sobrecupo"),
            ("Fuera de horario:", "fuera_de_horario"),
            ("Incumpl. transición:", "incumplimiento_transicion"),
            ("Equipo faltante:", "equipo_faltante"),
            ("Desperdicio capacidad:", "desperdicio_capacidad"),
            ("Tamaño preferido:", "tamano_preferido"),
        ]
        for idx, (etiqueta, clave) in enumerate(campos_pesos):
            ttk.Label(frm_pesos, text=etiqueta).grid(row=idx, column=0, sticky="w", pady=4)
            ttk.Entry(frm_pesos, textvariable=self.vars_pesos[clave], width=14).grid(
                row=idx, column=1, sticky="e", padx=(8, 0), pady=4
            )

        # Fila 2: opciones de ejecución (antes hardcodeadas en la llamada al AG)
        frm_ejec = ttk.LabelFrame(parent, text="Opciones de Ejecución", padding=12)
        frm_ejec.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(12, 0))

        self.var_tam_torneo = tk.StringVar(value="3")
        self.var_parada_temprana = tk.BooleanVar(value=True)
        self.var_paciencia = tk.StringVar(value="50")
        self.var_semilla = tk.StringVar(value="")

        ttk.Label(frm_ejec, text="Tamaño de torneo:").grid(row=0, column=0, sticky="w")
        ttk.Entry(frm_ejec, textvariable=self.var_tam_torneo, width=8).grid(
            row=0, column=1, sticky="w", padx=(6, 24)
        )

        ttk.Checkbutton(
            frm_ejec,
            text="Parada temprana",
            variable=self.var_parada_temprana,
            command=self._actualizar_estado_paciencia,
        ).grid(row=0, column=2, sticky="w", padx=(0, 24))

        ttk.Label(frm_ejec, text="Paciencia (gens. sin mejora):").grid(
            row=0, column=3, sticky="w"
        )
        self.ent_paciencia = ttk.Entry(frm_ejec, textvariable=self.var_paciencia, width=8)
        self.ent_paciencia.grid(row=0, column=4, sticky="w", padx=(6, 24))

        ttk.Label(frm_ejec, text="Semilla (vacío = aleatoria):").grid(
            row=0, column=5, sticky="w"
        )
        ttk.Entry(frm_ejec, textvariable=self.var_semilla, width=10).grid(
            row=0, column=6, sticky="w", padx=(6, 0)
        )

        ttk.Label(
            frm_ejec,
            text=(
                "Parada temprana: detiene la evolución al alcanzar la cota teórica de fitness "
                "o tras N generaciones sin mejorar. Si la paciencia queda vacía, solo se usa "
                "la cota. Con la opción desactivada se ejecutan todas las generaciones."
            ),
            style="KPITitle.TLabel",
            wraplength=1000,
            justify=tk.LEFT,
        ).grid(row=1, column=0, columnspan=7, sticky="w", pady=(8, 0))

    def _construir_subtab_salas(self, parent: ttk.Frame) -> None:
        frm_form = ttk.LabelFrame(parent, text="Agregar / Editar Sala", padding=10)
        frm_form.pack(fill=tk.X, pady=(0, 8))

        self.var_sala_id = tk.StringVar()
        self.var_sala_tamano = tk.StringVar(value=TamanoSala.MEDIUM.name)
        self.vars_sala_equipo: dict[str, tk.BooleanVar] = {
            eq.value: tk.BooleanVar(value=False) for eq in Equipo
        }

        ttk.Label(frm_form, text="ID Sala:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Entry(frm_form, textvariable=self.var_sala_id, width=18).grid(
            row=0, column=1, sticky="w", padx=(0, 14)
        )

        ttk.Label(frm_form, text="Tamaño:").grid(row=0, column=2, sticky="w", padx=(0, 6))
        cb_tam = ttk.Combobox(
            frm_form,
            textvariable=self.var_sala_tamano,
            values=[t.name for t in TamanoSala],
            state="readonly",
            width=12,
        )
        cb_tam.grid(row=0, column=3, sticky="w", padx=(0, 14))

        ttk.Label(frm_form, text="Equipo fijo:").grid(row=0, column=4, sticky="w", padx=(0, 6))
        frm_checks = ttk.Frame(frm_form)
        frm_checks.grid(row=0, column=5, sticky="w")
        for eq in Equipo:
            ttk.Checkbutton(
                frm_checks, text=eq.value, variable=self.vars_sala_equipo[eq.value]
            ).pack(side=tk.LEFT, padx=4)

        frm_btns = ttk.Frame(frm_form)
        frm_btns.grid(row=1, column=0, columnspan=6, sticky="e", pady=(8, 0))
        ttk.Button(
            frm_btns, text="Guardar Sala", command=self._guardar_sala
        ).pack(side=tk.LEFT, padx=4)
        ttk.Button(
            frm_btns, text="Eliminar Seleccionada", command=self._eliminar_sala
        ).pack(side=tk.LEFT, padx=4)

        # Tabla de salas
        cols = ("id", "tamano", "capacidad", "equipo")
        self.tree_salas = ttk.Treeview(parent, columns=cols, show="headings")
        self.tree_salas.heading("id", text="ID Sala")
        self.tree_salas.heading("tamano", text="Tamaño")
        self.tree_salas.heading("capacidad", text="Capacidad Máx.")
        self.tree_salas.heading("equipo", text="Equipo Fijo Incluido")

        self.tree_salas.column("id", width=160)
        self.tree_salas.column("tamano", width=120, anchor="center")
        self.tree_salas.column("capacidad", width=120, anchor="center")
        self.tree_salas.column("equipo", width=480)
        self.tree_salas.pack(fill=tk.BOTH, expand=True)
        self.tree_salas.bind("<<TreeviewSelect>>", self._seleccionar_sala_tabla)

    def _construir_subtab_equipo(self, parent: ttk.Frame) -> None:
        frm_form = ttk.LabelFrame(parent, text="Agregar Equipo Compartido (Móvil)", padding=10)
        frm_form.pack(fill=tk.X, pady=(0, 8))

        self.var_eq_id = tk.StringVar()
        self.var_eq_tipo = tk.StringVar(value=Equipo.PROYECTOR.value)

        ttk.Label(frm_form, text="ID Inventario:").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Entry(frm_form, textvariable=self.var_eq_id, width=20).pack(
            side=tk.LEFT, padx=(0, 14)
        )

        ttk.Label(frm_form, text="Tipo de Equipo:").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Combobox(
            frm_form,
            textvariable=self.var_eq_tipo,
            values=[eq.value for eq in Equipo],
            state="readonly",
            width=18,
        ).pack(side=tk.LEFT, padx=(0, 14))

        ttk.Button(
            frm_form, text="Agregar / Actualizar", command=self._guardar_equipo_compartido
        ).pack(side=tk.LEFT, padx=4)
        ttk.Button(
            frm_form, text="Eliminar Seleccionado", command=self._eliminar_equipo_compartido
        ).pack(side=tk.LEFT, padx=4)

        cols = ("id", "equipo")
        self.tree_equipo = ttk.Treeview(parent, columns=cols, show="headings")
        self.tree_equipo.heading("id", text="ID Inventario")
        self.tree_equipo.heading("equipo", text="Tipo de Equipo")
        self.tree_equipo.column("id", width=220)
        self.tree_equipo.column("equipo", width=350)
        self.tree_equipo.pack(fill=tk.BOTH, expand=True)

    def _construir_subtab_eventos(self, parent: ttk.Frame) -> None:
        frm_form = ttk.LabelFrame(parent, text="Agregar / Editar Solicitud de Evento", padding=10)
        frm_form.pack(fill=tk.X, pady=(0, 8))

        self.var_ev_id = tk.StringVar()
        self.var_ev_personas = tk.StringVar(value="10")
        self.var_ev_duracion = tk.StringVar(value="60")
        self.var_ev_tamano = tk.StringVar(value=TamanoSala.MEDIUM.name)
        self.var_ev_despues = tk.StringVar()
        self.var_ev_antes = tk.StringVar()
        self.vars_ev_equipo: dict[str, tk.BooleanVar] = {
            eq.value: tk.BooleanVar(value=False) for eq in Equipo
        }

        # Fila 0
        ttk.Label(frm_form, text="ID Evento:").grid(row=0, column=0, sticky="w", padx=(0, 4))
        ttk.Entry(frm_form, textvariable=self.var_ev_id, width=18).grid(
            row=0, column=1, sticky="w", padx=(0, 12)
        )

        ttk.Label(frm_form, text="Personas:").grid(row=0, column=2, sticky="w", padx=(0, 4))
        ttk.Entry(frm_form, textvariable=self.var_ev_personas, width=8).grid(
            row=0, column=3, sticky="w", padx=(0, 12)
        )

        ttk.Label(frm_form, text="Duración (min):").grid(row=0, column=4, sticky="w", padx=(0, 4))
        ttk.Entry(frm_form, textvariable=self.var_ev_duracion, width=8).grid(
            row=0, column=5, sticky="w", padx=(0, 12)
        )

        ttk.Label(frm_form, text="Sala preferida:").grid(row=0, column=6, sticky="w", padx=(0, 4))
        ttk.Combobox(
            frm_form,
            textvariable=self.var_ev_tamano,
            values=[t.name for t in TamanoSala],
            state="readonly",
            width=11,
        ).grid(row=0, column=7, sticky="w")

        # Fila 1
        ttk.Label(frm_form, text="Después de (HH:MM):").grid(
            row=1, column=0, sticky="w", pady=(8, 0), padx=(0, 4)
        )
        ttk.Entry(frm_form, textvariable=self.var_ev_despues, width=10).grid(
            row=1, column=1, sticky="w", pady=(8, 0)
        )

        ttk.Label(frm_form, text="Antes de (HH:MM):").grid(
            row=1, column=2, sticky="w", pady=(8, 0), padx=(0, 4)
        )
        ttk.Entry(frm_form, textvariable=self.var_ev_antes, width=10).grid(
            row=1, column=3, sticky="w", pady=(8, 0)
        )

        ttk.Label(frm_form, text="Equipo req.:").grid(
            row=1, column=4, sticky="w", pady=(8, 0), padx=(0, 4)
        )
        frm_ev_eq = ttk.Frame(frm_form)
        frm_ev_eq.grid(row=1, column=5, columnspan=3, sticky="w", pady=(8, 0))
        for eq in Equipo:
            ttk.Checkbutton(
                frm_ev_eq, text=eq.value, variable=self.vars_ev_equipo[eq.value]
            ).pack(side=tk.LEFT, padx=3)

        # Botones
        frm_ev_btns = ttk.Frame(frm_form)
        frm_ev_btns.grid(row=2, column=0, columnspan=8, sticky="e", pady=(8, 0))
        ttk.Button(
            frm_ev_btns, text="Guardar Solicitud", command=self._guardar_solicitud
        ).pack(side=tk.LEFT, padx=4)
        ttk.Button(
            frm_ev_btns, text="Eliminar Seleccionada", command=self._eliminar_solicitud
        ).pack(side=tk.LEFT, padx=4)

        # Tabla de solicitudes
        cols = ("id", "personas", "duracion", "tamano", "ventana", "equipo")
        self.tree_eventos = ttk.Treeview(parent, columns=cols, show="headings")
        self.tree_eventos.heading("id", text="ID Evento")
        self.tree_eventos.heading("personas", text="Asistentes")
        self.tree_eventos.heading("duracion", text="Duración")
        self.tree_eventos.heading("tamano", text="Tamaño Sala")
        self.tree_eventos.heading("ventana", text="Ventana Horaria")
        self.tree_eventos.heading("equipo", text="Equipo Requerido")

        self.tree_eventos.column("id", width=160)
        self.tree_eventos.column("personas", width=90, anchor="center")
        self.tree_eventos.column("duracion", width=95, anchor="center")
        self.tree_eventos.column("tamano", width=110, anchor="center")
        self.tree_eventos.column("ventana", width=140, anchor="center")
        self.tree_eventos.column("equipo", width=360)
        self.tree_eventos.pack(fill=tk.BOTH, expand=True)
        self.tree_eventos.bind("<<TreeviewSelect>>", self._seleccionar_evento_tabla)

    # ------------------------------------------------------------------
    # Pestaña 2: Resultados y Tabla de Horarios
    # ------------------------------------------------------------------
    def _construir_tab_resultados(self) -> None:
        # --- KPIs de la agenda seleccionada ---
        frm_kpis = ttk.Frame(self.tab_resultados)
        frm_kpis.pack(fill=tk.X, pady=(0, 8))

        self.kpi_vars: dict[str, tk.StringVar] = {
            clave: tk.StringVar(value="-")
            for clave in (
                "fitness", "cumplimiento", "ocupacion",
                "satisfaccion_gen", "conflictos", "resueltos",
            )
        }
        tarjetas = [
            ("Fitness Agenda", "fitness"),
            ("Cumplimiento Req.", "cumplimiento"),
            ("Ocupación Salas", "ocupacion"),
            ("Satisfacción Equipo (Gen)", "satisfaccion_gen"),
            ("Conflictos Actuales", "conflictos"),
            ("Conflictos Resueltos", "resueltos"),
        ]
        for idx, (titulo, clave) in enumerate(tarjetas):
            card = ttk.LabelFrame(frm_kpis, text=titulo, padding=(12, 6))
            card.grid(row=0, column=idx, sticky="nsew", padx=4)
            frm_kpis.columnconfigure(idx, weight=1)
            ttk.Label(card, textvariable=self.kpi_vars[clave], style="KPI.TLabel").pack()

        # --- Controles (dos filas) ---
        frm_controles = ttk.LabelFrame(
            self.tab_resultados, text="Explorador de Generaciones y Filtros", padding=8
        )
        frm_controles.pack(fill=tk.X, pady=(0, 8))

        fila_gen = ttk.Frame(frm_controles)
        fila_gen.pack(fill=tk.X)

        ttk.Label(fila_gen, text="Generación:").pack(side=tk.LEFT, padx=(0, 6))
        self.var_gen_idx = tk.IntVar(value=0)
        self.scale_gen = ttk.Scale(
            fila_gen,
            from_=0,
            to=0,
            orient=tk.HORIZONTAL,
            variable=self.var_gen_idx,
            command=self._on_cambio_slider_gen,
            length=320,
        )
        self.scale_gen.pack(side=tk.LEFT, padx=4)

        self.var_gen_label = tk.StringVar(value="0 / 0")
        ttk.Label(fila_gen, textvariable=self.var_gen_label, width=10).pack(
            side=tk.LEFT, padx=4
        )

        self.btn_animar = ttk.Button(
            fila_gen, text="Reproducir Evolución", command=self._alternar_animacion
        )
        self.btn_animar.pack(side=tk.LEFT, padx=6)

        ttk.Label(fila_gen, text="Velocidad:").pack(side=tk.LEFT, padx=(12, 4))
        self.var_velocidad = tk.StringVar(value="1x")
        ttk.Combobox(
            fila_gen,
            textvariable=self.var_velocidad,
            values=list(VELOCIDADES),
            state="readonly",
            width=6,
        ).pack(side=tk.LEFT)

        fila_filtros = ttk.Frame(frm_controles)
        fila_filtros.pack(fill=tk.X, pady=(8, 0))

        ttk.Label(fila_filtros, text="Agenda:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_agenda_sel = tk.StringVar(value="Mejor #1")
        self.cb_agenda = ttk.Combobox(
            fila_filtros,
            textvariable=self.var_agenda_sel,
            values=["Mejor #1"],
            state="readonly",
            width=14,
        )
        self.cb_agenda.pack(side=tk.LEFT, padx=(0, 16))
        self.cb_agenda.bind("<<ComboboxSelected>>", lambda _e: self._actualizar_vista_resultados())

        ttk.Label(fila_filtros, text="Filtrar por Sala:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_filtro_sala = tk.StringVar(value="Todas las salas")
        self.cb_filtro_sala = ttk.Combobox(
            fila_filtros,
            textvariable=self.var_filtro_sala,
            values=["Todas las salas"],
            state="readonly",
            width=18,
        )
        self.cb_filtro_sala.pack(side=tk.LEFT)
        self.cb_filtro_sala.bind(
            "<<ComboboxSelected>>", lambda _e: self._actualizar_vista_resultados()
        )

        # --- Calendario por salas: encabezado fijo + cuerpo con scroll vertical ---
        frm_tabla = ttk.Frame(self.tab_resultados)
        frm_tabla.pack(fill=tk.BOTH, expand=True)
        frm_tabla.columnconfigure(0, weight=1)
        frm_tabla.rowconfigure(1, weight=1)

        self.cv_encabezado = tk.Canvas(
            frm_tabla, height=ALTO_ENCABEZADO, background=COLOR_ENCABEZADO, highlightthickness=0
        )
        self.cv_encabezado.grid(row=0, column=0, sticky="ew")

        self.cv_agenda = tk.Canvas(frm_tabla, background="#ffffff", highlightthickness=0)
        self.cv_agenda.grid(row=1, column=0, sticky="nsew")

        scroll_y = ttk.Scrollbar(frm_tabla, orient=tk.VERTICAL, command=self.cv_agenda.yview)
        scroll_y.grid(row=1, column=1, sticky="ns")
        self.cv_agenda.configure(yscrollcommand=scroll_y.set)

        # Redibuja al cambiar el tamaño de la ventana; rueda del ratón para el scroll
        self.cv_agenda.bind("<Configure>", lambda _e: self._actualizar_vista_resultados())
        self.cv_agenda.bind(
            "<MouseWheel>",
            lambda e: self.cv_agenda.yview_scroll(-1 if e.delta > 0 else 1, "units"),
        )
        self.cv_agenda.bind("<Button-4>", lambda _e: self.cv_agenda.yview_scroll(-1, "units"))
        self.cv_agenda.bind("<Button-5>", lambda _e: self.cv_agenda.yview_scroll(1, "units"))

        ttk.Label(
            frm_tabla,
            text=(
                "Color: verde = 100 % de requisitos · ámbar ≥ 75 % · rojo < 75 %.   "
                "Borde rojo grueso = reuniones traslapadas en la misma sala."
            ),
            style="KPITitle.TLabel",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))


    def _construir_tab_graficas(self) -> None:
        """Cuadrícula de 2x2 con una celda por gráfica."""
        for i in range(2):
            self.tab_graficas.columnconfigure(i, weight=1, uniform="graficas")
            self.tab_graficas.rowconfigure(i, weight=1, uniform="graficas")

        self._celdas_graficas: list[ttk.Frame] = []
        for i in range(4):
            celda = ttk.Frame(self.tab_graficas, relief=tk.GROOVE, borderwidth=1)
            celda.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
            self._celdas_graficas.append(celda)

        self._actualizar_graficas([])  # estado inicial: "sin datos"

    def _actualizar_graficas(self, reporte: ReporteSalida) -> None:
        """Redibuja las 4 gráficas con el reporte indicado."""
        figuras = make_graph(reporte)
        for celda, figura in zip(self._celdas_graficas, figuras):
            for hijo in celda.winfo_children():
                hijo.destroy()  # libera el canvas (y la figura) anterior
            canvas = FigureCanvasTkAgg(figura, master=celda)
            canvas.draw()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)


    # ------------------------------------------------------------------
    # Gestión de colecciones en formularios (Salas, Equipo, Solicitudes)
    # ------------------------------------------------------------------
    def _guardar_sala(self) -> None:
        sala_id = self.var_sala_id.get().strip()
        if not sala_id:
            messagebox.showwarning("Dato faltante", "Ingresa un ID para la sala.")
            return

        equipos = [eq for eq, var in self.vars_sala_equipo.items() if var.get()]
        registro = {
            "id": sala_id,
            "tamano": self.var_sala_tamano.get(),
            "equipo": equipos,
        }

        actualizado = False
        for idx, item in enumerate(self.salas_data):
            if item["id"] == sala_id:
                self.salas_data[idx] = registro
                actualizado = True
                break
        if not actualizado:
            self.salas_data.append(registro)

        self._refrescar_tabla_salas()
        self.var_sala_id.set("")

    def _eliminar_sala(self) -> None:
        sel = self.tree_salas.selection()
        if not sel:
            return
        sala_id = str(self.tree_salas.item(sel[0], "values")[0])
        self.salas_data = [s for s in self.salas_data if s["id"] != sala_id]
        self._refrescar_tabla_salas()

    def _seleccionar_sala_tabla(self, _event: Any) -> None:
        sel = self.tree_salas.selection()
        if not sel:
            return
        sala_id = str(self.tree_salas.item(sel[0], "values")[0])
        for s in self.salas_data:
            if s["id"] == sala_id:
                self.var_sala_id.set(s["id"])
                self.var_sala_tamano.set(s["tamano"])
                activos = set(s.get("equipo", []))
                for eq_val, var in self.vars_sala_equipo.items():
                    var.set(eq_val in activos)
                break

    def _refrescar_tabla_salas(self) -> None:
        self.tree_salas.delete(*self.tree_salas.get_children())
        for s in self.salas_data:
            tam_enum = TamanoSala[s["tamano"]]
            eq_txt = ", ".join(s.get("equipo", [])) or "Ninguno"
            self.tree_salas.insert(
                "", tk.END, values=(s["id"], tam_enum.name, tam_enum.value, eq_txt)
            )

    def _guardar_equipo_compartido(self) -> None:
        eq_id = self.var_eq_id.get().strip()
        if not eq_id:
            messagebox.showwarning("Dato faltante", "Ingresa un ID para el equipo.")
            return

        registro = {"id": eq_id, "equipo": self.var_eq_tipo.get()}
        actualizado = False
        for idx, item in enumerate(self.equipo_comp_data):
            if item["id"] == eq_id:
                self.equipo_comp_data[idx] = registro
                actualizado = True
                break
        if not actualizado:
            self.equipo_comp_data.append(registro)

        self._refrescar_tabla_equipo()
        self.var_eq_id.set("")

    def _eliminar_equipo_compartido(self) -> None:
        sel = self.tree_equipo.selection()
        if not sel:
            return
        eq_id = str(self.tree_equipo.item(sel[0], "values")[0])
        self.equipo_comp_data = [e for e in self.equipo_comp_data if e["id"] != eq_id]
        self._refrescar_tabla_equipo()

    def _refrescar_tabla_equipo(self) -> None:
        self.tree_equipo.delete(*self.tree_equipo.get_children())
        for eq in self.equipo_comp_data:
            self.tree_equipo.insert("", tk.END, values=(eq["id"], eq["equipo"]))

    def _guardar_solicitud(self) -> None:
        ev_id = self.var_ev_id.get().strip()
        if not ev_id:
            messagebox.showwarning("Dato faltante", "Ingresa un ID para el evento.")
            return

        equipos = [eq for eq, var in self.vars_ev_equipo.items() if var.get()]
        registro = {
            "id": ev_id,
            "personas": self.var_ev_personas.get().strip(),
            "duracion": self.var_ev_duracion.get().strip(),
            "requerimientos": {
                "tamano_sala": self.var_ev_tamano.get(),
                "despues_de": self.var_ev_despues.get().strip() or None,
                "antes_de": self.var_ev_antes.get().strip() or None,
                "equipo": equipos,
            },
        }

        actualizado = False
        for idx, item in enumerate(self.solicitudes_data):
            if item["id"] == ev_id:
                self.solicitudes_data[idx] = registro
                actualizado = True
                break
        if not actualizado:
            self.solicitudes_data.append(registro)

        self._refrescar_tabla_eventos()
        self.var_ev_id.set("")

    def _eliminar_solicitud(self) -> None:
        sel = self.tree_eventos.selection()
        if not sel:
            return
        ev_id = str(self.tree_eventos.item(sel[0], "values")[0])
        self.solicitudes_data = [ev for ev in self.solicitudes_data if ev["id"] != ev_id]
        self._refrescar_tabla_eventos()

    def _seleccionar_evento_tabla(self, _event: Any) -> None:
        sel = self.tree_eventos.selection()
        if not sel:
            return
        ev_id = str(self.tree_eventos.item(sel[0], "values")[0])
        for ev in self.solicitudes_data:
            if ev["id"] == ev_id:
                req = ev["requerimientos"]
                self.var_ev_id.set(ev["id"])
                self.var_ev_personas.set(str(ev["personas"]))
                self.var_ev_duracion.set(str(ev["duracion"]))
                self.var_ev_tamano.set(req["tamano_sala"])
                self.var_ev_despues.set(req.get("despues_de") or "")
                self.var_ev_antes.set(req.get("antes_de") or "")
                activos = set(req.get("equipo", []))
                for eq_val, var in self.vars_ev_equipo.items():
                    var.set(eq_val in activos)
                break

    def _refrescar_tabla_eventos(self) -> None:
        self.tree_eventos.delete(*self.tree_eventos.get_children())
        for ev in self.solicitudes_data:
            req = ev["requerimientos"]
            inicio = req.get("despues_de") or "--:--"
            fin = req.get("antes_de") or "--:--"
            eq_txt = ", ".join(req.get("equipo", [])) or "Ninguno"
            self.tree_eventos.insert(
                "",
                tk.END,
                values=(
                    ev["id"],
                    ev["personas"],
                    f"{ev['duracion']} min",
                    req["tamano_sala"],
                    f"{inicio} a {fin}",
                    eq_txt,
                ),
            )

    # ------------------------------------------------------------------
    # Serialización hacia / desde parseo.py
    # ------------------------------------------------------------------
    def _recolectar_raw_dict(self) -> dict[str, Any]:
        return {
            "hora_inicio": self.vars_general["hora_inicio"].get(),
            "hora_fin": self.vars_general["hora_fin"].get(),
            "duracion_bloque": self.vars_general["duracion_bloque"].get(),
            "t_reunion": self.vars_general["t_reunion"].get(),
            "ga_params": {k: v.get() for k, v in self.vars_ag.items()},
            "salas": self.salas_data,
            "equipo_compartido": self.equipo_comp_data,
            "solicitudes": self.solicitudes_data,
        }

    def _recolectar_pesos(self) -> PesosPenalizacion:
        try:
            return {
                "traslape_sala": float(self.vars_pesos["traslape_sala"].get()),
                "traslape_equipo": float(self.vars_pesos["traslape_equipo"].get()),
                "sobrecupo": float(self.vars_pesos["sobrecupo"].get()),
                "fuera_de_horario": float(self.vars_pesos["fuera_de_horario"].get()),
                "incumplimiento_transicion": float(
                    self.vars_pesos["incumplimiento_transicion"].get()
                ),
                "equipo_faltante": float(self.vars_pesos["equipo_faltante"].get()),
                "desperdicio_capacidad": float(
                    self.vars_pesos["desperdicio_capacidad"].get()
                ),
                "tamano_preferido": float(self.vars_pesos["tamano_preferido"].get()),
            }
        except ValueError as err:
            raise ValueError("Todos los pesos de penalización deben ser números válidos.") from err

    def _poblar_desde_dict(self, data: dict[str, Any]) -> None:
        for clave in ("hora_inicio", "hora_fin", "duracion_bloque", "t_reunion"):
            if clave in data:
                self.vars_general[clave].set(str(data[clave]))

        ga = data.get("ga_params", {})
        for clave, var in self.vars_ag.items():
            if clave in ga:
                var.set(str(ga[clave]))

        self.salas_data = list(data.get("salas", []))
        self.equipo_comp_data = list(data.get("equipo_compartido", []))
        self.solicitudes_data = list(data.get("solicitudes", []))

        self._refrescar_tabla_salas()
        self._refrescar_tabla_equipo()
        self._refrescar_tabla_eventos()

    # ------------------------------------------------------------------
    # Acciones principales: JSON y ejecución del AG
    # ------------------------------------------------------------------
    def _accion_cargar_json(self) -> None:
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo de configuración JSON",
            filetypes=[("Archivos JSON", "*.json"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        try:
            entrada = cargar_entrada_desde_json(ruta, validar=True, modo_borrador=True)
            self._poblar_desde_dict(entrada_a_dict(entrada))
            self.var_estado.set(f"Configuración cargada: {ruta}")
        except (OSError, ValueError, ErrorValidacion) as err:
            messagebox.showerror("Error al cargar JSON", str(err))

    def _accion_guardar_json(self) -> None:
        ruta = filedialog.asksaveasfilename(
            title="Guardar configuración JSON",
            defaultextension=".json",
            filetypes=[("Archivos JSON", "*.json")],
        )
        if not ruta:
            return
        try:
            entrada = dict_a_entrada(
                self._recolectar_raw_dict(), validar=True, modo_borrador=True
            )
            guardar_entrada_en_json(entrada, ruta, validar=True, modo_borrador=True)
            self.var_estado.set(f"Archivo guardado en: {ruta}")
            messagebox.showinfo("Guardado exitoso", "La configuración se guardó correctamente.")
        except (OSError, ValueError, ErrorValidacion) as err:
            messagebox.showerror("Error al guardar JSON", str(err))

    def _accion_ejecutar_ag(self) -> None:
        try:
            entrada = dict_a_entrada(
                self._recolectar_raw_dict(), validar=True, modo_borrador=False
            )
            pesos = self._recolectar_pesos()
            opciones = self._recolectar_opciones_ejecucion()
        except (ValueError, ErrorValidacion) as err:
            messagebox.showerror("Errores en la configuración", str(err))
            return

        self._animando = False
        self.btn_animar.configure(text="Reproducir Evolución")
        self._entrada_pendiente = entrada
        self.btn_ejecutar.configure(state=tk.DISABLED)
        self.var_estado.set("Ejecutando algoritmo genético...")

        def _worker() -> None:
            try:
                reporte = ejecutar_algoritmo_genetico(
                    entrada=entrada, pesos=pesos, **opciones
                )
                self._cola.put(("ok", reporte))
            except Exception as exc:
                self._cola.put(("error", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()
        self.after(100, self._revisar_cola)

    def _revisar_cola(self) -> None:
        try:
            tipo, payload = self._cola.get_nowait()
        except queue.Empty:
            self.after(100, self._revisar_cola)
            return

        if tipo == "ok":
            self._finalizar_ejecucion_ag(payload)
        else:
            self._error_ejecucion_ag(payload)

    def _finalizar_ejecucion_ag(self, reporte: ReporteSalida) -> None:
        self.btn_ejecutar.configure(state=tk.NORMAL)
        self.reporte = reporte
        self._entrada_ult = self._entrada_pendiente
        total_gens = max(0, len(reporte) - 1)

        self.scale_gen.configure(from_=0, to=total_gens)
        self.var_gen_idx.set(total_gens)

        # Selector de agenda: mejores y peores de la generación final
        ultima = reporte[-1]
        opciones_agenda = [f"Mejor #{i + 1}" for i in range(len(ultima["mejores"]))] + [
            f"Peor #{i + 1}" for i in range(len(ultima["peores"]))
        ]
        self.cb_agenda.configure(values=opciones_agenda)
        self.var_agenda_sel.set(opciones_agenda[0])

        # Salas de la entrada que se ejecutó (no de los formularios actuales)
        salas_ids = ["Todas las salas"] + [s["id"] for s in self._entrada_ult["salas"]]
        self.cb_filtro_sala.configure(values=salas_ids)
        self.var_filtro_sala.set("Todas las salas")

        self.var_estado.set(f"Optimización completada ({total_gens} generaciones).")
        self.notebook.select(self.tab_resultados)
        self._actualizar_vista_resultados()
        self._actualizar_graficas(self.reporte)

    def _error_ejecucion_ag(self, mensaje: str) -> None:
        self.btn_ejecutar.configure(state=tk.NORMAL)
        self.var_estado.set("Error durante la ejecución.")
        messagebox.showerror("Error en el Algoritmo Genético", mensaje)

    # ------------------------------------------------------------------
    # Visualización de Resultados y Tabla de Horarios
    # ------------------------------------------------------------------
    def _on_cambio_slider_gen(self, _valor: str) -> None:
        self._actualizar_vista_resultados()

    def _retardo_ms(self) -> int:
        factor = VELOCIDADES.get(self.var_velocidad.get(), 1.0)
        return max(10, int(RETARDO_BASE_MS / factor))

    def _alternar_animacion(self) -> None:
        if not self.reporte:
            return
        if self._animando:
            self._animando = False
            self.btn_animar.configure(text="Reproducir Evolución")
            return

        self._animando = True
        self.btn_animar.configure(text="Pausar")
        if self.var_gen_idx.get() >= len(self.reporte) - 1:
            self.var_gen_idx.set(0)
        self._paso_animacion()

    def _paso_animacion(self) -> None:
        if not self._animando or not self.reporte:
            return
        actual = self.var_gen_idx.get()
        ultimo = len(self.reporte) - 1
        if actual < ultimo:
            self.var_gen_idx.set(actual + 1)
            self._actualizar_vista_resultados()
            # La velocidad se lee en cada paso: se puede cambiar durante la reproducción
            self.after(self._retardo_ms(), self._paso_animacion)
        else:
            self._animando = False
            self.btn_animar.configure(text="Reproducir Evolución")

    def _resolver_agenda(self, metricas: MetricasGen) -> Agenda:
        """Devuelve la agenda elegida en el selector ('Mejor #k' o 'Peor #k')."""
        texto = self.var_agenda_sel.get()
        lista = metricas["peores" if texto.startswith("Peor") else "mejores"]
        try:
            pos = int(texto.split("#")[1]) - 1
        except (IndexError, ValueError):
            pos = 0
        return lista[min(max(pos, 0), len(lista) - 1)]

    def _actualizar_vista_resultados(self) -> None:
        if not self.reporte:
            return

        gen_idx = min(max(0, int(self.var_gen_idx.get())), len(self.reporte) - 1)
        total_gens = len(self.reporte) - 1
        self.var_gen_label.set(f"{gen_idx} / {total_gens}")

        metricas = self.reporte[gen_idx]
        agenda = self._resolver_agenda(metricas)

        self.kpi_vars["fitness"].set(f"{agenda['fitness']:.4f}")
        self.kpi_vars["cumplimiento"].set(f"{agenda['cumplimiento_requisitos'] * 100:.1f}%")
        self.kpi_vars["ocupacion"].set(f"{agenda['ocupacion_salas'] * 100:.1f}%")
        self.kpi_vars["satisfaccion_gen"].set(f"{metricas['tasa_satisfaccion'] * 100:.1f}%")
        self.kpi_vars["conflictos"].set(str(agenda["conflictos"]))
        self.kpi_vars["resueltos"].set(str(agenda["conflictos_resueltos"]))

        self._dibujar_agenda(agenda)

    def _dibujar_agenda(self, agenda: Agenda) -> None:
        """Dibuja el calendario: una columna por sala, el tiempo en vertical."""
        entrada = self._entrada_ult
        if entrada is None:
            return

        cv, enc = self.cv_agenda, self.cv_encabezado
        cv.delete("all")
        enc.delete("all")

        filtro = self.var_filtro_sala.get()
        salas = [
            s for s in entrada["salas"]
            if filtro == "Todas las salas" or s["id"] == filtro
        ]
        if not salas:
            return

        ini_min = _minutos(entrada["hora_inicio"])
        fin_min = _minutos(entrada["hora_fin"])
        ancho = max(cv.winfo_width(), 400)
        ancho_col = (ancho - ANCHO_EJE) / len(salas)
        alto_total = int((fin_min - ini_min) * PX_POR_MIN) + 2 * MARGEN_V

        def y_de(minuto: float) -> float:
            return MARGEN_V + (minuto - ini_min) * PX_POR_MIN

        # Fondo alterno, encabezados y separadores de columna
        for i, sala in enumerate(salas):
            x0 = ANCHO_EJE + i * ancho_col
            if i % 2:
                cv.create_rectangle(x0, 0, x0 + ancho_col, alto_total, fill="#f7f9fc", outline="")
            enc.create_text(
                x0 + ancho_col / 2,
                ALTO_ENCABEZADO / 2,
                text=f"{sala['id']}\n{sala['tamano'].name} · {sala['tamano'].value} pers.",
                fill="white",
                font=("Segoe UI", 9, "bold"),
                justify=tk.CENTER,
            )
            cv.create_line(x0, 0, x0, alto_total, fill="#d0d7de")
            enc.create_line(x0, 0, x0, ALTO_ENCABEZADO, fill="#5c7f99")

        # Eje de tiempo: línea cada 30 min, etiqueta en cada una
        for minuto in range(ini_min, fin_min + 1):
            if minuto % 30:
                continue
            y = y_de(minuto)
            en_punto = minuto % 60 == 0
            cv.create_line(
                ANCHO_EJE, y, ancho, y,
                fill="#c5ccd3" if en_punto else "#e6eaee",
                dash=() if en_punto else (2, 3),
            )
            cv.create_text(
                ANCHO_EJE - 6, y,
                text=f"{minuto // 60:02d}:{minuto % 60:02d}",
                anchor="e",
                font=("Segoe UI", 8, "bold" if en_punto else "normal"),
                fill="#444444" if en_punto else "#888888",
            )

        # Reuniones agrupadas por sala
        col_de = {s["id"]: i for i, s in enumerate(salas)}
        por_sala: dict[str, list[Reunion]] = {s["id"]: [] for s in salas}
        for reunion in agenda["reuniones"]:
            if reunion["sala"]["id"] in por_sala:
                por_sala[reunion["sala"]["id"]].append(reunion)

        for sala_id, reuniones in por_sala.items():
            col = col_de[sala_id]
            x_col = ANCHO_EJE + col * ancho_col
            ancho_util = ancho_col - 2 * PAD_EVENTO

            for r, carril, total in _asignar_carriles(reuniones):
                ancho_ev = ancho_util / total
                x0 = x_col + PAD_EVENTO + carril * ancho_ev
                x1 = x0 + ancho_ev - 1
                y0 = y_de(_minutos(r["hora_inicio"])) + 1
                y1 = y_de(_minutos(r["hora_fin"])) - 1

                cumpl = r["requisitos_cumplidos"]
                color = COLOR_OK if cumpl >= 1.0 else COLOR_AVISO if cumpl >= 0.75 else COLOR_MAL
                traslape = total > 1
                cv.create_rectangle(
                    x0, y0, x1, y1,
                    fill=color,
                    outline="#d62828" if traslape else "#7a8a99",
                    width=2 if traslape else 1,
                )

                lineas = [
                    r["id"],
                    f"{r['hora_inicio'].strftime('%H:%M')} - {r['hora_fin'].strftime('%H:%M')}",
                ]
                if r["equipo_prestado"]:
                    lineas.append("+ " + ", ".join(e["id"] for e in r["equipo_prestado"]))
                lineas.append(f"Req: {cumpl * 100:.0f}%")

                # Solo las líneas que caben en la altura y el ancho del bloque
                max_lineas = max(1, int((y1 - y0 - 4) // ALTO_LINEA))
                max_chars = max(4, int((x1 - x0 - 8) // 6))
                cv.create_text(
                    x0 + 4, y0 + 3,
                    anchor="nw",
                    text="\n".join(_recortar(l, max_chars) for l in lineas[:max_lineas]),
                    font=("Segoe UI", 8),
                    fill="#1b1b1b",
                )

        cv.configure(scrollregion=(0, 0, ancho, alto_total))


    def _cargar_datos_ejemplo(self) -> None:
        ejemplo = {
            "hora_inicio": "08:00",
            "hora_fin": "18:00",
            "duracion_bloque": "30",
            "t_reunion": "15",
            "ga_params": {
                "population_size": "80",
                "max_gens": "150",
                "cross_chance": "0.85",
                "mut_chance": "0.15",
                "elite_size": "4",
                "guardar_n": "3",
            },
            "salas": [
                {
                    "id": "SALA-AUD",
                    "tamano": "LARGE",
                    "equipo": ["Proyector", "Bocinas", "Micrófono", "Pizarrón"],
                },
                {
                    "id": "SALA-CAP",
                    "tamano": "MEDIUM",
                    "equipo": ["Proyector", "Pizarrón"],
                },
                {
                    "id": "SALA-EJEC-A",
                    "tamano": "MEDIUM",
                    "equipo": ["Pantalla", "Micrófono", "Pizarrón"],
                },
                {
                    "id": "SALA-FOCUS",
                    "tamano": "SMALL",
                    "equipo": ["Pantalla"],
                },
            ],
            "equipo_compartido": [
                {"id": "PROY-01", "equipo": "Proyector"},
                {"id": "PROY-02", "equipo": "Proyector"},
                {"id": "MIC-01", "equipo": "Micrófono"},
                {"id": "BOC-01", "equipo": "Bocinas"},
            ],
            "solicitudes": [
                {
                    "id": "EVT-01-ALLHANDS",
                    "personas": "45",
                    "duracion": "120",
                    "requerimientos": {
                        "tamano_sala": "LARGE",
                        "despues_de": "09:00",
                        "antes_de": "13:00",
                        "equipo": ["Proyector", "Bocinas"],
                    },
                },
                {
                    "id": "EVT-02-TALLER-IA",
                    "personas": "20",
                    "duracion": "120",
                    "requerimientos": {
                        "tamano_sala": "MEDIUM",
                        "despues_de": "08:30",
                        "antes_de": "14:00",
                        "equipo": ["Proyector", "Pizarrón"],
                    },
                },
                {
                    "id": "EVT-03-DEMO-CLI",
                    "personas": "10",
                    "duracion": "60",
                    "requerimientos": {
                        "tamano_sala": "SMALL",
                        "despues_de": "09:00",
                        "antes_de": "12:00",
                        "equipo": ["Proyector", "Micrófono"],
                    },
                },
                {
                    "id": "EVT-04-DAILY-ENG",
                    "personas": "8",
                    "duracion": "45",
                    "requerimientos": {
                        "tamano_sala": "SMALL",
                        "despues_de": "08:00",
                        "antes_de": "10:30",
                        "equipo": ["Pizarrón"],
                    },
                },
            ],
        }
        self._poblar_desde_dict(ejemplo)
        self.var_estado.set("Datos de ejemplo cargados.")
