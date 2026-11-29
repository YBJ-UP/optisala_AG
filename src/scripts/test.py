import time as perf_time
from datetime import time, timedelta

from algorithm.core import ejecutar_algoritmo_genetico
from model.algoritmo import PesosPenalizacion
from model.entradas import Entrada
from model.salidas import Agenda, ReporteSalida


def crear_entrada_prueba() -> Entrada:
    """Construye un escenario realista con contención de salas y equipo móvil.

    Retorna
    -------
    Entrada
        Diccionario con catálogo de salas, inventario portátil, 12 solicitudes
        de eventos e hiperparámetros del algoritmo genético.
    """
    return {
        "hora_inicio": time(8, 0),
        "hora_fin": time(18, 0),
        "duracion_bloque": timedelta(minutes=30),
        "tiempo_transicion": timedelta(minutes=15),
        "salas": [
            {
                "id": "SALA-AUD",
                "capacidad": 50,
                "equipo": {"proyector", "audio", "videoconferencia", "pizarron"},
            },
            {
                "id": "SALA-CAP",
                "capacidad": 24,
                "equipo": {"proyector", "pizarron"},
            },
            {
                "id": "SALA-EJEC-A",
                "capacidad": 14,
                "equipo": {"pantalla", "videoconferencia", "pizarron"},
            },
            {
                "id": "SALA-JUNTAS-B",
                "capacidad": 12,
                "equipo": {"pizarron"},
            },
            {
                "id": "SALA-FOCUS",
                "capacidad": 6,
                "equipo": {"pantalla"},
            },
        ],
        "equipo_compartido": [
            {"id": "PROY-01", "equipo": "proyector"},
            {"id": "PROY-02", "equipo": "proyector"},
            {"id": "VCAM-01", "equipo": "videoconferencia"},
            {"id": "AUD-01", "equipo": "audio"},
        ],
        "solicitudes": [
            # Evento masivo: solo cabe en SALA-AUD
            {
                "id": "EVT-01-ALLHANDS",
                "duracion": timedelta(hours=2),
                "hora_min": time(9, 0),
                "hora_max": time(13, 0),
                "requerimientos": {
                    "capacidad": 45,
                    "equipo": {"proyector", "audio"},
                },
            },
            # Capacitación técnica: requiere proyector y pizarrón
            {
                "id": "EVT-02-TALLER-IA",
                "duracion": timedelta(hours=2),
                "hora_min": time(8, 30),
                "hora_max": time(14, 0),
                "requerimientos": {
                    "capacidad": 20,
                    "equipo": {"proyector", "pizarron"},
                },
            },
            # Demo con cliente: compite por videoconferencia y proyector
            {
                "id": "EVT-03-DEMO-CLI",
                "duracion": timedelta(hours=1),
                "hora_min": time(9, 0),
                "hora_max": time(12, 0),
                "requerimientos": {
                    "capacidad": 10,
                    "equipo": {"proyector", "videoconferencia"},
                },
            },
            # Duración no múltiplo de 30 min (prueba redondeo de bloques)
            {
                "id": "EVT-04-DAILY-ENG",
                "duracion": timedelta(minutes=45),
                "hora_min": time(8, 0),
                "hora_max": time(10, 30),
                "requerimientos": {
                    "capacidad": 8,
                    "equipo": {"pizarron"},
                },
            },
            # Planeación de sprint en pico matutino
            {
                "id": "EVT-05-SPRINT",
                "duracion": timedelta(minutes=90),
                "hora_min": time(9, 0),
                "hora_max": time(13, 0),
                "requerimientos": {
                    "capacidad": 12,
                    "equipo": {"proyector", "pizarron"},
                },
            },
            # Entrevista remota en sala pequeña
            {
                "id": "EVT-06-ENTREV-1",
                "duracion": timedelta(hours=1),
                "hora_min": time(10, 0),
                "hora_max": time(15, 0),
                "requerimientos": {
                    "capacidad": 4,
                    "equipo": {"pantalla", "videoconferencia"},
                },
            },
            # Comité directivo: requiere videoconferencia
            {
                "id": "EVT-07-COMITE",
                "duracion": timedelta(minutes=90),
                "hora_min": time(10, 0),
                "hora_max": time(14, 0),
                "requerimientos": {
                    "capacidad": 14,
                    "equipo": {"videoconferencia", "pizarron"},
                },
            },
            # Revisión de diseño UX
            {
                "id": "EVT-08-UX-REV",
                "duracion": timedelta(hours=1),
                "hora_min": time(11, 0),
                "hora_max": time(16, 0),
                "requerimientos": {
                    "capacidad": 6,
                    "equipo": {"pantalla"},
                },
            },
            # Onboarding de nuevos ingresos en la tarde
            {
                "id": "EVT-09-ONBOARD",
                "duracion": timedelta(hours=2),
                "hora_min": time(13, 0),
                "hora_max": time(18, 0),
                "requerimientos": {
                    "capacidad": 18,
                    "equipo": {"proyector", "audio"},
                },
            },
            # Cierre financiero
            {
                "id": "EVT-10-FINANZAS",
                "duracion": timedelta(minutes=90),
                "hora_min": time(14, 0),
                "hora_max": time(18, 0),
                "requerimientos": {
                    "capacidad": 10,
                    "equipo": {"proyector", "pizarron"},
                },
            },
            # Retrospectiva de equipo
            {
                "id": "EVT-11-RETRO",
                "duracion": timedelta(hours=1),
                "hora_min": time(15, 0),
                "hora_max": time(18, 0),
                "requerimientos": {
                    "capacidad": 11,
                    "equipo": {"pizarron"},
                },
            },
            # 1:1 de arquitectura (ventana flexible)
            {
                "id": "EVT-12-ARQ-SYNC",
                "duracion": timedelta(minutes=45),
                "hora_min": time(12, 0),
                "hora_max": time(17, 30),
                "requerimientos": {
                    "capacidad": 5,
                    "equipo": {"pantalla", "videoconferencia"},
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
    """Define las ponderaciones de penalización duras y blandas.

    Retorna
    -------
    PesosPenalizacion
        Pesos calibrados para priorizar la eliminación de conflictos duros
        sobre la optimización de ocupación y desperdicio de capacidad.
    """
    return {
        "traslape_sala": 100.0,
        "traslape_equipo": 90.0,
        "exceso_capacidad": 80.0,
        "fuera_horario": 80.0,
        "infraccion_transicion": 60.0,
        "equipo_faltante": 50.0,
        "desperdicio_capacidad": 1.0,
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


def imprimir_agenda(agenda: Agenda) -> None:
    """Imprime la agenda óptima en formato tabular ordenado cronológicamente.

    Parámetros
    ----------
    agenda : Agenda
        Mejor agenda de la última generación.
    """
    print("\nMEJOR AGENDA ENCONTRADA")
    print(
        f"Fitness: {agenda['fitness']:.4f} | "
        f"Cumplimiento: {agenda['cumplimiento_requisitos'] * 100:.1f}% | "
        f"Ocupación: {agenda['ocupacion_salas'] * 100:.1f}% | "
        f"Conflictos resueltos: {agenda['conflictos_resueltos']}"
    )
    print("-" * 78)
    print(
        f"{'Horario':<13} | {'Evento':<18} | {'Sala':<14} | {'Equipo Prestado'}"
    )
    print("-" * 78)

    for reunion in agenda["reuniones"]:
        inicio = reunion["hora_inicio"].strftime("%H:%M")
        fin = reunion["hora_fin"].strftime("%H:%M")
        sala_id = reunion["sala"]["id"]

        if reunion["equipo_prestado"]:
            prestados = ", ".join(
                f"{eq['id']} ({eq['equipo']})"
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

    imprimir_resumen_evolucion(reporte, transcurrido)
    imprimir_agenda(reporte[-1]["mejores"][0])


if __name__ == "__main__":
    main()
