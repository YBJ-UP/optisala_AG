import math
from datetime import time, timedelta

from model.algoritmo import ContextoAG, EventoDiscreto, PesosPenalizacion
from model.entradas import Entrada
from parser.parseo import hora_a_timedelta


def construir_contexto(
    entrada: Entrada,
    pesos: PesosPenalizacion,
) -> ContextoAG:
    """Preprocesa los datos de entrada y construye el contexto del algoritmo.

    Convierte las horas y duraciones continuas en bloques discretos de tiempo
    y precalcula el rango válido ``[bloque_min, bloque_max]`` de inicio para
    cada evento solicitado.

    Parámetros
    ----------
    entrada : Entrada
        Datos originales del problema (salas, solicitudes y horarios).
    pesos : PesosPenalizacion
        Ponderaciones para las penalizaciones duras y blandas del fitness.

    Retorna
    -------
    ContextoAG
        Estructura con todos los parámetros discretizados listos para iniciar
        la evolución.

    Excepciones
    -----------
    ValueError
        Si la jornada, la duración de bloque o el tiempo de transición son
        inválidos, si no hay salas disponibles, o si algún evento tiene una
        ventana horaria imposible de cumplir.
    """
    if not entrada["salas"]:
        raise ValueError("Debe existir al menos una sala en la entrada.")

    duracion_bloque = entrada["duracion_bloque"]
    if duracion_bloque <= timedelta(0):
        raise ValueError("La duración del bloque debe ser mayor a cero.")

    if entrada["t_reunion"] < timedelta(0):
        raise ValueError("El tiempo entre reuniones no puede ser negativo.")

    inicio_td = hora_a_timedelta(entrada["hora_inicio"])
    fin_td = hora_a_timedelta(entrada["hora_fin"])
    jornada = fin_td - inicio_td

    if jornada <= timedelta(0):
        raise ValueError("hora_fin debe ser posterior a hora_inicio.")

    # Piso (//) para no exceder la hora de cierre del coworking
    total_bloques = jornada // duracion_bloque
    if total_bloques == 0:
        raise ValueError("La jornada es más corta que un bloque de tiempo.")

    # Techo (ceil) para garantizar siempre al menos el margen mínimo requerido
    bloques_transicion = math.ceil(entrada["t_reunion"] / duracion_bloque)

    eventos_discretos: list[EventoDiscreto] = []

    for idx, evento in enumerate(entrada["solicitudes"]):
        if evento["duracion"] <= timedelta(0):
            raise ValueError(
                f"El evento '{evento['id']}' tiene una duración inválida."
            )

        # Techo para que el evento quepa completo dentro de sus bloques
        duracion_bloques = math.ceil(evento["duracion"] / duracion_bloque)
        req = evento["requerimientos"]

        # 1. Cálculo de bloque_min (límite inferior según hora_inicio y despues_de)
        despues_de = req["despues_de"]
        if despues_de is None or despues_de <= entrada["hora_inicio"]:
            bloque_min = 0
        else:
            offset_min = hora_a_timedelta(despues_de) - inicio_td
            # Techo: no puede iniciar antes de despues_de
            bloque_min = math.ceil(offset_min / duracion_bloque)

        # 2. Cálculo de bloque_max (límite superior según hora_fin y antes_de)
        antes_de = req["antes_de"]
        if antes_de is None or antes_de >= entrada["hora_fin"]:
            limite_fin_bloques = total_bloques
        else:
            offset_max = hora_a_timedelta(antes_de) - inicio_td
            # Piso: no puede terminar después de antes_de
            limite_fin_bloques = offset_max // duracion_bloque

        # El último bloque válido de inicio es aquel que termina justo en el límite
        bloque_max = limite_fin_bloques - duracion_bloques

        if bloque_min > bloque_max or bloque_max < 0:
            raise ValueError(
                f"El evento '{evento['id']}' no cabe en su ventana horaria "
                f"(bloque_min={bloque_min}, bloque_max={bloque_max})."
            )

        eventos_discretos.append(
            {
                "idx_original": idx,
                "duracion_bloques": duracion_bloques,
                "bloque_min": bloque_min,
                "bloque_max": bloque_max,
            }
        )

    return {
        "entrada": entrada,
        "pesos": pesos,
        "total_bloques": total_bloques,
        "bloques_transicion": bloques_transicion,
        "eventos_discretos": eventos_discretos,
    }
