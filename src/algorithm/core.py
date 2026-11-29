import random
from datetime import date, datetime, time, timedelta

from algorithm.evaluator import evaluar_cromosoma
from algorithm.population import (
    cruzar,
    inicializar_poblacion,
    mutar,
    seleccion_torneo,
)
from algorithm.processor import construir_contexto
from model.algoritmo import (
    ContextoAG,
    Individuo,
    PesosPenalizacion,
    Poblacion,
    Cromosoma
)
from model.entradas import Entrada
from model.salidas import Agenda, MetricasGen, ReporteSalida, Reunion
from validation.validadores import validar_entrada


def _bloque_a_hora(
    hora_inicio: time,
    bloque: int,
    duracion_bloque: timedelta,
) -> time:
    """Convierte un índice de bloque discreto a una hora real del día.

    Parámetros
    ----------
    hora_inicio : time
        Hora de apertura del espacio (correspondiente al bloque 0).
    bloque : int
        Índice del bloque discreto a convertir.
    duracion_bloque : timedelta
        Duración de cada bloque base.

    Retorna
    -------
    time
        Hora del reloj correspondiente al inicio del bloque.
    """
    base = datetime.combine(date.min, hora_inicio)
    return (base + bloque * duracion_bloque).time()


def _sumar_duracion(hora: time, duracion: timedelta) -> time:
    """Suma un lapso ``timedelta`` a una hora del reloj ``time``.

    Parámetros
    ----------
    hora : time
        Hora de inicio.
    duracion : timedelta
        Duración a sumar.

    Retorna
    -------
    time
        Hora resultante tras sumar la duración.
    """
    return (datetime.combine(date.min, hora) + duracion).time()


def _contar_conflictos(individuo: Individuo) -> int:
    """Suma todas las infracciones duras presentes en un individuo.

    Parámetros
    ----------
    individuo : Individuo
        Individuo evaluado.

    Retorna
    -------
    int
        Total de conflictos activos (traslapes, sobrecupo, horario y transición).
    """
    ev = individuo["evaluacion"]
    return (
        ev["traslapes_sala"]
        + ev["traslapes_equipo"]
        + ev["infracciones_capacidad"]
        + ev["infracciones_horario"]
        + ev["infracciones_transicion"]
    )


def individuo_a_agenda(
    individuo: Individuo,
    contexto: ContextoAG,
    conflictos_base: int,
) -> Agenda:
    """Convierte un individuo interno en una ``Agenda`` legible con horas reales.

    Parámetros
    ----------
    individuo : Individuo
        Individuo evaluado del algoritmo genético.
    contexto : ContextoAG
        Contexto preprocesado con el catálogo de salas, solicitudes y horarios.
    conflictos_base : int
        Cantidad de conflictos de referencia (ej. promedio de la generación 0)
        para estimar cuántos conflictos se resolvieron.

    Retorna
    -------
    Agenda
        Agenda estructurada y ordenada cronológicamente por hora de inicio.
    """
    entrada = contexto["entrada"]
    salas = entrada["salas"]
    equipo_compartido = entrada["equipo_compartido"]
    duracion_bloque = entrada["duracion_bloque"]
    ev = individuo["evaluacion"]

    reuniones: list[Reunion] = []
    for idx, (gen, evento) in enumerate(zip(individuo["cromosoma"], entrada["solicitudes"])):
        hora_inicio = _bloque_a_hora(entrada["hora_inicio"], gen["bloque_inicio"], duracion_bloque)
        hora_fin = _sumar_duracion(hora_inicio, evento["duracion"])
        reuniones.append(
            {
                "id": evento["id"],
                "hora_inicio": hora_inicio,
                "hora_fin": hora_fin,
                "sala": salas[gen["sala_idx"]],
                "equipo_prestado": [equipo_compartido[i] for i in sorted(gen["equipos_idx"])],
                "requisitos_cumplidos": ev["requisitos_por_evento"][idx],  # cierra el TODO
            }
        )

    reuniones.sort(key=lambda r: (r["hora_inicio"], r["sala"]["id"]))

    conflictos_actuales = _contar_conflictos(individuo)
    return {
        "reuniones": reuniones,
        "cumplimiento_requisitos": ev["cumplimiento_requisitos"],
        "fitness": individuo["fitness"],
        "ocupacion_salas": ev["ocupacion_salas"],
        "conflictos": conflictos_actuales,
        "conflictos_resueltos": max(0, conflictos_base - conflictos_actuales),
    }


def _clave_cromosoma(cromosoma: Cromosoma) -> tuple:
    """Clave hashable para cachear evaluaciones de cromosomas idénticos."""
    return tuple(
        (g["sala_idx"], g["bloque_inicio"], tuple(sorted(g["equipos_idx"])))
        for g in cromosoma
    )


def construir_metricas_gen(
    poblacion_ordenada: Poblacion,
    contexto: ContextoAG,
    conflictos_base: int,
) -> MetricasGen:
    """Construye el resumen estadístico y las agendas destacadas de una generación.

    Parámetros
    ----------
    poblacion_ordenada : Poblacion
        Población de la generación ordenada de mayor a menor fitness.
    contexto : ContextoAG
        Contexto del algoritmo con ``guardar_n`` y datos de entrada.
    conflictos_base : int
        Línea base de conflictos de la generación inicial.

    Retorna
    -------
    MetricasGen
        Métricas promedio y las ``n`` mejores y peores agendas de la generación.
    """
    total = len(poblacion_ordenada)
    n = min(contexto["entrada"]["ga_params"]["guardar_n"], total)

    mejores = [
        individuo_a_agenda(ind, contexto, conflictos_base)
        for ind in poblacion_ordenada[:n]
    ]
    # Se invierte para que peores[0] sea el individuo con menor fitness
    peores = [
        individuo_a_agenda(ind, contexto, conflictos_base)
        for ind in reversed(poblacion_ordenada[-n:])
    ]

    promedio_fitness = (
        sum(ind["fitness"] for ind in poblacion_ordenada) / total
    )
    promedio_cumplimiento = (
        sum(ind["evaluacion"]["cumplimiento_requisitos"] for ind in poblacion_ordenada)
        / total
    )
    porcentaje_ocupacion = (
        sum(ind["evaluacion"]["ocupacion_salas"] for ind in poblacion_ordenada)
        / total
    )
    tasa_satisfaccion = (
        sum(ind["evaluacion"]["tasa_satisfaccion_equipo"] for ind in poblacion_ordenada)
        / total
    )

    return {
        "mejores": mejores,
        "peores": peores,
        "promedio_fitness": promedio_fitness,
        "promedio_cumplimiento": promedio_cumplimiento,
        "porcentaje_ocupacion": porcentaje_ocupacion,
        "tasa_satisfaccion": tasa_satisfaccion,
    }


def ejecutar_algoritmo_genetico(
    entrada: Entrada,
    pesos: PesosPenalizacion,
    tam_torneo: int = 3,
    parada_temprana: bool = True,
    semilla: int | None = None,
    paciencia: int | None = 50,
) -> ReporteSalida:
    """Ejecuta el ciclo evolutivo completo de OptiSala.

    Parámetros
    ----------
    parada_temprana : bool, opcional
        Si es ``True``, se detiene al alcanzar la cota teórica de fitness
        (``contexto['cota_fitness']``) o tras ``paciencia`` generaciones
        sin mejorar el mejor fitness histórico.
    paciencia : int | None, opcional
        Generaciones sin mejora tolerables. ``None`` desactiva este criterio.

    Excepciones
    -----------
    ErrorValidacion
        Si la entrada o los hiperparámetros no son válidos.
    """
    validar_entrada(entrada)

    rng = random.Random(semilla)
    contexto = construir_contexto(entrada, pesos)
    params = entrada["ga_params"]
    tam_poblacion = params["population_size"]
    elite_size = params["elite_size"]

    cache: dict[tuple, Individuo] = {}

    def evaluar(cromosoma: Cromosoma) -> Individuo:
        clave = _clave_cromosoma(cromosoma)
        individuo = cache.get(clave)
        if individuo is None:
            individuo = evaluar_cromosoma(cromosoma, contexto)
            cache[clave] = individuo
        return individuo

    poblacion = inicializar_poblacion(contexto, rng)
    poblacion.sort(key=lambda ind: ind["fitness"], reverse=True)

    conflictos_base = round(
        sum(_contar_conflictos(ind) for ind in poblacion) / tam_poblacion
    )
    reporte: ReporteSalida = [construir_metricas_gen(poblacion, contexto, conflictos_base)]

    mejor_historico = poblacion[0]["fitness"]
    sin_mejora = 0

    for _ in range(params["max_gens"]):
        if parada_temprana:
            if mejor_historico >= contexto["cota_fitness"] * (1 - 1e-9):
                break
            if paciencia is not None and sin_mejora >= paciencia:
                break

        nueva_poblacion: Poblacion = list(poblacion[:elite_size])

        while len(nueva_poblacion) < tam_poblacion:
            padre_a = seleccion_torneo(poblacion, tam_torneo, rng)
            padre_b = seleccion_torneo(poblacion, tam_torneo, rng)
            crom_1, crom_2 = cruzar(padre_a, padre_b, contexto, rng)

            nueva_poblacion.append(evaluar(mutar(crom_1, contexto, rng)))
            if len(nueva_poblacion) < tam_poblacion:
                nueva_poblacion.append(evaluar(mutar(crom_2, contexto, rng)))

        poblacion = sorted(nueva_poblacion, key=lambda ind: ind["fitness"], reverse=True)
        reporte.append(construir_metricas_gen(poblacion, contexto, conflictos_base))

        if poblacion[0]["fitness"] > mejor_historico:
            mejor_historico = poblacion[0]["fitness"]
            sin_mejora = 0
        else:
            sin_mejora += 1

    return reporte
