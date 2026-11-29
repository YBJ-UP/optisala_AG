from typing import TypedDict

from model.entradas import Entrada


class PesosPenalizacion(TypedDict):
    """Ponderaciones para las restricciones duras y blandas del fitness.

    Atributos
    ---------
    traslape_sala : float
        Penalización dura por cada par de reuniones que chocan en una sala.
    traslape_equipo : float
        Penalización dura por asignar el mismo equipo móvil simultáneamente.
    sobrecupo : float
        Penalización dura por exceder la capacidad máxima de la sala.
    fuera_de_horario : float
        Penalización dura por exceder el horario de cierre o la ventana
        horaria solicitada (antes_de / despues_de).
    incumplimiento_transicion : float
        Penalización por no respetar el margen de desalojo entre reuniones.
    equipo_faltante : float
        Penalización blanda por cada equipo requerido que no se cubrió.
    desperdicio_capacidad : float
        Penalización blanda por asignar grupos pequeños a salas muy grandes.
    tamano_preferido : float
        Penalización blanda por no coincidir con el tamaño de sala preferido.
    """

    traslape_sala: float
    traslape_equipo: float
    sobrecupo: float
    fuera_de_horario: float
    incumplimiento_transicion: float
    equipo_faltante: float
    desperdicio_capacidad: float
    tamano_preferido: float


class Gen(TypedDict):
    """Representa la asignación [Si, Hi, Ei] para un evento específico.

    La posición del gen dentro del cromosoma corresponde al mismo índice
    del evento dentro de ``Entrada['solicitudes']``.

    Atributos
    ---------
    sala_idx : int
        Índice de la sala asignada (Si) en ``Entrada['salas']``.
    bloque_inicio : int
        Bloque discreto de inicio (Hi), donde 0 corresponde a ``hora_inicio``.
    equipos_idx : set[int]
        Conjunto de índices del equipo móvil asignado (Ei) en
        ``Entrada['equipo_compartido']``. Vacío si no requiere equipo extra.
    """

    sala_idx: int
    bloque_inicio: int
    equipos_idx: set[int]


type Cromosoma = list[Gen]
"""Secuencia de genes que codifica una agenda completa."""


class DetalleEvaluacion(TypedDict):
    """Desglose de penalizaciones y métricas crudas de un individuo.

    Permite calcular el fitness y construir los reportes de ``Agenda`` y
    ``MetricasGen`` sin tener que reevaluar el cromosoma.

    Atributos
    ---------
    traslapes_sala : int
        Cantidad de choques de horario en una misma sala.
    traslapes_equipo : int
        Cantidad de choques de uso simultáneo de un mismo equipo móvil.
    infracciones_capacidad : int
        Cantidad de reuniones con más asistentes que el aforo de su sala.
    infracciones_horario : int
        Cantidad de reuniones fuera de jornada o de su ventana solicitada.
    infracciones_transicion : int
        Cantidad de pares consecutivos sin el margen mínimo de desalojo.
    equipos_faltantes : int
        Total de requerimientos de equipo no cubiertos en toda la agenda.
    desperdicio_capacidad : float
        Métrica acumulada de lugares vacíos innecesarios en las salas.
    tasa_satisfaccion_equipo : float
        Proporción de requerimientos de equipo cubiertos, en [0.0, 1.0].
    cumplimiento_requisitos : float
        Proporción global de requisitos cumplidos, en [0.0, 1.0].
    ocupacion_salas : float
        Proporción de uso de la capacidad instalada, en [0.0, 1.0].
    """

    traslapes_sala: int
    traslapes_equipo: int
    infracciones_capacidad: int
    infracciones_horario: int
    infracciones_transicion: int
    equipos_faltantes: int
    desperdicio_capacidad: float
    tasa_satisfaccion_equipo: float
    cumplimiento_requisitos: float
    ocupacion_salas: float


class Individuo(TypedDict):
    """Representa una solución candidata evaluada dentro de la población.

    Atributos
    ---------
    cromosoma : Cromosoma
        Codificación genética de la agenda.
    fitness : float
        Puntaje de aptitud calculado a partir de ``evaluacion``.
    evaluacion : DetalleEvaluacion
        Desglose de conflictos y métricas obtenido al evaluar el cromosoma.
    """

    cromosoma: Cromosoma
    fitness: float
    evaluacion: DetalleEvaluacion


type Poblacion = list[Individuo]
"""Conjunto de individuos que conforman una generación."""


class EventoDiscreto(TypedDict):
    """Versión preprocesada de un evento en unidades de bloques de tiempo.

    Atributos
    ---------
    idx_original : int
        Índice del evento en ``Entrada['solicitudes']``.
    duracion_bloques : int
        Cantidad de bloques consecutivos que dura el evento.
    bloque_min : int
        Primer bloque válido de inicio según ``hora_inicio`` y ``despues_de``.
    bloque_max : int
        Último bloque válido de inicio para no exceder ``hora_fin`` ni ``antes_de``.
    """

    idx_original: int
    duracion_bloques: int
    bloque_min: int
    bloque_max: int


class ContextoAG(TypedDict):
    """Datos precalculados una sola vez antes de iniciar la evolución.

    Atributos
    ---------
    entrada : Entrada
        Referencia a los datos originales del problema.
    pesos : PesosPenalizacion
        Pesos aplicados en la función de aptitud.
    total_bloques : int
        Número total de bloques disponibles en la jornada laboral.
    bloques_transicion : int
        Cantidad de bloques requeridos como margen entre reuniones.
    eventos_discretos : list[EventoDiscreto]
        Límites y duraciones precalculadas para cada solicitud.
    """

    entrada: Entrada
    pesos: PesosPenalizacion
    total_bloques: int
    bloques_transicion: int
    eventos_discretos: list[EventoDiscreto]
