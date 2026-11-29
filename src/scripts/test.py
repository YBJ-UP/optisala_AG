from datetime import time, timedelta
import time as perf_time

from algorithm.core import ejecutar_algoritmo_genetico
from model.algoritmo import PesosPenalizacion
from model.entradas import Entrada, Equipo, TamanoSala
from model.salidas import Agenda, ReporteSalida
# Opcional: si deseas validar la entrada con tu módulo nuevo:
# from validation.validadores import validar_entrada


def crear_entrada_prueba() -> Entrada:
    """Construye un escenario realista con contención de salas y equipo móvil."""
    return {
        "hora_inicio": time(8, 0),
        "hora_fin": time(18, 0),
        "duracion_bloque": timedelta(minutes=30),
        "t_reunion": timedelta(minutes=15),
        "salas": [
            {
                "id": "SALA-AUD",
                "tamano": TamanoSala.LARGE,
                "equipo": {
                    Equipo.PROYECTOR,
                    Equipo.BOCINAS,
                    Equipo.MICROFONO,
                    Equipo.PIZARRON,
                },
            },
            {
                "id": "SALA-CAP",
                "tamano": TamanoSala.MEDIUM,
                "equipo": {Equipo.PROYECTOR, Equipo.PIZARRON},
            },
            {
                "id": "SALA-EJEC-A",
                "tamano": TamanoSala.MEDIUM,
                "equipo": {Equipo.PANTALLA, Equipo.MICROFONO, Equipo.PIZARRON},
            },
            {
                "id": "SALA-JUNTAS-B",
                "tamano": TamanoSala.SMALL,
                "equipo": {Equipo.PIZARRON},
            },
            {
                "id": "SALA-FOCUS",
                "tamano": TamanoSala.SMALL,
                "equipo": {Equipo.PANTALLA},
            },
        ],
        "equipo_compartido": [
            {"id": "PROY-01", "equipo": Equipo.PROYECTOR},
            {"id": "PROY-02", "equipo": Equipo.PROYECTOR},
            {"id": "MIC-01", "equipo": Equipo.MICROFONO},
            {"id": "BOC-01", "equipo": Equipo.BOCINAS},
        ],
        "solicitudes": [
            # Evento masivo: solo cabe en SALA-AUD (LARGE = 50)
            {
                "id": "EVT-01-ALLHANDS",
                "personas": 45,
                "duracion": timedelta(hours=2),
                "requerimientos": {
                    "tamano_sala": TamanoSala.LARGE,
                    "despues_de": time(9, 0),
                    "antes_de": time(13, 0),
                    "equipo": {Equipo.PROYECTOR, Equipo.BOCINAS},
                },
            },
            # Capacitación técnica: requiere proyector y pizarrón
            {
                "id": "EVT-02-TALLER-IA",
                "personas": 20,
                "duracion": timedelta(hours=2),
                "requerimientos": {
                    "tamano_sala": TamanoSala.MEDIUM,
                    "despues_de": time(8, 30),
                    "antes_de": time(14, 0),
                    "equipo": {Equipo.PROYECTOR, Equipo.PIZARRON},
                },
            },
            # Demo con cliente: compite por micrófono y proyector
            {
                "id": "EVT-03-DEMO-CLI",
                "personas": 10,
                "duracion": timedelta(hours=1),
                "requerimientos": {
                    "tamano_sala": TamanoSala.SMALL,
                    "despues_de": time(9, 0),
                    "antes_de": time(12, 0),
                    "equipo": {Equipo.PROYECTOR, Equipo.MICROFONO},
                },
            },
            # Duración no múltiplo de 30 min (prueba redondeo de bloques)
            {
                "id": "EVT-04-DAILY-ENG",
                "personas": 8,
                "duracion": timedelta(minutes=45),
                "requerimientos": {
                    "tamano_sala": TamanoSala.SMALL,
                    "despues_de": time(8, 0),
                    "antes_de": time(10, 30),
                    "equipo": {Equipo.PIZARRON},
                },
            },
            # Planeación de sprint en pico matutino
            {
                "id": "EVT-05-SPRINT",
                "personas": 12,
                "duracion": timedelta(minutes=90),
                "requerimientos": {
                    "tamano_sala": TamanoSala.MEDIUM,
                    "despues_de": time(9, 0),
                    "antes_de": time(13, 0),
                    "equipo": {Equipo.PROYECTOR, Equipo.PIZARRON},
                },
            },
            # Entrevista remota en sala pequeña
            {
                "id": "EVT-06-ENTREV-1",
                "personas": 4,
                "duracion": timedelta(hours=1),
                "requerimientos": {
                    "tamano_sala": TamanoSala.SMALL,
                    "despues_de": time(10, 0),
                    "antes_de": time(15, 0),
                    "equipo": {Equipo.PANTALLA, Equipo.MICROFONO},
                },
            },
            # Comité directivo
            {
                "id": "EVT-07-COMITE",
                "personas": 14,
                "duracion": timedelta(minutes=90),
                "requerimientos": {
                    "tamano_sala": TamanoSala.MEDIUM,
                    "despues_de": time(10, 0),
                    "antes_de": time(14, 0),
                    "equipo": {Equipo.MICROFONO, Equipo.PIZARRON},
                },
            },
            # Revisión de diseño UX
            {
                "id": "EVT-08-UX-REV",
                "personas": 6,
                "duracion": timedelta(hours=1),
                "requerimientos": {
                    "tamano_sala": TamanoSala.SMALL,
                    "despues_de": time(11, 0),
                    "antes_de": time(16, 0),
                    "equipo": {Equipo.PANTALLA},
                },
            },
            # Onboarding de nuevos ingresos en la tarde
            {
                "id": "EVT-09-ONBOARD",
                "personas": 18,
                "duracion": timedelta(hours=2),
                "requerimientos": {
                    "tamano_sala": TamanoSala.MEDIUM,
                    "despues_de": time(13, 0),
                    "antes_de": time(18, 0),
                    "equipo": {Equipo.PROYECTOR, Equipo.BOCINAS},
                },
            },
            # Cierre financiero
            {
                "id": "EVT-10-FINANZAS",
                "personas": 10,
                "duracion": timedelta(minutes=90),
                "requerimientos": {
                    "tamano_sala": TamanoSala.SMALL,
                    "despues_de": time(14, 0),
                    "antes_de": time(18, 0),
                    "equipo": {Equipo.PROYECTOR, Equipo.PIZARRON},
                },
            },
            # Retrospectiva de equipo
            {
                "id": "EVT-11-RETRO",
                "personas": 11,
                "duracion": timedelta(hours=1),
                "requerimientos": {
                    "tamano_sala": TamanoSala.MEDIUM,
                    "despues_de": time(15, 0),
                    "antes_de": time(18, 0),
                    "equipo": {Equipo.PIZARRON},
                },
            },
            # 1:1 de arquitectura
            {
                "id": "EVT-12-ARQ-SYNC",
                "personas": 5,
                "duracion": timedelta(minutes=45),
                "requerimientos": {
                    "tamano_sala": TamanoSala.SMALL,
                    "despues_de": time(12, 0),
                    "antes_de": time(17, 30),
                    "equipo": {Equipo.PANTALLA, Equipo.MICROFONO},
                },
            },
        ],
        "ga_params": {
            "population_size": 80,
            "max_gens": 150,
            "cross_chance": 0.85,
            "mut_chance": 0.15,
            "elite_size": 4,
            "guardar_n": 3,
        },
    }


def crear_pesos_prueba() -> PesosPenalizacion:
    """Define las ponderaciones de penalización duras y blandas."""
    return {
        "traslape_sala": 100.0,
        "traslape_equipo": 90.0,
        "sobrecupo": 80.0,
        "fuera_de_horario": 80.0,
        "incumplimiento_transicion": 60.0,
        "equipo_faltante": 50.0,
        "desperdicio_capacidad": 1.0,
        "tamano_preferido": 10.0,
    }


def imprimir_resumen_evolucion(
    reporte: ReporteSalida,
    segundos: float,
) -> None:
    """Muestra la comparativa entre la generación 0 y la generación final.

    Parámetros
    ----------
    reporte : ReporteSalida
        Historial completo retornado por ``ejecutar_algoritmo_genetico``.
    segundos : float
        Tiempo total de ejecución en segundos.
    """
    gen_0 = reporte[0]
    gen_fin = reporte[-1]
    generaciones = len(reporte) - 1

    print("=" * 78)
    print(f"OPTISALA - RESUMEN DE EJECUCIÓN ({generaciones} generaciones en {segundos:.2f}s)")
    print("=" * 78)
    print(
        f"{'Métrica':<32} | {'Gen 0 (Inicial)':>18} | {'Gen Final':>18}"
    )
    print("-" * 78)
    print(
        f"{'Mejor fitness':<32} | "
        f"{gen_0['mejores'][0]['fitness']:>18.4f} | "
        f"{gen_fin['mejores'][0]['fitness']:>18.4f}"
    )
    print(
        f"{'Fitness promedio':<32} | "
        f"{gen_0['promedio_fitness']:>18.4f} | "
        f"{gen_fin['promedio_fitness']:>18.4f}"
    )
    print(
        f"{'Cumplimiento requisitos (%)':<32} | "
        f"{gen_0['promedio_cumplimiento'] * 100:>17.1f}% | "
        f"{gen_fin['promedio_cumplimiento'] * 100:>17.1f}%"
    )
    print(
        f"{'Ocupación de salas (%)':<32} | "
        f"{gen_0['porcentaje_ocupacion'] * 100:>17.1f}% | "
        f"{gen_fin['porcentaje_ocupacion'] * 100:>17.1f}%"
    )
    print(
        f"{'Satisfacción de equipo (%)':<32} | "
        f"{gen_0['tasa_satisfaccion'] * 100:>17.1f}% | "
        f"{gen_fin['tasa_satisfaccion'] * 100:>17.1f}%"
    )
    print("=" * 78)


def imprimir_agenda(agenda: Agenda, conflictos_iniciales: int | None = None) -> None:
    """Imprime la agenda óptima en formato tabular ordenado cronológicamente."""
    print("\nMEJOR AGENDA ENCONTRADA")

    info_conflictos = (
        f"Conflictos restantes: {agenda['conflictos']} "
        f"(resueltos vs. promedio gen 0: {agenda['conflictos_resueltos']})"
    )
    if conflictos_iniciales is not None:
        resueltos = conflictos_iniciales - agenda["conflictos"]
        info_conflictos += f" (Resueltos: {resueltos})"

    print(
        f"Fitness: {agenda['fitness']:.4f} | "
        f"Cumplimiento: {agenda['cumplimiento_requisitos'] * 100:.1f}% | "
        f"Ocupación: {agenda['ocupacion_salas'] * 100:.1f}% | "
        f"{info_conflictos}"
    )
    print("-" * 78)
    print(f"{'Horario':<13} | {'Evento':<18} | {'Sala':<14} | {'Equipo Prestado'}")
    print("-" * 78)

    for reunion in agenda["reuniones"]:
        inicio = reunion["hora_inicio"].strftime("%H:%M")
        fin = reunion["hora_fin"].strftime("%H:%M")
        sala_id = reunion["sala"]["id"]

        if reunion["equipo_prestado"]:
            prestados = ", ".join(
                f"{eq['id']} ({eq['equipo'].value})"
                for eq in reunion["equipo_prestado"]
            )
        else:
            prestados = "Ninguno (fijo en sala)"

        print(
            f"{inicio}-{fin:<7} | {reunion['id']:<18} | "
            f"{sala_id:<14} | {prestados}"
        )

    print("-" * 78)


def main() -> None:
    """Punto de entrada del script de prueba."""
    entrada = crear_entrada_prueba()
    pesos = crear_pesos_prueba()

    inicio = perf_time.perf_counter()
    reporte = ejecutar_algoritmo_genetico(
        entrada=entrada,
        pesos=pesos,
        tam_torneo=3,
        parada_temprana=True,
        semilla=42,
    )
    transcurrido = perf_time.perf_counter() - inicio

    conflictos_gen_0 = reporte[0]["mejores"][0]["conflictos"]
    imprimir_resumen_evolucion(reporte, transcurrido)
    imprimir_agenda(reporte[-1]["mejores"][0], conflictos_iniciales=conflictos_gen_0)


if __name__ == "__main__":
    main()
