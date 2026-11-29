from model.algoritmo import PesosPenalizacion

PESOS_BASE: PesosPenalizacion = {
    "traslape_sala": 100.0,
    "traslape_equipo": 80.0,
    "sobrecupo": 100.0,
    "fuera_de_horario": 100.0,
    "incumplimiento_transicion": 25.0,
    "equipo_faltante": 10.0,
    "desperdicio_capacidad": 3.0,
    "tamano_preferido": 2.0,
}
