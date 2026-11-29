import math
from datetime import timedelta

from model.algoritmo import ContextoAG, EventoDiscreto, PesosPenalizacion
from model.entradas import Entrada, Equipo, Evento, Sala
from utils.tiempo import hora_a_timedelta, techo_div, ventana_bloques

_PESOS_DUROS = (
    "traslape_sala",
    "traslape_equipo",
    "sobrecupo",
    "fuera_de_horario",
    "incumplimiento_transicion",
)


def _calcular_multiplicador(entrada: Entrada, pesos: PesosPenalizacion) -> float:
    """Factor que escala lo duro para que domine cualquier ganancia blanda.

    Garantiza ``multiplicador * peso_duro_minimo > penalizacion_blanda_maxima``.
    """
    blanda_max = sum(
        pesos["equipo_faltante"] * len(ev["requerimientos"]["equipo"])
        + pesos["desperdicio_capacidad"]      # cada evento aporta < 1.0
        + pesos["tamano_preferido"]
        for ev in entrada["solicitudes"]
    )
    w_min = min((pesos[k] for k in _PESOS_DUROS if pesos[k] > 0), default=1.0)
    return math.ceil(blanda_max / w_min) + 1


def _penalizacion_minima_evento(
    evento: Evento,
    salas: list[Sala],
    tipos_compartidos: set[Equipo],
    pesos: PesosPenalizacion,
    multiplicador: float,
) -> float:
    """Penalización mínima inevitable de un evento (ignorando conflictos)."""
    req = evento["requerimientos"]
    personas = evento["personas"]
    mejor = math.inf

    for sala in salas:
        capacidad = sala["tamano"].value
        if personas > capacidad:
            pen = multiplicador * pesos["sobrecupo"] * (1 + (personas - capacidad) / capacidad)
        else:
            pen = pesos["desperdicio_capacidad"] * (capacidad - personas) / capacidad

        if sala["tamano"] != req["tamano_sala"]:
            pen += pesos["tamano_preferido"]

        irreparables = sum(1 for t in req["equipo"] - sala["equipo"] if t not in tipos_compartidos)
        pen += pesos["equipo_faltante"] * irreparables
        mejor = min(mejor, pen)

    return mejor


def construir_contexto(entrada: Entrada, pesos: PesosPenalizacion) -> ContextoAG:
    """Preprocesa la entrada y construye el contexto del algoritmo."""
    if not entrada["salas"]:
        raise ValueError("Debe existir al menos una sala en la entrada.")

    duracion_bloque = entrada["duracion_bloque"]
    if duracion_bloque <= timedelta(0):
        raise ValueError("La duración del bloque debe ser mayor a cero.")
    if entrada["t_reunion"] < timedelta(0):
        raise ValueError("El tiempo entre reuniones no puede ser negativo.")

    jornada = hora_a_timedelta(entrada["hora_fin"]) - hora_a_timedelta(entrada["hora_inicio"])
    if jornada <= timedelta(0):
        raise ValueError("hora_fin debe ser posterior a hora_inicio.")

    total_bloques = jornada // duracion_bloque
    if total_bloques == 0:
        raise ValueError("La jornada es más corta que un bloque de tiempo.")

    salas = entrada["salas"]
    multiplicador = _calcular_multiplicador(entrada, pesos)

    unidades_por_tipo: dict[Equipo, list[int]] = {}
    for idx, unidad in enumerate(entrada["equipo_compartido"]):
        unidades_por_tipo.setdefault(unidad["equipo"], []).append(idx)
    tipos_compartidos = set(unidades_por_tipo)

    eventos_discretos: list[EventoDiscreto] = []
    penalizacion_minima = 0.0

    for idx, evento in enumerate(entrada["solicitudes"]):
        if evento["duracion"] <= timedelta(0):
            raise ValueError(f"El evento '{evento['id']}' tiene una duración inválida.")

        req = evento["requerimientos"]
        duracion_bloques, bloque_min, bloque_max = ventana_bloques(
            entrada["hora_inicio"], entrada["hora_fin"], duracion_bloque,
            evento["duracion"], req["despues_de"], req["antes_de"],
        )
        if bloque_min > bloque_max or bloque_max < 0:
            raise ValueError(
                f"El evento '{evento['id']}' no cabe en su ventana horaria "
                f"(bloque_min={bloque_min}, bloque_max={bloque_max})."
            )

        # Duración + transición se redondean JUNTAS: evita la doble holgura.
        margen = techo_div(evento["duracion"] + entrada["t_reunion"], duracion_bloque) - duracion_bloques

        aptas = [i for i, s in enumerate(salas) if s["tamano"].value >= evento["personas"]]
        if not aptas:  # imposible de cumplir; se deja que el fitness lo penalice
            aptas = list(range(len(salas)))

        eventos_discretos.append(
            {
                "idx_original": idx,
                "duracion_bloques": duracion_bloques,
                "bloque_min": bloque_min,
                "bloque_max": bloque_max,
                "margen_bloques": margen,
                "salas_aptas": aptas,
            }
        )
        penalizacion_minima += _penalizacion_minima_evento(
            evento, salas, tipos_compartidos, pesos, multiplicador
        )

    return {
        "entrada": entrada,
        "pesos": pesos,
        "total_bloques": total_bloques,
        "eventos_discretos": eventos_discretos,
        "multiplicador_duras": multiplicador,
        "cota_fitness": 1.0 / (1.0 + penalizacion_minima),
        "unidades_por_tipo": unidades_por_tipo,
    }
