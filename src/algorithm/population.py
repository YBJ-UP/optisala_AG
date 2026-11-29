import random

from algorithm.evaluator import evaluar_cromosoma
from model.algoritmo import (
    ContextoAG,
    Cromosoma,
    Gen,
    Individuo,
    Poblacion,
)
from model.entradas import EquipoCompartido, Evento, Sala


def _clonar_gen(gen: Gen) -> Gen:
    """Crea una copia independiente de un gen para evitar aliasing de conjuntos.

    Parámetros
    ----------
    gen : Gen
        Gen original a copiar.

    Retorna
    -------
    Gen
        Nueva instancia de ``Gen`` con una copia de ``equipos_idx``.
    """
    return {
        "sala_idx": gen["sala_idx"],
        "bloque_inicio": gen["bloque_inicio"],
        "equipos_idx": set(gen["equipos_idx"]),
    }


def _seleccionar_equipos_moviles(
    evento: Evento,
    sala: Sala,
    contexto: ContextoAG,
    rng: random.Random,
) -> set[int]:
    """Asigna equipo móvil solo para cubrir los faltantes de la sala elegida.

    Parámetros
    ----------
    evento : Evento
        Evento que solicita el equipamiento.
    sala : Sala
        Sala asignada al evento.
    contexto : ContextoAG
        Contexto del algoritmo genético
    rng : random.Random
        Generador de números aleatorios.

    Retorna
    -------
    set[int]
        Índices de las unidades compartidas asignadas al evento.
    """
    faltantes = evento["requerimientos"]["equipo"] - sala["equipo"]
    asignados: set[int] = set()
    for tipo in sorted(faltantes, key=lambda e: e.name):
        candidatos = contexto["unidades_por_tipo"].get(tipo)
        if candidatos:
            asignados.add(rng.choice(candidatos))
    return asignados


def _generar_gen_aleatorio(
    idx_evento: int,
    contexto: ContextoAG,
    rng: random.Random,
) -> Gen:
    """Genera un gen válido ``[Si, Hi, Ei]`` para un evento específico.

    Parámetros
    ----------
    idx_evento : int
        Índice del evento dentro de ``entrada['solicitudes']``.
    contexto : ContextoAG
        Datos preprocesados del problema.
    rng : random.Random
        Generador de números aleatorios.

    Retorna
    -------
    Gen
        Gen con sala aleatoria, bloque dentro de su ventana válida y equipo
        móvil coherente con los faltantes de la sala.
    """
    entrada = contexto["entrada"]
    salas = entrada["salas"]
    evento = entrada["solicitudes"][idx_evento]
    ev_disc = contexto["eventos_discretos"][idx_evento]

    sala_idx = rng.choice(ev_disc["salas_aptas"])
    bloque_inicio = rng.randint(ev_disc["bloque_min"], ev_disc["bloque_max"])
    equipos_idx = _seleccionar_equipos_moviles(evento, salas[sala_idx], contexto, rng)

    return {
        "sala_idx": sala_idx,
        "bloque_inicio": bloque_inicio,
        "equipos_idx": equipos_idx,
    }


def _hay_alternativas_equipo(faltantes: set, contexto: ContextoAG) -> bool:
    """True si re-elegir unidades puede cambiar algo (hay >1 unidad de algún tipo faltante)."""
    return any(len(contexto["unidades_por_tipo"].get(t, ())) > 1 for t in faltantes)


def _mutar_bloque(actual: int, minimo: int, maximo: int, rng: random.Random) -> int:
    """50 %: desplazamiento de ±1 bloque (ajuste fino); 50 %: salto uniforme."""
    if rng.random() < 0.5:
        vecinos = [b for b in (actual - 1, actual + 1) if minimo <= b <= maximo]
        if vecinos:
            return rng.choice(vecinos)
    # Muestreo uniforme que excluye el valor actual (requiere minimo < maximo)
    nuevo = rng.randint(minimo, maximo - 1)
    return nuevo if nuevo < actual else nuevo + 1


def inicializar_poblacion(
    contexto: ContextoAG,
    rng: random.Random | None = None,
) -> Poblacion:
    """Genera y evalúa la población inicial del algoritmo genético.

    Parámetros
    ----------
    contexto : ContextoAG
        Contexto preprocesado con los hiperparámetros y solicitudes.
    rng : random.Random, opcional
        Generador aleatorio para garantizar reproducibilidad en pruebas.

    Retorna
    -------
    Poblacion
        Lista de individuos evaluados de tamaño ``population_size``.
    """
    gen_rng = rng if rng is not None else random.Random()
    tam_poblacion = contexto["entrada"]["ga_params"]["population_size"]
    num_eventos = len(contexto["entrada"]["solicitudes"])

    poblacion: Poblacion = []
    for _ in range(tam_poblacion):
        cromosoma: Cromosoma = [
            _generar_gen_aleatorio(i, contexto, gen_rng)
            for i in range(num_eventos)
        ]
        poblacion.append(evaluar_cromosoma(cromosoma, contexto))

    return poblacion


def seleccion_torneo(
    poblacion: Poblacion,
    tam_torneo: int = 3,
    rng: random.Random | None = None,
) -> Individuo:
    """Selecciona un individuo mediante competencia de torneo.

    Parámetros
    ----------
    poblacion : Poblacion
        Población actual evaluada.
    tam_torneo : int, opcional
        Cantidad de individuos que compiten por torneo. Por defecto es 3.
    rng : random.Random, opcional
        Generador aleatorio para reproducibilidad.

    Retorna
    -------
    Individuo
        Individuo con mayor puntaje de fitness entre los seleccionados.

    Excepciones
    -----------
    ValueError
        Si la población está vacía o ``tam_torneo`` es menor a 1.
    """
    if not poblacion:
        raise ValueError("La población no puede estar vacía.")
    if tam_torneo < 1:
        raise ValueError("El tamaño del torneo debe ser al menos 1.")

    gen_rng = rng if rng is not None else random.Random()
    k = min(tam_torneo, len(poblacion))
    participantes = gen_rng.sample(poblacion, k)

    return max(participantes, key=lambda ind: ind["fitness"])


def cruzar(
    padre_a: Individuo,
    padre_b: Individuo,
    contexto: ContextoAG,
    rng: random.Random | None = None,
) -> tuple[Cromosoma, Cromosoma]:
    """Aplica cruce uniforme entre dos individuos para generar dos hijos.

    Cada gen ``[Si, Hi, Ei]`` se hereda completo como unidad atómica para
    mantener coherencia entre la sala asignada y su equipo móvil.

    Parámetros
    ----------
    padre_a : Individuo
        Primer progenitor seleccionado.
    padre_b : Individuo
        Segundo progenitor seleccionado.
    contexto : ContextoAG
        Contexto del algoritmo con la probabilidad de cruce ``cross_chance``.
    rng : random.Random, opcional
        Generador aleatorio para reproducibilidad.

    Retorna
    -------
    tuple[Cromosoma, Cromosoma]
        Par de cromosomas descendientes (sin evaluar).
    """
    gen_rng = rng if rng is not None else random.Random()
    prob_cruce = contexto["entrada"]["ga_params"]["cross_chance"]

    crom_a = padre_a["cromosoma"]
    crom_b = padre_b["cromosoma"]

    if gen_rng.random() >= prob_cruce:
        return (
            [_clonar_gen(g) for g in crom_a],
            [_clonar_gen(g) for g in crom_b],
        )

    hijo_1: Cromosoma = []
    hijo_2: Cromosoma = []

    for gen_a, gen_b in zip(crom_a, crom_b):
        if gen_rng.random() < 0.5:
            hijo_1.append(_clonar_gen(gen_a))
            hijo_2.append(_clonar_gen(gen_b))
        else:
            hijo_1.append(_clonar_gen(gen_b))
            hijo_2.append(_clonar_gen(gen_a))

    return hijo_1, hijo_2


def mutar(
    cromosoma: Cromosoma,
    contexto: ContextoAG,
    rng: random.Random | None = None,
) -> Cromosoma:
    """Aplica mutación por gen sobre una copia del cromosoma.

    Por cada gen seleccionado según ``mut_chance``, modifica aleatoriamente
    su sala, su bloque de inicio o las unidades de equipo móvil asignadas.
    Si la sala cambia, recalcula ``equipos_idx`` automáticamente.

    Parámetros
    ----------
    cromosoma : Cromosoma
        Cromosoma base a mutar.
    contexto : ContextoAG
        Contexto del algoritmo con la probabilidad ``mut_chance`` y límites.
    rng : random.Random, opcional
        Generador aleatorio para reproducibilidad.

    Retorna
    -------
    Cromosoma
        Nuevo cromosoma tras aplicar las posibles mutaciones.
    """
    gen_rng = rng if rng is not None else random.Random()
    entrada = contexto["entrada"]
    salas = entrada["salas"]
    solicitudes = entrada["solicitudes"]
    prob_mut = entrada["ga_params"]["mut_chance"]

    mutado: Cromosoma = []

    for idx, gen in enumerate(cromosoma):
        nuevo_gen = _clonar_gen(gen)

        if gen_rng.random() < prob_mut:
            evento = solicitudes[idx]
            ev_disc = contexto["eventos_discretos"][idx]
            sala_actual = salas[nuevo_gen["sala_idx"]]
            faltantes = evento["requerimientos"]["equipo"] - sala_actual["equipo"]
            otras_salas = [i for i in ev_disc["salas_aptas"] if i != nuevo_gen["sala_idx"]]

            opciones: list[str] = []
            if otras_salas:
                opciones.append("sala")
            if ev_disc["bloque_min"] < ev_disc["bloque_max"]:
                opciones.append("bloque")
            if _hay_alternativas_equipo(faltantes, contexto):
                opciones.append("equipos")

            if opciones:
                campo = gen_rng.choice(opciones)

                if campo == "sala":
                    nueva_sala_idx = gen_rng.choice(otras_salas)
                    nuevo_gen["sala_idx"] = nueva_sala_idx
                    nuevo_gen["equipos_idx"] = _seleccionar_equipos_moviles(
                        evento, salas[nueva_sala_idx], contexto, gen_rng
                    )
                elif campo == "bloque":
                    nuevo_gen["bloque_inicio"] = _mutar_bloque(
                        nuevo_gen["bloque_inicio"],
                        ev_disc["bloque_min"],
                        ev_disc["bloque_max"],
                        gen_rng,
                    )
                else:  # "equipos"
                    nuevo_gen["equipos_idx"] = _seleccionar_equipos_moviles(
                        evento, sala_actual, contexto, gen_rng
                    )

        mutado.append(nuevo_gen)

    return mutado
