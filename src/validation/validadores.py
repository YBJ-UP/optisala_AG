from collections.abc import Mapping, Sequence
from datetime import time, timedelta
import math
from typing import Any, cast
from model.algoritmo import PesosPenalizacion, PESOS_DUROS

from model.entradas import (
    Entrada,
    EquipoCompartido,
    Evento,
    ParametrosAG,
    Sala,
)
from utils.tiempo import ventana_bloques


class ErrorValidacion(Exception):
    """Excepción que agrupa múltiples errores de validación de negocio."""

    def __init__(self, errores: list[str]) -> None:
        self.errores = errores
        mensaje = "Se encontraron errores de validación:\n- " + "\n- ".join(errores)
        super().__init__(mensaje)


# Validadores de primitivos
def _segundos_del_dia(t: time) -> int:
    """Convierte un objeto time a segundos transcurridos desde las 00:00:00."""
    return t.hour * 3600 + t.minute * 60 + t.second


def validar_texto_no_vacio(valor: str, campo: str, errores: list[str]) -> None:
    if not isinstance(valor, str) or not valor.strip():
        errores.append(f"El campo '{campo}' no puede estar vacío.")


def validar_numero_positivo(
    valor: int | float, campo: str, errores: list[str], permitir_cero: bool = False
) -> None:
    if not math.isfinite(valor):
        errores.append(f"'{campo}' debe ser un número finito (recibido: {valor}).")
    elif permitir_cero and valor < 0:
        errores.append(f"'{campo}' debe ser mayor o igual a 0 (recibido: {valor}).")
    elif not permitir_cero and valor <= 0:
        errores.append(f"'{campo}' debe ser mayor a 0 (recibido: {valor}).")


def validar_rango(
    valor: int | float,
    minimo: int | float,
    maximo: int | float,
    campo: str,
    errores: list[str],
) -> None:
    if not math.isfinite(valor) or not (minimo <= valor <= maximo):
        errores.append(
            f"'{campo}' debe ser un número finito entre {minimo} y {maximo} (recibido: {valor})."
        )


def validar_ids_unicos(
    elementos: Sequence[Mapping[str, Any]], nombre_coleccion: str, errores: list[str]
) -> None:
    """Verifica que no existan identificadores duplicados en una lista de registros."""
    vistos: set[str] = set()
    for item in elementos:
        raw_id = item.get("id")
        if not isinstance(raw_id, str):
            continue
        item_id = raw_id.strip()
        if item_id in vistos:
            errores.append(f"ID duplicado '{item_id}' en {nombre_coleccion}.")
        vistos.add(item_id)


# Validadores específicos
def validar_sala(sala: Sala, errores: list[str]) -> None:
    prefijo = f"Sala '{sala.get('id', 'SIN_ID')}'"
    validar_texto_no_vacio(sala["id"], f"{prefijo} -> id", errores)


def validar_equipo_compartido(item: EquipoCompartido, errores: list[str]) -> None:
    validar_texto_no_vacio(item["id"], "EquipoCompartido -> id", errores)


def validar_parametros_ag(params: ParametrosAG, errores: list[str]) -> None:
    validar_rango(params["population_size"], 2, 100_000, "ga_params.population_size", errores)
    validar_numero_positivo(params["max_gens"], "ga_params.max_gens", errores)
    validar_rango(params["cross_chance"], 0.0, 1.0, "ga_params.cross_chance", errores)
    validar_rango(params["mut_chance"], 0.0, 1.0, "ga_params.mut_chance", errores)
    validar_rango(
        params["elite_size"],
        1,
        max(1, params["population_size"] - 1),
        "ga_params.elite_size",
        errores,
    )
    validar_rango(
        params["guardar_n"],
        1,
        params["population_size"],
        "ga_params.guardar_n",
        errores,
    )



def validar_evento(
    evento: Evento,
    hora_inicio_espacio: time,
    hora_fin_espacio: time,
    duracion_bloque: timedelta,
    capacidad_max_global: int,
    errores: list[str],
) -> None:
    prefijo = f"Evento '{evento.get('id', 'SIN_ID')}'"
    req = evento["requerimientos"]

    validar_texto_no_vacio(evento["id"], f"{prefijo} -> id", errores)
    validar_numero_positivo(evento["personas"], f"{prefijo} -> personas", errores)

    duracion_seg = int(evento["duracion"].total_seconds())
    if duracion_seg <= 0:
        errores.append(f"{prefijo}: la duración debe ser mayor a 0 minutos.")

    if capacidad_max_global > 0 and evento["personas"] > capacidad_max_global:
        errores.append(
            f"{prefijo}: requiere {evento['personas']} personas, pero la sala más grande "
            f"solo admite {capacidad_max_global}."
        )

    if req["despues_de"] and req["antes_de"] and req["despues_de"] >= req["antes_de"]:
        errores.append(
            f"{prefijo}: 'despues_de' ({req['despues_de']}) debe ser menor que "
            f"'antes_de' ({req['antes_de']})."
        )
        return

    # Misma discretización que usa el algoritmo
    if hora_inicio_espacio < hora_fin_espacio and duracion_bloque > timedelta(0) and duracion_seg > 0:
        _, b_min, b_max = ventana_bloques(
            hora_inicio_espacio, hora_fin_espacio, duracion_bloque,
            evento["duracion"], req["despues_de"], req["antes_de"],
        )
        if b_min > b_max or b_max < 0:
            errores.append(
                f"{prefijo}: la duración ({duracion_seg // 60} min, redondeada a bloques de "
                f"{int(duracion_bloque.total_seconds()) // 60} min) no cabe en la ventana "
                f"horaria disponible del evento."
            )


def validar_entrada(entrada: Entrada, modo_borrador: bool = False) -> None:
    """
    Valida toda la estructura Entrada.

    Parámetros
    ----------
    entrada : Entrada
        Objeto ya parseado con tipos nativos de Python.
    modo_borrador : bool
        Si es True, permite listas vacías de salas o solicitudes (útil mientras
        el usuario captura datos parcialmente desde Tkinter).
    """
    errores: list[str] = []

    duracion_bloque_seg = int(entrada["duracion_bloque"].total_seconds())
    t_reunion_seg = int(entrada["t_reunion"].total_seconds())

    validar_numero_positivo(duracion_bloque_seg, "duracion_bloque", errores)
    validar_numero_positivo(t_reunion_seg, "t_reunion", errores, permitir_cero=True)

    # 1. Horario general y relación con bloques/transición
    if entrada["hora_inicio"] >= entrada["hora_fin"]:
        errores.append(
            f"'hora_inicio' ({entrada['hora_inicio']}) debe ser anterior a "
            f"'hora_fin' ({entrada['hora_fin']})."
        )
    else:
        jornada_seg = _segundos_del_dia(entrada["hora_fin"]) - _segundos_del_dia(
            entrada["hora_inicio"]
        )
        if duracion_bloque_seg > 0 and duracion_bloque_seg > jornada_seg:
            errores.append(
                "'duracion_bloque' no puede ser mayor que la duración de la jornada "
                f"({jornada_seg // 60} min)."
            )
        if t_reunion_seg >= jornada_seg:
            errores.append(
                "'t_reunion' debe ser menor que la duración de la jornada "
                f"({jornada_seg // 60} min)."
            )

    # 2. Parámetros del Algoritmo Genético
    validar_parametros_ag(entrada["ga_params"], errores)

    # 3. Colecciones e IDs únicos
    if not modo_borrador:
        if not entrada["salas"]:
            errores.append("Debe haber al menos una sala registrada.")
        if not entrada["solicitudes"]:
            errores.append("Debe haber al menos una solicitud de evento.")

    validar_ids_unicos(entrada["salas"], "salas", errores)
    validar_ids_unicos(entrada["equipo_compartido"], "equipo_compartido", errores)
    validar_ids_unicos(entrada["solicitudes"], "solicitudes", errores)

    # 4. Validación individual de cada entidad
    for sala in entrada["salas"]:
        validar_sala(sala, errores)

    for eq in entrada["equipo_compartido"]:
        validar_equipo_compartido(eq, errores)

    capacidad_max_global = max(
        (s["tamano"].value for s in entrada["salas"]), default=0
    )
    for evento in entrada["solicitudes"]:
        validar_evento(
            evento,
            hora_inicio_espacio=entrada["hora_inicio"],
            hora_fin_espacio=entrada["hora_fin"],
            duracion_bloque=entrada["duracion_bloque"],
            capacidad_max_global=capacidad_max_global,
            errores=errores,
        )

    if errores:
        raise ErrorValidacion(errores)


def validar_pesos(pesos: PesosPenalizacion) -> None:
    """Valida los pesos de penalización del fitness.

    Cada peso debe ser un número finito mayor o igual a 0, y al menos un peso de
    restricción dura debe ser mayor a 0 (si todos fueran 0, los conflictos no costarían nada).
    """
    errores: list[str] = []
    valores = cast(Mapping[str, float], pesos)

    for nombre, valor in valores.items():
        if not math.isfinite(valor) or valor < 0:
            errores.append(
                f"El peso '{nombre}' debe ser un número finito mayor o igual a 0 "
                f"(recibido: {valor})."
            )

    if not any(valores[n] > 0 for n in PESOS_DUROS):
        errores.append(
            "Al menos un peso de restricción dura (traslapes, sobrecupo, horario o "
            "transición) debe ser mayor a 0."
        )

    if errores:
        raise ErrorValidacion(errores)
