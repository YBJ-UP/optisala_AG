from collections import defaultdict

from model.algoritmo import (
    ContextoAG,
    Cromosoma,
    DetalleEvaluacion,
    Individuo,
)


def _contar_conflictos_sala(
    intervalos_por_sala: dict[int, list[tuple[int, int]]],
    bloques_transicion: int,
) -> tuple[int, int]:
    """Cuenta traslapes e incumplimientos de transición por sala.

    Parámetros
    ----------
    intervalos_por_sala : dict[int, list[tuple[int, int]]]
        Mapa de índice de sala a lista de intervalos ``(bloque_inicio, bloque_fin)``.
    bloques_transicion : int
        Margen mínimo en bloques requerido entre dos reuniones consecutivas.

    Retorna
    -------
    tuple[int, int]
        Par ``(traslapes_sala, infracciones_transicion)``.
    """
    traslapes = 0
    infracciones_transicion = 0

    for intervalos in intervalos_por_sala.values():
        if len(intervalos) < 2:
            continue

        # Ordenar por bloque de inicio permite cortar el ciclo interno antes
        intervalos_ordenados = sorted(intervalos)
        n = len(intervalos_ordenados)

        for i in range(n):
            _, fin_i = intervalos_ordenados[i]
            for j in range(i + 1, n):
                ini_j, _ = intervalos_ordenados[j]

                if ini_j < fin_i:
                    traslapes += 1
                elif ini_j < fin_i + bloques_transicion:
                    infracciones_transicion += 1
                else:
                    # Todos los eventos siguientes inician aún más tarde
                    break

    return traslapes, infracciones_transicion


def _contar_traslapes_equipo(
    intervalos_por_equipo: dict[int, list[tuple[int, int]]],
) -> int:
    """Cuenta asignaciones simultáneas de una misma unidad de equipo móvil.

    Parámetros
    ----------
    intervalos_por_equipo : dict[int, list[tuple[int, int]]]
        Mapa de índice de equipo compartido a lista de intervalos ``(inicio, fin)``.

    Retorna
    -------
    int
        Cantidad total de pares de reuniones que chocan en el uso del equipo.
    """
    traslapes = 0

    for intervalos in intervalos_por_equipo.values():
        if len(intervalos) < 2:
            continue

        intervalos_ordenados = sorted(intervalos)
        n = len(intervalos_ordenados)

        for i in range(n):
            _, fin_i = intervalos_ordenados[i]
            for j in range(i + 1, n):
                ini_j, _ = intervalos_ordenados[j]
                if ini_j < fin_i:
                    traslapes += 1
                else:
                    break

    return traslapes


def evaluar_cromosoma(
    cromosoma: Cromosoma,
    contexto: ContextoAG,
) -> Individuo:
    """Evalúa un cromosoma y construye un individuo con su puntaje de aptitud.

    Calcula restricciones duras (traslapes de sala, traslapes de equipo móvil,
    sobrecupo, horario y transición) y blandas (equipo faltante, desperdicio
    de capacidad y tamaño de sala preferido).

    Parámetros
    ----------
    cromosoma : Cromosoma
        Lista de genes ``[Si, Hi, Ei]`` alineada con ``entrada['solicitudes']``.
    contexto : ContextoAG
        Datos preprocesados del problema y pesos de penalización.

    Retorna
    -------
    Individuo
        Individuo completo con su cromosoma, desglose de evaluación y fitness
        en el rango ``(0.0, 1.0]``.

    Excepciones
    -----------
    ValueError
        Si la longitud del cromosoma no coincide con el número de solicitudes.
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

    intervalos_por_sala: dict[int, list[tuple[int, int]]] = defaultdict(list)
    intervalos_por_equipo: dict[int, list[tuple[int, int]]] = defaultdict(list)
    bloques_ocupados: set[tuple[int, int]] = set()

    infracciones_capacidad = 0
    infracciones_horario = 0
    infracciones_tamano = 0
    equipos_faltantes = 0
    desperdicio_capacidad = 0.0

    total_equipos_requeridos = 0
    equipos_cubiertos = 0
    criterios_cumplidos = 0
    num_eventos = len(solicitudes)

    for gen, evento, ev_disc in zip(cromosoma, solicitudes, eventos_discretos):
        sala_idx = gen["sala_idx"]
        inicio = gen["bloque_inicio"]
        fin = inicio + ev_disc["duracion_bloques"]
        sala = salas[sala_idx]
        req = evento["requerimientos"]

        # 1. Registro de intervalos para conflictos y ocupación
        intervalos_por_sala[sala_idx].append((inicio, fin))
        for eq_idx in gen["equipos_idx"]:
            intervalos_por_equipo[eq_idx].append((inicio, fin))

        for bloque in range(max(0, inicio), min(total_bloques, fin)):
            bloques_ocupados.add((sala_idx, bloque))

        # 2. Horario válido dentro de jornada y ventana del organizador
        if inicio < ev_disc["bloque_min"] or inicio > ev_disc["bloque_max"]:
            infracciones_horario += 1
        else:
            criterios_cumplidos += 1

        # 3. Capacidad física y desperdicio de espacio
        # Nota: si restauraste 'capacidad_maxima' en Sala, usa sala["capacidad_maxima"]
        capacidad = sala["tamano"].value
        personas = evento["personas"]
        if personas > capacidad:
            infracciones_capacidad += 1
        else:
            criterios_cumplidos += 1
            desperdicio_capacidad += (capacidad - personas) / capacidad

        # 4. Tamaño de sala preferido
        if sala["tamano"] != req["tamano_sala"]:
            infracciones_tamano += 1
        else:
            criterios_cumplidos += 1

        # 5. Cobertura de equipamiento (fijo de la sala + móvil asignado en Ei)
        equipo_req = req["equipo"]
        equipo_movil = {equipo_compartido[i]["equipo"] for i in gen["equipos_idx"]}
        equipo_disponible = sala["equipo"] | equipo_movil

        faltantes = equipo_req - equipo_disponible
        num_faltantes = len(faltantes)
        equipos_faltantes += num_faltantes

        total_equipos_requeridos += len(equipo_req)
        equipos_cubiertos += len(equipo_req) - num_faltantes

        if num_faltantes == 0:
            criterios_cumplidos += 1

    # 6. Conflictos globales entre reuniones
    traslapes_sala, infracciones_transicion = _contar_conflictos_sala(
        intervalos_por_sala,
        contexto["bloques_transicion"],
    )
    traslapes_equipo = _contar_traslapes_equipo(intervalos_por_equipo)

    # 7. Métricas normalizadas en [0.0, 1.0]
    tasa_satisfaccion_equipo = (
        equipos_cubiertos / total_equipos_requeridos
        if total_equipos_requeridos > 0
        else 1.0
    )
    cumplimiento_requisitos = (
        criterios_cumplidos / (4 * num_eventos) if num_eventos > 0 else 1.0
    )
    capacidad_bloques_total = len(salas) * total_bloques
    ocupacion_salas = (
        len(bloques_ocupados) / capacidad_bloques_total
        if capacidad_bloques_total > 0
        else 0.0
    )

    # 8. Cálculo de penalización total y fitness
    penalizacion_total = (
        pesos["traslape_sala"] * traslapes_sala
        + pesos["traslape_equipo"] * traslapes_equipo
        + pesos["sobrecupo"] * infracciones_capacidad
        + pesos["fuera_de_horario"] * infracciones_horario
        + pesos["incumplimiento_transicion"] * infracciones_transicion
        + pesos["equipo_faltante"] * equipos_faltantes
        + pesos["desperdicio_capacidad"] * desperdicio_capacidad
        + pesos["tamano_preferido"] * infracciones_tamano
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
    }

    return {
        "cromosoma": cromosoma,
        "fitness": fitness,
        "evaluacion": evaluacion,
    }
