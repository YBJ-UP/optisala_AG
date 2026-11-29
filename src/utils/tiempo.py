from datetime import time, timedelta


def hora_a_timedelta(hora: time) -> timedelta:
    """Convierte una hora del reloj a un desplazamiento desde medianoche."""
    return timedelta(hours=hora.hour, minutes=hora.minute, seconds=hora.second)


def techo_div(a: timedelta, b: timedelta) -> int:
    """Techo de ``a / b`` con aritmética entera exacta (sin flotantes)."""
    return -(-a // b)


def ventana_bloques(
    hora_inicio: time,
    hora_fin: time,
    duracion_bloque: timedelta,
    duracion_evento: timedelta,
    despues_de: time | None,
    antes_de: time | None,
) -> tuple[int, int, int]:
    """Calcula ``(duracion_bloques, bloque_min, bloque_max)`` de un evento.

    Es la única fuente de verdad de la discretización: la usan tanto el
    validador como el procesador. Si ``bloque_min > bloque_max`` (o
    ``bloque_max < 0``) el evento no cabe en su ventana.
    """
    inicio_td = hora_a_timedelta(hora_inicio)
    jornada = hora_a_timedelta(hora_fin) - inicio_td
    total_bloques = jornada // duracion_bloque
    duracion_bloques = techo_div(duracion_evento, duracion_bloque)

    if despues_de is None or despues_de <= hora_inicio:
        bloque_min = 0
    else:
        bloque_min = techo_div(hora_a_timedelta(despues_de) - inicio_td, duracion_bloque)

    if antes_de is None or antes_de >= hora_fin:
        limite_fin = total_bloques
    else:
        limite_fin = (hora_a_timedelta(antes_de) - inicio_td) // duracion_bloque

    return duracion_bloques, bloque_min, limite_fin - duracion_bloques
