from collections.abc import Mapping
from datetime import datetime, time, timedelta
import json
import math
from pathlib import Path
import re
from typing import Any
import unicodedata

from src.model.entradas import (
    Entrada, Equipo, EquipoCompartido, Evento, ParametrosAG, RequerimientosEvento, Sala,
    TamanoSala,
)
from src.validation.validadores import validar_entrada


_PATRON_ENTERO = re.compile(r"[+-]?\d+")


def _normalizar_texto(texto: str) -> str:
    """Elimina acentos y convierte a minúsculas para comparaciones tolerantes."""
    sin_acentos = "".join(
        c
        for c in unicodedata.normalize("NFD", texto.strip())
        if unicodedata.category(c) != "Mn"
    )
    return sin_acentos.lower()


def _parse_equipo(valor: str | Equipo) -> Equipo:
    """Convierte un texto (ej. 'microfono' o 'Micrófono') al Enum Equipo."""
    if isinstance(valor, Equipo):
        return valor
    if not isinstance(valor, str):
        raise TypeError(f"Se esperaba texto para el equipo, se recibió: {type(valor).__name__}")

    objetivo = _normalizar_texto(valor)
    for item in Equipo:
        if (
            _normalizar_texto(item.value) == objetivo
            or _normalizar_texto(item.name) == objetivo
        ):
            return item

    opciones = [e.value for e in Equipo]
    raise ValueError(f"Equipo no válido: '{valor}'. Opciones permitidas: {opciones}")


def _parse_tamano(valor: str | TamanoSala) -> TamanoSala:
    """Convierte 'SMALL', 'MEDIUM' o 'LARGE' (sin importar mayúsculas) al Enum TamanoSala."""
    if isinstance(valor, TamanoSala):
        return valor
    if isinstance(valor, str):
        try:
            return TamanoSala[valor.strip().upper()]
        except KeyError:
            pass

    opciones = [t.name for t in TamanoSala]
    raise ValueError(f"Tamaño de sala no válido: {valor!r}. Opciones permitidas: {opciones}")


def _parse_time(valor: str | time | None) -> time | None:
    """Convierte 'HH:MM' o 'HH:MM:SS' a datetime.time. Devuelve None si está vacío."""
    if valor is None or isinstance(valor, time):
        return valor
    if not isinstance(valor, str):
        raise TypeError(f"Formato de hora inválido: {valor!r}")

    limpio = valor.strip()
    if not limpio:
        return None

    for formato in ("%H:%M"):
        try:
            return datetime.strptime(limpio, formato).time()
        except ValueError:
            continue

    raise ValueError(f"Formato de hora inválido: '{valor}'. Se esperaba 'HH:MM' o 'HH:MM:SS'.")

def _parse_id(valor: Any, campo: str) -> str:
    """Exige que el id sea una cadena de texto no vacía."""
    if not isinstance(valor, str):
        raise ValueError(f"El campo '{campo}' debe ser texto (recibido: {valor!r}).")
    limpio = valor.strip()
    if not limpio:
        raise ValueError(f"El campo '{campo}' no puede estar vacío.")
    return limpio

def _format_time(valor: time | None) -> str | None:
    """Convierte datetime.time a 'HH:MM' (o 'HH:MM:SS' si incluye segundos)."""
    if valor is None:
        return None
    return valor.strftime("%H:%M")


def _parse_entero(valor: Any, campo: str) -> int:
    """Convierte un valor crudo a int, de forma estricta.

    Se acepta: enteros, flotantes sin parte decimal (5.0) y texto con un entero ("5", " 7 ").
    Se rechaza: booleanos, decimales (3.9, "3.9"), infinito, NaN, None y cualquier otro tipo.
    """
    if isinstance(valor, bool):
        pass
    elif isinstance(valor, int):
        return valor
    elif isinstance(valor, float):
        if valor.is_integer():  # False para inf y nan
            return int(valor)
    elif isinstance(valor, str):
        limpio = valor.strip()
        if _PATRON_ENTERO.fullmatch(limpio):
            return int(limpio)

    raise ValueError(f"El campo '{campo}' debe ser un número entero (recibido: {valor!r}).")


def _parse_flotante(valor: Any, campo: str) -> float:
    """Convierte un valor crudo a float finito.

    Se acepta: números, y texto con un número (incluida la coma decimal: "0,8").
    Se rechaza: booleanos, infinito, NaN, None y cualquier otro tipo.
    """
    if isinstance(valor, bool):
        pass
    elif isinstance(valor, (int, float)):
        if math.isfinite(valor):
            return float(valor)
    elif isinstance(valor, str):
        try:
            numero = float(valor.strip().replace(",", "."))
        except ValueError:
            pass
        else:
            if math.isfinite(numero):
                return numero

    raise ValueError(f"El campo '{campo}' debe ser un número decimal válido (recibido: {valor!r}).")


def _parse_timedelta(valor: Any, campo: str) -> timedelta:
    """Convierte una cantidad entera de minutos a datetime.timedelta."""
    if isinstance(valor, timedelta):
        return valor
    minutos = _parse_entero(valor, campo)
    try:
        return timedelta(minutes=minutos)
    except OverflowError as err:
        raise ValueError(f"El campo '{campo}' es demasiado grande (recibido: {valor!r}).") from err


def _format_timedelta(td: timedelta) -> int:
    """Convierte datetime.timedelta a minutos enteros para facilitar su edición."""
    segundos = td.total_seconds()
    if segundos % 60:
        raise ValueError(f"No se puede guardar {td} como minutos enteros (tiene segundos).")
    return int(segundos // 60)


def hora_a_timedelta(hora: time) -> timedelta:
    """Convierte una hora del reloj a un desplazamiento desde medianoche.

    Parámetros
    ----------
    hora : time
        Hora del día a convertir.

    Retorna
    -------
    timedelta
        Tiempo transcurrido desde las 00:00:00 hasta ``hora``.
    """
    return timedelta(
        hours=hora.hour,
        minutes=hora.minute,
        seconds=hora.second,
    )


def dict_a_entrada(
    raw: Mapping[str, Any],
    validar: bool = True,
    modo_borrador: bool = False,
) -> Entrada:
    """
    Transforma un diccionario crudo (leído desde JSON o Tkinter) en un TypedDict
    `Entrada` con tipos nativos de Python y ejecuta las validaciones de negocio.

    Parámetros
    ----------
    raw : Mapping[str, Any]
        Diccionario con datos primitivos.
    validar : bool, opcional
        Si es True (por defecto), valida todas las restricciones de negocio.
    modo_borrador : bool, opcional
        Si es True, permite listas vacías de salas o solicitudes (útil durante
        la captura incremental en Tkinter).
    """
    try:
        salas: list[Sala] = [
            Sala(
                id=_parse_id(s["id"], f"salas[{id}].id"),
                tamano=_parse_tamano(s["tamano"]),
                equipo={_parse_equipo(eq) for eq in s.get("equipo", [])},
            )
            for s in raw.get("salas", [])
        ]

        equipo_compartido: list[EquipoCompartido] = [
            EquipoCompartido(
                id=_parse_id(ec["id"], f"equipo_compartido[{id}].id"),
                equipo=_parse_equipo(ec["equipo"]),
            )
            for id, ec in enumerate(raw.get("equipo_compartido", []))
        ]

        solicitudes: list[Evento] = []
        for idx, ev in enumerate(raw.get("solicitudes", [])):
            req_raw = ev["requerimientos"]
            requerimientos = RequerimientosEvento(
                tamano_sala=_parse_tamano(req_raw["tamano_sala"]),
                antes_de=_parse_time(req_raw.get("antes_de")),
                despues_de=_parse_time(req_raw.get("despues_de")),
                equipo={_parse_equipo(eq) for eq in req_raw.get("equipo", [])},
            )
            solicitudes.append(
                Evento(
                    id=_parse_id(ev["id"], f"solicitudes[{id}].id"),
                    personas=_parse_entero(ev["personas"], f"solicitudes[{idx}].personas"),
                    duracion=_parse_timedelta(ev["duracion"], f"solicitudes[{idx}].duracion"),
                    requerimientos=requerimientos,
                )
            )

        ga_raw = raw["ga_params"]
        ga_params = ParametrosAG(
            population_size=_parse_entero(
                ga_raw["population_size"], "ga_params.population_size"
            ),
            max_gens=_parse_entero(ga_raw["max_gens"], "ga_params.max_gens"),
            cross_chance=_parse_flotante(ga_raw["cross_chance"], "ga_params.cross_chance"),
            mut_chance=_parse_flotante(ga_raw["mut_chance"], "ga_params.mut_chance"),
            elite_size=_parse_entero(ga_raw["elite_size"], "ga_params.elite_size"),
            guardar_n=_parse_entero(ga_raw["guardar_n"], "ga_params.guardar_n"),
        )

        hora_inicio = _parse_time(raw["hora_inicio"])
        hora_fin = _parse_time(raw["hora_fin"])
        if hora_inicio is None or hora_fin is None:
            raise ValueError("Los campos 'hora_inicio' y 'hora_fin' son obligatorios.")

        entrada = Entrada(
            solicitudes=solicitudes,
            salas=salas,
            equipo_compartido=equipo_compartido,
            ga_params=ga_params,
            duracion_bloque=_parse_timedelta(raw["duracion_bloque"], "duracion_bloque"),
            t_reunion=_parse_timedelta(raw["t_reunion"], "t_reunion"),
            hora_inicio=hora_inicio,
            hora_fin=hora_fin,
        )
    except KeyError as err:
        raise ValueError(f"Falta un campo obligatorio en la estructura de datos: {err}") from err

    if validar:
        validar_entrada(entrada, modo_borrador=modo_borrador)

    return entrada


def cargar_entrada_desde_json(
    ruta_json: str | Path,
    validar: bool = True,
    modo_borrador: bool = False,
) -> Entrada:
    """Lee un archivo JSON editable, lo parsea a `Entrada` y valida sus restricciones."""
    ruta = Path(ruta_json)
    with ruta.open("r", encoding="utf-8") as archivo:
        datos_crudos = json.load(archivo)
    return dict_a_entrada(datos_crudos, validar=validar, modo_borrador=modo_borrador)


# Serializacion inversa
def entrada_a_dict(entrada: Entrada) -> dict[str, Any]:
    """
    Convierte un objeto `Entrada` (con Enums, time, timedelta y sets) en un diccionario
    con tipos primitivos listos para guardarse en JSON o cargarse en Tkinter.
    """
    return {
        "hora_inicio": _format_time(entrada["hora_inicio"]),
        "hora_fin": _format_time(entrada["hora_fin"]),
        "t_reunion": _format_timedelta(entrada["t_reunion"]),
        "ga_params": dict(entrada["ga_params"]),
        "salas": [
            {
                "id": s["id"],
                "tamano": s["tamano"].name,
                # sorted: un set no tiene orden fijo y el JSON cambiaría en cada ejecución
                "equipo": sorted(eq.value for eq in s["equipo"]),
            }
            for s in entrada["salas"]
        ],
        "equipo_compartido": [
            {
                "id": ec["id"],
                "equipo": ec["equipo"].value,
            }
            for ec in entrada["equipo_compartido"]
        ],
        "solicitudes": [
            {
                "id": ev["id"],
                "personas": ev["personas"],
                "duracion": _format_timedelta(ev["duracion"]),
                "requerimientos": {
                    "tamano_sala": ev["requerimientos"]["tamano_sala"].name,
                    "despues_de": _format_time(ev["requerimientos"]["despues_de"]),
                    "antes_de": _format_time(ev["requerimientos"]["antes_de"]),
                    "equipo": sorted(eq.value for eq in ev["requerimientos"]["equipo"]),
                },
            }
            for ev in entrada["solicitudes"]
        ],
    }


def guardar_entrada_en_json(
    entrada: Entrada,
    ruta_json: str | Path,
    validar: bool = True,
    modo_borrador: bool = False,
) -> None:
    """
    Valida (opcionalmente) un objeto `Entrada`, lo serializa a tipos primitivos
    y lo escribe formateado en el archivo JSON destino.

    La escritura es atómica: primero se convierte todo, luego se escribe en un archivo
    temporal y al final se reemplaza el original. Si algo falla, el original queda intacto.
    """
    if validar:
        validar_entrada(entrada, modo_borrador=modo_borrador)

    datos = entrada_a_dict(entrada)  # 1) convertir primero: si falla, no se toca el archivo

    ruta = Path(ruta_json)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as archivo:  # 2) escribir en un temporal
            json.dump(datos, archivo, indent=4, ensure_ascii=False, allow_nan=False)
        tmp.replace(ruta)  # 3) reemplazo atómico
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
