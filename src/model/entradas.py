from typing import TypedDict
from datetime import time, timedelta
from enum import Enum

class TamanoSala(Enum):
    SMALL = 10
    MEDIUM = 25
    LARGE = 50

class Equipo(Enum):
    """Catálogo de equipo que puede usarse.

    Se utiliza para la definición del equipo que posee una sala, el equipo de uso compartido y
    la definición de requerimientos de equipo por evento.
    """

    PROYECTOR = "Proyector"
    MICROFONO = "Micrófono"
    BOCINAS = "Bocinas"
    PANTALLA = "Pantalla"
    PIZARRON = "Pizarrón"


class EquipoCompartido(TypedDict):
    """
    Clase que representa un equipo de uso compartido que puede ser asignado a una sala.

    Un equipo compartido solamente puede ser asignado a una sala a la vez.

    Atributos
    ---------
    id : str
        Identificador del equipo.
    equipo : Equipo
        Categoría del equipo según el catálogo de Equipo.
    """

    id: str
    equipo: Equipo


class Sala(TypedDict):
    """Clase que representa una sala dentro del espacio.

    Atributos
    ---------
    id : str
        Identificador de la sala.
    tamano: TamanoSala
        Tamaño de la sala.
    equipo: set[Equipo]
        Conjunto del equipo con el que dispone la sala.
    """
    id: str
    tamano: TamanoSala
    equipo: set[Equipo]


class RequerimientosEvento(TypedDict):
    """Indica los requerimientos definidos por los organizadores de cada evento.

    Atributos
    ---------
    tamano_sala : TamanoSala
        Especifica el tamaño de sala preferido.
    antes_de : time, opcional
        Especifica una hora después de la cual un evento NO puede terminar.
        Si no se especifica, el evento podrá terminar a cualquier hora del día.
        Si se le da el valor time(hour=18,minute=30,second=0), una reunión no puede acabar
        después de las 18:30.
    despues_de : time, opcional
        Especifica una hora antes de la cual una reunión NO puede empezar.
        Si no se especifica, el evento podrá asignarse a cualquier hora del día dentro del
        horario de trabajo del espacio.
    equipo : set[Equipo]
        Lista del equipo requerido para el evento.
    """

    tamano_sala: TamanoSala
    antes_de: time | None
    despues_de: time | None
    equipo: set[Equipo]


class Evento(TypedDict):
    """Clase que representa un evento.

    Atributos
    ---------
    id : str
        Identificador del evento.
    personas : int
        Cantidad de asistentes para el evento.
    duracion : timedelta
        Duración del evento.
    requerimientos : RequerimientosEvento
        Conjunto de requerimientos del evento.
    """

    id: str
    personas: int
    duracion: timedelta
    requerimientos: RequerimientosEvento


class ParametrosAG(TypedDict):
    """Parámetros requeridos para el funcionamiento del algoritmo.

    Atributos
    ---------
    population_size : int
        Tamaño de la población que generará el algoritmo.
    max_gens : int
        Número máximo de generaciones hechas por el algoritmo.
    cross_chance : float
        Probabilidad de cruce entre genes. En el rango [0.0, 1.0].
    mut_chance : float
        Probabilidad de mutación. En el rango [0.0, 1.0].
    elite_size : int
        Cantidad de mejores individuos preservados.
    guardar_n : int
        Cantidad de agendas guardadas por la métrica de generación.
    """

    population_size: int
    max_gens: int
    cross_chance: float
    mut_chance: float
    elite_size: int
    guardar_n: int


class Entrada(TypedDict):
    """Parámetros de entrada que recibe el algoritmo genético.

    Estos parámetros se obtienen al combinar todo los datos especificados por separado.

    Atributos
    ---------
    solicitudes : list[Evento]
        Contiene las solicitudes para el uso del espacio que se realizaron.
    salas : list[Sala]
        Contiene la totalidad de las salas disponibles en el espacio.
    equipo_compartido : list[EquipoCompartido]
        Contiene la totalidad del equipo de uso compartido del espacio.
    ga_params : ParametrosAG
        Contiene los hiperparámetros del algoritmo genético.
    t_reunion : timedelta
        Tiempo de espera entre cada reunión.
    duracion_bloque : timedelta
        Duración de cada bloque de tiempo. Las reuniones se separan por el intervalo de tiempo
        definido aquí.
    hora_inicio : time
        Hora en la que abre el espacio.
        Un evento no puede ser asignado antes de esta hora.
    hora_fin : time
        Hora en la que cierra el espacio.
        Un evento no puede ser asignado si ocurre o acaba después de esta hora.
    """

    solicitudes: list[Evento]
    salas: list[Sala]
    equipo_compartido: list[EquipoCompartido]
    ga_params: ParametrosAG
    t_reunion: timedelta
    duracion_bloque: timedelta
    hora_inicio: time
    hora_fin: time
