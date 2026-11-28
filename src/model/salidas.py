from typing import TypedDict


# FLUJO ESPERADO (simplificado)
# 1. El algoritmo hace lo suyo en una generación
# 2. El algoritmo saca los n peores y mejores, así como el promedio
# 3. El algoritmo los convierte en un objeto MetricasGen y lo añade en un arreglo de Salida
#TODO Definir los structs de lo que falta, lo que está marcado como bool
class MetricasGen(TypedDict):
    """
    Clase que representa las métricas obtenidas de UNA generación
    """

    mejores: list[bool]
    peores: list[bool]
    promedio: bool


class Agenda(TypedDict):
    boo: bool


# El propósito de guardar cada generación en un objeto propio es poder utilizar esto para
# la animación que se pide al final (si es que lo estoy planteando bien), iterando sobre el arreglo
# para hacer la animación
class Salida(TypedDict):
    """
    Clase que contiene las métricas generadas por cada generación

    Atributos
    ---------
    metricas : list[MetricasGen]
        La totalidad de las métricas generadas por cada generación
    agenda : #TODO
        La mejor agenda seleccionada por el algoritmo
    cumplimiento_requisitos : #TODO
    """

    metricas: list[MetricasGen]
    agenda: bool
    cumplimiento_requisitos: bool
