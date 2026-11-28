from typing import TypedDict

class Equipo(TypedDict): # Equipo FIJO de una sala, NO puede reubicarse
    id: str
    nombre: str

class EquipoCompartido(Equipo): # Equipo COMPARTIDO entre salas, se puede reubicar, NO puede usarse
                                # por más de una sala a la vez
    utilizado: bool

class Evento(TypedDict):
    id: str
    personas: int
    requerimientos: str #TODO Definir un struct de requerimientos

class Entrada(TypedDict):
    solicitudes: list[Evento]
    salas: list[bool] #TODO Definir struct de habitaciones
    equipo_compartido: list[EquipoCompartido]
    t_reunion: int
    """Tiempo de espera entre reuniones, se describe en MINUTOS"""
    hora_inicio: int
    """
    Hora en la que se inicia la jornada laboral. Un evento no puede ser agendado antes de esta hora.

    Es una hora en el formato de 24 horas (No he buscado cómo poner horas reales).
    """
    hora_fin: int
    """
    Hora en la que se acaba la jornada laboral.
    Un evento no puede ser agendado después de esta hora ni si acaba después de esta.

    Es una hora en el formato de 24 horas (No he buscado cómo poner horas reales).
    """
