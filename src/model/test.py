from typing import TypedDict
from datetime import time
from enum import Enum

class RoomSize(Enum):
    SMALL = 'S'
    MEDIUM = 'M'
    LARGE = 'L'

class Equipo(TypedDict):
    """
    Equipo fijo de una sala, no se puede reubicar.
    También se utiliza para el listado de requerimientos de un evento
    """
    id: str
    nombre: str


class EquipoCompartido(Equipo):
    """
    Equipo compartido entre salas, se puede reubicar.
    No puede ser utilizado por más de un evento de manera simultánea
    """
    utilizado: bool


class RequerimientosEvento(TypedDict):
    tamano_sala: RoomSize
    antes_de: time | None
    equipo: list[Equipo]


class Evento(TypedDict):
    id: str
    personas: int
    requerimientos: RequerimientosEvento

class GAParams(TypedDict):
    """
    Parámetros requeridos para el funcionamiento del algoritmo
    """
    population_size: int
    """Tamaño de la pobñación que generará el algoritmo"""
    max_gens: int
    """Número máximo de generaciones hechas por el algoritmo"""
    cross_chance: float
    """Probabilidad de cruce entre genes"""
    mut_chance: float
    """Probabilidad de mutación"""
    elite_size: int
    """Tamaño de la élite"""


class Entrada(TypedDict):
    solicitudes: list[Evento]
    salas: list[bool] #TODO Definir struct de habitaciones
    equipo_compartido: list[EquipoCompartido]
    t_reunion: time
    """Tiempo de espera entre reuniones."""
    hora_inicio: time
    """
    Hora en la que se inicia la jornada laboral. Un evento no puede ser agendado antes de esta hora.
    """
    hora_fin: time
    """
    Hora en la que se acaba la jornada laboral.
    Un evento no puede ser agendado después de esta hora ni si acaba después de esta.
    """
    ga_params: GAParams
