from datetime import time
from typing import TypedDict

from model.entradas import EquipoCompartido, Sala


class Reunion(TypedDict):
    """Clase que representa una reunión ya agendada.

    Atributos
    ---------
    id : str
        Identificador único del evento que se agendó.
    hora_inicio : time
        Hora en la que el evento inicia.
    hora_fin : time
        Hora en la que el evento finaliza.
    sala : Sala
        Sala en la que el evento se agendó. Sirve para obtener el equipo fijo utilizado.
    equipo_prestado : list[EquipoCompartido]
        Listado del equipo de uso compartido utilizado en esta reunión.
    requisitos_cumplidos : float
        Porcentaje de los requisitos de la reunión que se cumplieron.
    """

    id: str
    hora_inicio: time
    hora_fin: time
    sala: Sala
    equipo_prestado: list[EquipoCompartido]
    requisitos_cumplidos: float


class Agenda(TypedDict):
    """Clase que representa una agenda generada por el algoritmo.

    Atributos
    ---------
    reuniones : list[Reunion]
        Reuniones acomodadas por el algoritmo.
    cumplimiento_requisitos : float
        Porcentaje que indica cuántos de los requisitos se cumplieron. Valor en [0.0, 1.0].
        Se calcula a partir del porcentaje de requisitos_cumplidos por cada sala
    fitness : float
        Aptitud de la agenda.
    ocupacion_salas : float
        Porcentaje de las salas que se utilizan. Valor en [0.0, 1.0].
    conflictos : int
        Cantidad de conflictos de horarios en la agenda.
        Se compara la cantidad de conflictos de la primera generación con la de la última para
        calcular los conflictos resueltos
    """

    reuniones: list[Reunion] # Uso de list para asegurar que no hayan repetidos
    cumplimiento_requisitos: float
    fitness: float
    ocupacion_salas: float
    conflictos: int
    conflictos_resueltos: int


# FLUJO ESPERADO (simplificado)
# 1. El algoritmo hace lo suyo en una generación
# 2. El algoritmo saca los n peores y mejores, así como el promedio
# 3. El algoritmo los convierte en un objeto MetricasGen y lo añade en un arreglo de Salida
class MetricasGen(TypedDict):
    """Clase que representa las métricas obtenidas de UNA generación.

    Esta clase almacena las n mejores y peores agendas. El valor de n se define en los datos de
    entrada dentro de ParametrosAG como guardar_n.

    Atributos
    ---------
    mejores : list[Agenda]
        Guarda las mejores n agendas.
    peores : list[Agenda]
        Guarda las peores n agendas.
    promedio_fitness : float
        El promedio de la aptitud de todas las agendas generadas.
    promedio_cumplimiento : float
        Promedio de cumplimiento_requisitos de todas las agendas generadas. Valor en [0.0, 1.0].
    porcentaje_ocupacion : float
        Promedio del porcentaje de ocupación de salas. Valor en [0.0, 1.0].
    tasa_satisfaccion : float
        Tasa de satisfacción de los requerimientos de equipo de cada evento. Valor en [0.0, 1.0].
    """

    mejores: list[Agenda]
    peores: list[Agenda]
    promedio_fitness: float
    promedio_cumplimiento: float
    porcentaje_ocupacion: float
    tasa_satisfaccion: float


# El propósito de guardar cada generación en un objeto propio es poder utilizar esto para
# la animación que se pide al final (si es que lo estoy planteando bien), iterando sobre el arreglo
# para hacer la animación
# Para tomar las mejores / la mejor agenda, se puede sacar de la última generación en vez de
# guardarse por aparte
type ReporteSalida = list[MetricasGen]
"""Contiene las métricas generadas por todas las generaciones. """
