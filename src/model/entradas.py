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
    PIZARRON = "Pizarrón"


class Sala(TypedDict):
    """
    Clase que representa una sala dentro del espacio

    ATRIBUTOS
    ---
    id: str
        Identificador de la sala
    tamano: RoomSize
        Tamaño de la sala
    capacidad_maxima: int
        Cantidad máxima de personas que puede albergar
    equipo: list[Equipo]
        Lista del equipo con el que dispone la sala
    """
    id: str
    tamano: RoomSize
    capacidad_maxima: int
    equipo: list[Equipo]


class RequerimientosEvento(TypedDict):
    """
    Indica los requerimientos definidos por los organizadores de cada evento

    ATRIBUTOS
    ---
    tamano_sala: RoomSize
        Especifica el tamaño de sala preferido
    antes_de: time, opcional
        Especifica una hora límite para la realización de la reunión.
        Si no se especifica una hora, el evento se podrá asignar a cualquier hora del día
    equipo: list[Equipo]
        Lista del equipo requerido para el evento
    """

    tamano_sala: RoomSize
    antes_de: time | None
    equipo: list[Equipo]


class Evento(TypedDict):
    """
    Clase que representa un evento

    ATRIBUTOS
    ---
    id: str
        Identificador del evento
    personas: int
        Cantidad de asistentes para el evento
    duracion: time
        Duración del evento
    requerimientos: RequerimientosEvento
        Conjunto de requerimientos del evento
    """

    id: str
    personas: int
    duracion: time
    requerimientos: RequerimientosEvento


class GAParams(TypedDict):
    """Parámetros requeridos para el funcionamiento del algoritmo

    ATRIBUTOS
    ---
    population_size: int
        Tamaño de la población que generará el algoritmo
    max_gens: int
        Número máximo de generaciones hechas por el algoritmo
    cross_chance: float
        Probabilidad de cruce entre genes.
        Debe de ser un valor entre 0.0 y 1.0
    mut_chance:float
        Probabilidad de mutación.
        Debe de ser un valor entre 0.0 y 1.0
    mut_chance:float
        Probabilidad de que ocurra una mutación.
        Debe de ser un valor entre 0.0 y 1.0
    mut_chance:float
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
    ga_params: GAParams
        Contiene los hiperparámetros del algoritmo genético
    hora_inicio: time
        Hora en la que abre el espacio.
        Un evento no puede ser asignado antes de esta hora
    hora_fin: time
        Hora en la que cierra el espacio.
        Un evento no puede ser asignado si ocurre o acaba después de esta hora
    t_reunion: time
        Tiempo de espera entre cada reunión
    """

    solicitudes: list[Evento]
    salas: list[Sala]
    equipo_compartido: list[Equipo]
    ga_params: GAParams
    t_reunion: time
    hora_inicio: time
    hora_fin: time
