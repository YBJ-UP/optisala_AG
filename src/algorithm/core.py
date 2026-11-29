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
)
from model.entradas import Entrada
from model.salidas import Agenda, MetricasGen, ReporteSalida, Reunion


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

    reuniones: list[Reunion] = []
    for gen, evento in zip(individuo["cromosoma"], entrada["solicitudes"]):
        hora_inicio = _bloque_a_hora(
            entrada["hora_inicio"],
            gen["bloque_inicio"],
            duracion_bloque,
        )
        hora_fin = _sumar_duracion(hora_inicio, evento["duracion"])
        equipo_prestado = [
            equipo_compartido[idx] for idx in sorted(gen["equipos_idx"])
        ]

        reuniones.append(
            {
                "id": evento["id"],
                "hora_inicio": hora_inicio,
                "hora_fin": hora_fin,
                "sala": salas[gen["sala_idx"]],
                "equipo_prestado": equipo_prestado,
                "requisitos_cumplidos": 0.0 #TODO Añadir medición de requisitos_cumplidos
            }
        )

    reuniones.sort(key=lambda r: (r["hora_inicio"], r["sala"]["id"]))

    ev = individuo["evaluacion"]
    conflictos_actuales = _contar_conflictos(individuo)
    conflictos_resueltos = max(0, conflictos_base - conflictos_actuales)

    return {
        "reuniones": reuniones,
        "cumplimiento_requisitos": ev["cumplimiento_requisitos"],
        "fitness": individuo["fitness"],
        "ocupacion_salas": ev["ocupacion_salas"],
        "conflictos": conflictos_resueltos,
    }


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


def _validar_hiperparametros(entrada: Entrada) -> None:
    """Valida que los hiperparámetros del AG sean coherentes antes de ejecutar.

    Parámetros
    ----------
    entrada : Entrada
        Datos de entrada que contienen ``ga_params``.

    Excepciones
    -----------
    ValueError
        Si algún hiperparámetro está fuera de su rango válido.
    """
    params = entrada["ga_params"]
    if params["population_size"] < 2:
        raise ValueError("population_size debe ser al menos 2.")
    if params["max_gens"] < 1:
        raise ValueError("max_gens debe ser al menos 1.")
    if not (0.0 <= params["cross_chance"] <= 1.0):
        raise ValueError("cross_chance debe estar en [0.0, 1.0].")
    if not (0.0 <= params["mut_chance"] <= 1.0):
        raise ValueError("mut_chance debe estar en [0.0, 1.0].")
    if not (0 <= params["elite_size"] < params["population_size"]):
        raise ValueError(
            "elite_size debe estar en [0, population_size - 1]."
        )
    if params["guardar_n"] < 1:
        raise ValueError("guardar_n debe ser al menos 1.")


def ejecutar_algoritmo_genetico(
    entrada: Entrada,
    pesos: PesosPenalizacion,
    tam_torneo: int = 3,
    parada_temprana: bool = True,
    semilla: int | None = None,
) -> ReporteSalida:
    """Ejecuta el ciclo evolutivo completo de OptiSala.

    Genera la población inicial (generación 0) y ejecuta hasta ``max_gens``
    generaciones aplicando elitismo, selección por torneo, cruce uniforme y
    mutación por gen.

    Parámetros
    ----------
    entrada : Entrada
        Catálogo de salas, solicitudes de eventos, horarios e hiperparámetros.
    pesos : PesosPenalizacion
        Ponderaciones de las penalizaciones duras y blandas del fitness.
    tam_torneo : int, opcional
        Número de competidores en la selección por torneo. Por defecto es 3.
    parada_temprana : bool, opcional
        Si es ``True``, detiene el algoritmo al alcanzar ``fitness == 1.0``
        (agenda sin penalizaciones). Por defecto es ``True``.
    semilla : int, opcional
        Semilla aleatoria para reproducir resultados idénticos en pruebas.

    Retorna
    -------
    ReporteSalida
        Lista de ``MetricasGen`` desde la generación 0 hasta la generación
        final. La mejor agenda global está en ``reporte[-1]['mejores'][0]``.
    """
    _validar_hiperparametros(entrada)

    rng = random.Random(semilla)
    contexto = construir_contexto(entrada, pesos)
    params = entrada["ga_params"]
    tam_poblacion = params["population_size"]
    elite_size = params["elite_size"]

    # Generación 0: población inicial
    poblacion = inicializar_poblacion(contexto, rng)
    poblacion.sort(key=lambda ind: ind["fitness"], reverse=True)

    # Línea base de conflictos promedio en la generación 0
    conflictos_base = round(
        sum(_contar_conflictos(ind) for ind in poblacion) / tam_poblacion
    )

    reporte: ReporteSalida = [
        construir_metricas_gen(poblacion, contexto, conflictos_base)
    ]

    for _ in range(params["max_gens"]):
        if parada_temprana and poblacion[0]["fitness"] >= 1.0:
            break

        # 1. Elitismo: los mejores individuos pasan intactos
        nueva_poblacion: Poblacion = list(poblacion[:elite_size])

        # 2. Reproducción hasta completar population_size
        while len(nueva_poblacion) < tam_poblacion:
            padre_a = seleccion_torneo(poblacion, tam_torneo, rng)
            padre_b = seleccion_torneo(poblacion, tam_torneo, rng)

            crom_hijo_1, crom_hijo_2 = cruzar(padre_a, padre_b, contexto, rng)

            crom_hijo_1 = mutar(crom_hijo_1, contexto, rng)
            nueva_poblacion.append(evaluar_cromosoma(crom_hijo_1, contexto))

            # Evita exceder tam_poblacion cuando (tam_poblacion - elite_size) es impar
            if len(nueva_poblacion) < tam_poblacion:
                crom_hijo_2 = mutar(crom_hijo_2, contexto, rng)
                nueva_poblacion.append(evaluar_cromosoma(crom_hijo_2, contexto))

        poblacion = sorted(
            nueva_poblacion,
            key=lambda ind: ind["fitness"],
            reverse=True,
        )
        reporte.append(
            construir_metricas_gen(poblacion, contexto, conflictos_base)
        )

    return reporte
