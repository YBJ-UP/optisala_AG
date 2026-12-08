from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter

from model.salidas import ReporteSalida

type FigurasReporte = tuple[Figure, Figure, Figure, Figure]

# (atributo de MetricasGen, título, etiqueta del eje Y, color, ¿es proporción en [0, 1]?)
_METRICAS = (
    ("promedio_fitness", "Aptitud promedio", "Fitness", "#1b4965", False),
    ("promedio_cumplimiento", "Cumplimiento promedio de requisitos", "Cumplimiento", "#2a9d8f", True),
    ("porcentaje_ocupacion", "Ocupación promedio de salas", "Ocupación", "#e9a820", True),
    ("tasa_satisfaccion", "Satisfacción de equipo", "Satisfacción", "#d62828", True),
)


def _mensaje_sin_datos(ax: Axes) -> None:
    ax.text(
        0.5, 0.5, "Ejecuta el algoritmo para ver la gráfica",
        transform=ax.transAxes, ha="center", va="center", color="#888888",
    )
    ax.set_xticks([])
    ax.set_yticks([])


def _crear_figura(
    valores: list[float],
    titulo: str,
    etiqueta_y: str,
    color: str,
    es_proporcion: bool,
) -> Figure:
    """Crea una figura con la evolución de una métrica a lo largo de las generaciones."""
    fig = Figure(figsize=(5.0, 3.2), layout="constrained")
    ax = fig.add_subplot(1, 1, 1)
    ax.set_title(titulo, fontsize=10, fontweight="bold")

    if not valores:
        _mensaje_sin_datos(ax)
        return fig

    generaciones = list(range(len(valores)))
    ax.plot(generaciones, valores, color=color, linewidth=2, marker="o", markersize=3)
    ax.fill_between(generaciones, valores, alpha=0.12, color=color)

    ax.set_xlabel("Generación")
    ax.set_ylabel(etiqueta_y)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(True, linestyle=":", alpha=0.6)

    if es_proporcion:
        ax.set_ylim(-0.02, 1.02)  # escala fija: permite comparar entre corridas
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=1.0, decimals=0))
        texto_final = f"{valores[-1]:.1%}"
    else:
        # El fitness puede crecer varios órdenes de magnitud: escala log si hace falta
        positivos = [v for v in valores if v > 0]
        if positivos and min(positivos) > 0 and max(positivos) / min(positivos) > 100:
            ax.set_yscale("log")
            ax.set_ylabel(f"{etiqueta_y} (escala log)")
        texto_final = f"{valores[-1]:.4g}"

    # Valor final resaltado
    ax.annotate(
        texto_final,
        xy=(generaciones[-1], valores[-1]),
        xytext=(-8, 10),
        textcoords="offset points",
        ha="right",
        fontsize=9,
        fontweight="bold",
        color=color,
    )
    return fig


def make_graph(stats: ReporteSalida) -> FigurasReporte:
    """Crea las 4 figuras de evolución a partir del reporte del algoritmo genético.

    Parámetros
    ----------
    stats : ReporteSalida
        Métricas por generación (la posición 0 es la población inicial).
        Si está vacío, se devuelven figuras con un mensaje de "sin datos".

    Retorna
    -------
    tuple[Figure, Figure, Figure, Figure]
        Aptitud promedio, cumplimiento, ocupación y satisfacción de equipo,
        en ese orden.
    """
    fig_fitness, fig_cumplimiento, fig_ocupacion, fig_satisfaccion = (
        _crear_figura(
            [m[atributo] for m in stats],  # type: ignore[literal-required]
            titulo,
            etiqueta,
            color,
            es_proporcion,
        )
        for atributo, titulo, etiqueta, color, es_proporcion in _METRICAS
    )
    return fig_fitness, fig_cumplimiento, fig_ocupacion, fig_satisfaccion
