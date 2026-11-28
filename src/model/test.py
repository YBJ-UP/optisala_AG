from typing import TypedDict
from datetime import time
from enum import Enum

class RoomSize(Enum):
    SMALL = 'S'
    MEDIUM = 'M'
    LARGE = 'L'

class Equipo(Enum):
    """ Catálogo de equipo que puede usarse.

    Se utiliza para la definición del equipo que posee una sala, el equipo de uso compartido y
    la definición de requerimientos de equipo por evento
    """
    PROYECTOR = "Proyector"
    MICROFONO = "Microfono"
    BOCINAS = "Bocinas"
    PANTALLA = "Pantalla"


class RequerimientosEvento(TypedDict):
    tamano_sala: RoomSize
    antes_de: time | None
    equipo: list[Equipo]


class Evento(TypedDict):
    id: str
    personas: int
    duracion: time
    requerimientos: RequerimientosEvento


class TimeParams(TypedDict):
    hora_inicio: time
    hora_fin: time
    t_descanso: time


class GAParams(TypedDict):
    """Parámetros requeridos para el funcionamiento del algoritmo

    ATRIBUTOS
    ---
    population_size: int
        Tamaño de la población que generará el algoritmo
    max_gens: int
        Número máximo de generaciones hechas por el algoritmo
    cross_chance: float
        Probabilidad de cruce entre genes
    mut_chance:float
        Probabilidad de mutación
    elite_size: int
        Tamaño de la élite
    """

    population_size: int
    max_gens: int
    cross_chance: float
    mut_chance: float
    elite_size: int


class Entrada(TypedDict):
    """Parámetros de entrada que recibe el algoritmo genético.

    Estos parámetros se obtienen al combinar todo los datos especificados por separado.

    ATRIBUTOS
    ---
    solicitudes: list[Evento]
        Contiene las solicitudes para el uso del espacio que se realizaron
    salas: list[Sala]
        Contiene la totalidad de las salas disponibles en el espacio
    equipo_compartido: list[Equipo]
        Contiene la totalidad del equipo de uso compartido del espacio
    time_settings: TimeParams
        Contiene las opciones de tiempos del espacio
    ga_params: GAParams
        Contiene los hiperparámetros del algoritmo genético
    """

    solicitudes: list[Evento]
    salas: list[bool] #TODO Definir struct de habitaciones
    equipo_compartido: list[Equipo]
    t_reunion: time
    """Tiempo de espera entre reuniones."""
    hora_inicio: time
    """
    Hora en la que se inicia la jornada laboral.
    Un evento no puede ser agendado antes de esta hora.
    """

    hora_fin: time
    """
    Hora en la que se acaba la jornada laboral.
    Un evento no puede ser agendado después de esta hora ni si acaba después de esta.
    """

    ga_params: GAParams
