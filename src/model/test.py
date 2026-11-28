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
    eventos: list[Evento]
    salas: list[bool] #TODO Definir struct de habitaciones
    equipo_compartido: list[EquipoCompartido]
