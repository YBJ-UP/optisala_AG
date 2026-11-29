from collections import defaultdict
from typing import NamedTuple

from model.algoritmo import ContextoAG, Cromosoma, DetalleEvaluacion, Individuo

# (bloque_inicio, bloque_fin, idx_evento, margen_bloques, sala_idx)
type Intervalo = tuple[int, int, int, int, int]


class _Conflictos(NamedTuple):
    traslapes: int
    bloques_traslape: int
    transiciones: int
    bloques_deficit: int
    eventos: frozenset[int]


def _analizar_conflictos(
    intervalos_por_recurso: dict[int, list[Intervalo]],
    margen_solo_entre_salas: bool,
) -> _Conflictos:
    """Detecta traslapes y déficits de transición entre usos de un mismo recurso.

    Parámetros
    ----------
    intervalos_por_recurso : dict[int, list[Intervalo]]
        Intervalos agrupados por sala o por unidad de equipo móvil.
    margen_solo_entre_salas : bool
        Si es ``True`` (equipo móvil), el margen de transición solo se exige
        cuando dos usos consecutivos ocurren en salas distintas (traslado).
        Si es ``False`` (salas), siempre se exige.
    """
    traslapes = bloques_traslape = transiciones = bloques_deficit = 0
    eventos: set[int] = set()

    for intervalos in intervalos_por_recurso.values():
        if len(intervalos) < 2:
            continue

        ordenados = sorted(intervalos)
        n = len(ordenados)
        for i in range(n):
            _, fin_i, ev_i, margen_i, sala_i = ordenados[i]
            for j in range(i + 1, n):
                ini_j, fin_j, ev_j, _, sala_j = ordenados[j]

                if ini_j >= fin_i + margen_i:
                    break  # los siguientes inician aún más tarde

                if ini_j < fin_i:
                    traslapes += 1
                    bloques_traslape += min(fin_i, fin_j) - ini_j
                elif margen_solo_entre_salas and sala_i == sala_j:
                    continue  # mismo lugar: no hay traslado que respetar
                else:
                    transiciones += 1
                    bloques_deficit += fin_i + margen_i - ini_j

                eventos.update((ev_i, ev_j))

    return _Conflictos(
        traslapes, bloques_traslape, transiciones, bloques_deficit, frozenset(eventos)
    )


def evaluar_cromosoma(cromosoma: Cromosoma, contexto: ContextoAG) -> Individuo:
    """Evalúa un cromosoma y construye un individuo con su puntaje de aptitud.

    La penalización dura se multiplica por ``multiplicador_duras`` para que
    eliminar una infracción dura siempre supere cualquier mejora blanda.
    """
    entrada = contexto["entrada"]
    solicitudes = entrada["solicitudes"]
    salas = entrada["salas"]
    equipo_compartido = entrada["equipo_compartido"]
    eventos_discretos = contexto["eventos_discretos"]
    pesos = contexto["pesos"]
    total_bloques = contexto["total_bloques"]

    if len(cromosoma) != len(solicitudes):
        raise ValueError(
            "La longitud del cromosoma debe coincidir con la cantidad de solicitudes."
        )

    intervalos_por_sala: dict[int, list[Intervalo]] = defaultdict(list)
    intervalos_por_equipo: dict[int, list[Intervalo]] = defaultdict(list)
    bloques_ocupados: set[tuple[int, int]] = set()

    infracciones_capacidad = 0
    penal_sobrecupo = 0.0
    infracciones_horario = 0
    infracciones_tamano = 0
    equipos_faltantes = 0
    desperdicio_capacidad = 0.0
    total_equipos_requeridos = 0
    equipos_cubiertos = 0

    ok_capacidad: list[float] = []
    ok_tamano: list[float] = []
    ok_equipo: list[float] = []

    for idx, (gen, evento, ev_disc) in enumerate(zip(cromosoma, solicitudes, eventos_discretos)):
        sala_idx = gen["sala_idx"]
        inicio = gen["bloque_inicio"]
        fin = inicio + ev_disc["duracion_bloques"]
        sala = salas[sala_idx]
        req = evento["requerimientos"]

        # 1. Intervalos para conflictos y ocupación
        intervalo: Intervalo = (inicio, fin, idx, ev_disc["margen_bloques"], sala_idx)
        intervalos_por_sala[sala_idx].append(intervalo)
        for eq_idx in gen["equipos_idx"]:
            intervalos_por_equipo[eq_idx].append(intervalo)
        for bloque in range(max(0, inicio), min(total_bloques, fin)):
            bloques_ocupados.add((sala_idx, bloque))

        # 2. Ventana horaria: invariante defensivo (los operadores genéticos
        #    ya garantizan la ventana por construcción).
        if inicio < ev_disc["bloque_min"] or inicio > ev_disc["bloque_max"]:
            infracciones_horario += 1

        # 3. Capacidad física (graduada) y desperdicio
        capacidad = sala["tamano"].value
        personas = evento["personas"]
        if personas > capacidad:
            infracciones_capacidad += 1
            penal_sobrecupo += 1.0 + (personas - capacidad) / capacidad
            ok_capacidad.append(0.0)
        else:
            desperdicio_capacidad += (capacidad - personas) / capacidad
            ok_capacidad.append(1.0)

        # 4. Tamaño preferido
        if sala["tamano"] != req["tamano_sala"]:
            infracciones_tamano += 1
            ok_tamano.append(0.0)
        else:
            ok_tamano.append(1.0)

        # 5. Equipamiento (fijo de la sala + móvil asignado)
        equipo_req = req["equipo"]
        equipo_movil = {equipo_compartido[i]["equipo"] for i in gen["equipos_idx"]}
        faltantes = equipo_req - (sala["equipo"] | equipo_movil)
        equipos_faltantes += len(faltantes)
        total_equipos_requeridos += len(equipo_req)
        equipos_cubiertos += len(equipo_req) - len(faltantes)
        ok_equipo.append(1.0 - len(faltantes) / len(equipo_req) if equipo_req else 1.0)

    # 6. Conflictos globales
    c_sala = _analizar_conflictos(intervalos_por_sala, margen_solo_entre_salas=False)
    c_equipo = _analizar_conflictos(intervalos_por_equipo, margen_solo_entre_salas=True)

    traslapes_sala = c_sala.traslapes
    traslapes_equipo = c_equipo.traslapes
    infracciones_transicion = c_sala.transiciones + c_equipo.transiciones
    bloques_deficit = c_sala.bloques_deficit + c_equipo.bloques_deficit
    en_conflicto = c_sala.eventos | c_equipo.eventos

    # 7. Métricas normalizadas
    num_eventos = len(solicitudes)
    requisitos_por_evento = [
        (
            ok_capacidad[i]
            + ok_tamano[i]
            + ok_equipo[i]
            + (0.0 if i in en_conflicto else 1.0)
        )
        / 4.0
        for i in range(num_eventos)
    ]
    cumplimiento_requisitos = (
        sum(requisitos_por_evento) / num_eventos if num_eventos > 0 else 1.0
    )
    tasa_satisfaccion_equipo = (
        equipos_cubiertos / total_equipos_requeridos
        if total_equipos_requeridos > 0
        else 1.0
    )
    capacidad_bloques_total = len(salas) * total_bloques
    ocupacion_salas = (
        len(bloques_ocupados) / capacidad_bloques_total
        if capacidad_bloques_total > 0
        else 0.0
    )

    # 8. Penalización: lo duro domina a lo blando
    penalizacion_dura = (
        pesos["traslape_sala"] * c_sala.bloques_traslape
        + pesos["traslape_equipo"] * c_equipo.bloques_traslape
        + pesos["sobrecupo"] * penal_sobrecupo
        + pesos["fuera_de_horario"] * infracciones_horario
        + pesos["incumplimiento_transicion"] * bloques_deficit
    )
    penalizacion_blanda = (
        pesos["equipo_faltante"] * equipos_faltantes
        + pesos["desperdicio_capacidad"] * desperdicio_capacidad
        + pesos["tamano_preferido"] * infracciones_tamano
    )
    penalizacion_total = (
        penalizacion_dura * contexto["multiplicador_duras"] + penalizacion_blanda
    )
    fitness = 1.0 / (1.0 + penalizacion_total)

    evaluacion: DetalleEvaluacion = {
        "traslapes_sala": traslapes_sala,
        "traslapes_equipo": traslapes_equipo,
        "infracciones_capacidad": infracciones_capacidad,
        "infracciones_horario": infracciones_horario,
        "infracciones_transicion": infracciones_transicion,
        "equipos_faltantes": equipos_faltantes,
        "desperdicio_capacidad": desperdicio_capacidad,
        "tasa_satisfaccion_equipo": tasa_satisfaccion_equipo,
        "cumplimiento_requisitos": cumplimiento_requisitos,
        "ocupacion_salas": ocupacion_salas,
        "requisitos_por_evento": requisitos_por_evento,
        "penalizacion_dura": penalizacion_dura,
        "penalizacion_blanda": penalizacion_blanda,
    }

    return {"cromosoma": cromosoma, "fitness": fitness, "evaluacion": evaluacion}
