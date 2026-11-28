from datetime import time
from typing import TypedDict

from model.entradas import EquipoCompartido, Sala


class Reunion(TypedDict):
    id: str
    hora_inicio: time
    hora_fin: time
    sala: Sala
    equipo_prestado: list[EquipoCompartido]


class Agenda(TypedDict):
    reuniones: list[Reunion]
    cumplimiento_requisitos: float
    fitness: float
    ocupacion_salas: float
    conflictos_resueltos: int


# FLUJO ESPERADO (simplificado)
# 1. El algoritmo hace lo suyo en una generación
# 2. El algoritmo saca los n peores y mejores, así como el promedio
# 3. El algoritmo los convierte en un objeto MetricasGen y lo añade en un arreglo de Salida
#TODO Definir los structs de lo que falta, lo que está marcado como bool
class MetricasGen(TypedDict):
    """
    Clase que representa las métricas obtenidas de UNA generación
    """

    mejores: list[Agenda]
    peores: list[Agenda]
    fitness: float
    promedio_cumplimiento: float
    porcentaje_ocupacion: float
    tasa_satisfaccion: float


# El propósito de guardar cada generación en un objeto propio es poder utilizar esto para
# la animación que se pide al final (si es que lo estoy planteando bien), iterando sobre el arreglo
# para hacer la animación
# Para tomar las mejores / la mejor agenda, se puede sacar de la última generación en vez de
# guardarse por aparte
type ReporteSalida = list[MetricasGen]
"""
Contiene las métricas generadas por todas las generaciones.
"""
