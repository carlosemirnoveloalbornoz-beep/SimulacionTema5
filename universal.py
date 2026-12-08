"""
Simulación del cine "Universal" (Valladolid, Yucatán)
Simulación - Tema 5 - Programa Informático

Flujo del programa:
    1. Ejecución
    2. Entrada de datos en terminal
    3. Simulación (SimPy)
    4. Salida: dashboard con gráficas (PDF con Matplotlib y ReportLab)

Los números aleatorios NO se generan con el módulo random.
Se usa el método congruencial mixto para obtener números entre 0 y 1,
y de ahí se generan los tiempos con estos métodos:
    - Uniforme(a, b):     x = a + (b - a) * u
    - Exponencial(media): x = -media * ln(1 - u)    (transformada inversa)
"""
import math
import os

import simpy
import matplotlib
matplotlib.use("Agg")   # para guardar la imagen sin abrir ventanas
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image

# ---------- Generador de números aleatorios (congruencial mixto) ----------
A = 1664525
C = 1013904223
M = 2 ** 32
estado = 1   # aquí se guarda el último número generado (la semilla)


def numero_u():
    """Regresa un número entre 0 y 1 con el método congruencial mixto."""
    global estado
    estado = (A * estado + C) % M
    return estado / M


def uniforme(minimo, maximo):
    return minimo + (maximo - minimo) * numero_u()


def exponencial(media):
    return -media * math.log(1 - numero_u())


# ---------- Entrada de datos en terminal ----------
def pedir_numero(texto, defecto):
    """Pide un número. Si el usuario solo da Enter se usa el valor por defecto."""
    while True:
        dato = input(f"{texto} [{defecto}]: ")
        if dato == "":
            return defecto
        try:
            valor = float(dato)
            if valor > 0:
                return valor
            print("  El número debe ser mayor que 0.")
        except ValueError:
            print("  Escribe un número válido.")


def pedir_datos():
    print("=== SIMULACIÓN DEL CINE UNIVERSAL ===")
    print("Los minutos se cuentan desde las 5:00 p. m. (Enter = valor por defecto)\n")
    d = {}
    d["hora_pico"] = pedir_numero("Minuto en que empieza la hora pico (5:45 = 45)", 45)
    d["hora_funcion"] = pedir_numero("Minuto en que empieza la función (6:00 = 60)", 60)
    while d["hora_funcion"] <= d["hora_pico"]:
        print("  La función debe empezar después de la hora pico.")
        d["hora_funcion"] = pedir_numero("Minuto en que empieza la función", d["hora_pico"] + 15)
    d["llegada_normal"] = pedir_numero("Minutos entre llegadas antes de la hora pico", 3)
    d["llegada_pico"] = pedir_numero("Minutos entre llegadas en hora pico", 1)
    d["taquilla_min"] = pedir_numero("Tiempo mínimo en taquilla (min)", 2)
    d["taquilla_max"] = pedir_numero("Tiempo máximo en taquilla (min)", 3)
    while d["taquilla_max"] < d["taquilla_min"]:
        print("  El máximo no puede ser menor que el mínimo.")
        d["taquilla_max"] = pedir_numero("Tiempo máximo en taquilla (min)", d["taquilla_min"] + 1)
    d["dulceria_prom"] = pedir_numero("Tiempo promedio en dulcería (min)", 5)
    d["porcentaje_dulceria"] = pedir_numero("% de clientes que pasan a dulcería (1-100)", 70)
    d["repeticiones"] = int(pedir_numero("Repeticiones por escenario", 30))
    print()
    return d


# ---------- Simulación con SimPy ----------
# Aquí se guardan los resultados de cada cliente
esperas_taquilla = []
esperas_dulceria = []
filas_taquilla = []   # personas en la fila cuando llegó cada cliente


def cliente(env, taquilla, dulceria, d):
    """Lo que hace un cliente: taquilla y luego dulcería."""
    # Taquilla
    llegada = env.now
    filas_taquilla.append(len(taquilla.queue))
    with taquilla.request() as turno:
        yield turno
        esperas_taquilla.append(env.now - llegada)
        yield env.timeout(uniforme(d["taquilla_min"], d["taquilla_max"]))

    # Dulcería (solo algunos clientes)
    if numero_u() * 100 < d["porcentaje_dulceria"]:
        llegada = env.now
        with dulceria.request() as turno:
            yield turno
            esperas_dulceria.append(env.now - llegada)
            yield env.timeout(exponencial(d["dulceria_prom"]))


def llegada_de_clientes(env, taquilla, dulceria, d):
    """Crea clientes hasta que empieza la función."""
    while env.now < d["hora_funcion"]:
        env.process(cliente(env, taquilla, dulceria, d))
        if env.now < d["hora_pico"]:
            espera = exponencial(d["llegada_normal"])
        else:
            espera = exponencial(d["llegada_pico"])
        yield env.timeout(espera)


def simular(d, num_taquillas, num_dulceria):
    """Corre una simulación completa y regresa los resultados."""
    esperas_taquilla.clear()
    esperas_dulceria.clear()
    filas_taquilla.clear()

    env = simpy.Environment()
    taquilla = simpy.Resource(env, capacity=num_taquillas)
    dulceria = simpy.Resource(env, capacity=num_dulceria)
    env.process(llegada_de_clientes(env, taquilla, dulceria, d))
    env.run()   # corre hasta que todos los clientes terminan

    promedio_t = sum(esperas_taquilla) / len(esperas_taquilla)
    maximo_t = max(esperas_taquilla)
    if len(esperas_dulceria) > 0:
        promedio_d = sum(esperas_dulceria) / len(esperas_dulceria)
    else:
        promedio_d = 0
    fila_prom = sum(filas_taquilla) / len(filas_taquilla)
    fila_max = max(filas_taquilla)
    return len(esperas_taquilla), promedio_t, maximo_t, promedio_d, fila_prom, fila_max


def correr_escenario(d, nombre, num_taquillas, num_dulceria):
    """Repite la simulación varias veces y saca el promedio de los resultados."""
    global estado
    totales = [0, 0, 0, 0, 0, 0]
    for i in range(d["repeticiones"]):
        estado = i + 1   # misma semilla en cada escenario para comparar justo
        resultado = simular(d, num_taquillas, num_dulceria)
        for j in range(6):
            totales[j] += resultado[j]

    n = d["repeticiones"]
    return {
        "nombre": nombre,
        "clientes": totales[0] / n,
        "espera_t": totales[1] / n,
        "espera_max": totales[2] / n,
        "espera_d": totales[3] / n,
        "fila_prom": totales[4] / n,
        "fila_max": totales[5] / n,
        "espera_total": totales[1] / n + totales[3] / n,
    }


# ---------- Salida: terminal ----------
def mostrar_resultados(resultados):
    for r in resultados:
        print("Escenario", r["nombre"])
        print("  Clientes atendidos (promedio):  ", round(r["clientes"]))
        print("  Espera promedio en taquilla:    ", round(r["espera_t"], 1), "min")
        print("  Espera máxima en taquilla:      ", round(r["espera_max"], 1), "min")
        print("  Fila promedio en taquilla:      ", round(r["fila_prom"], 1), "personas")
        print("  Fila máxima en taquilla:        ", round(r["fila_max"], 1), "personas")
        print("  Espera promedio en dulcería:    ", round(r["espera_d"], 1), "min")
        print()

    mejor = resultados[0]
    print("COMPARACIÓN (espera total promedio por cliente):")
    for r in resultados:
        print("  Escenario", r["nombre"], "->", round(r["espera_total"], 1), "min")
        if r["espera_total"] < mejor["espera_total"]:
            mejor = r
    print("Mejor escenario:", mejor["nombre"])
    print()
    return mejor


# ---------- Salida: dashboard (Matplotlib + ReportLab) ----------
def hacer_graficas(resultados, ruta_imagen):
    letras = [r["nombre"][0] for r in resultados]   # A, B, C
    x = range(len(resultados))

    fig, ejes = plt.subplots(1, 3, figsize=(15, 4.5))

    # Gráfica 1: espera promedio en taquilla y dulcería
    ejes[0].bar([i - 0.2 for i in x], [r["espera_t"] for r in resultados], 0.4, label="Taquilla")
    ejes[0].bar([i + 0.2 for i in x], [r["espera_d"] for r in resultados], 0.4, label="Dulcería")
    ejes[0].set_title("Espera promedio por cliente")
    ejes[0].set_ylabel("Minutos")

    # Gráfica 2: fila en taquilla
    ejes[1].bar([i - 0.2 for i in x], [r["fila_prom"] for r in resultados], 0.4, label="Promedio")
    ejes[1].bar([i + 0.2 for i in x], [r["fila_max"] for r in resultados], 0.4, label="Máxima")
    ejes[1].set_title("Fila en taquilla")
    ejes[1].set_ylabel("Personas")

    # Gráfica 3: espera total
    ejes[2].bar(letras, [r["espera_total"] for r in resultados], color=["red", "blue", "green"])
    ejes[2].set_title("Espera total por cliente")
    ejes[2].set_ylabel("Minutos")

    for i in range(2):
        ejes[i].set_xticks(list(x))
        ejes[i].set_xticklabels(letras)
        ejes[i].legend()

    plt.tight_layout()
    plt.savefig(ruta_imagen, dpi=120)
    plt.close()


def hacer_pdf(resultados, mejor, d, ruta_imagen, ruta_pdf):
    estilos = getSampleStyleSheet()
    doc = SimpleDocTemplate(ruta_pdf, pagesize=letter)
    pagina = []

    pagina.append(Paragraph("Dashboard - Simulación del cine Universal", estilos["Title"]))
    pagina.append(Paragraph(
        f"Hora pico: minuto {d['hora_pico']:g} | Función: minuto {d['hora_funcion']:g} | "
        f"Repeticiones: {d['repeticiones']}", estilos["Normal"]))
    pagina.append(Spacer(1, 12))

    # Tabla comparativa
    tabla = [["Escenario", "Clientes", "Espera\ntaquilla", "Espera máx.\ntaquilla",
              "Fila\nprom.", "Fila\nmáx.", "Espera\ndulcería", "Espera\ntotal"]]
    for r in resultados:
        tabla.append([r["nombre"], round(r["clientes"]), round(r["espera_t"], 1),
                      round(r["espera_max"], 1), round(r["fila_prom"], 1), round(r["fila_max"], 1),
                      round(r["espera_d"], 1), round(r["espera_total"], 1)])
    t = Table(tabla, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]))
    pagina.append(t)
    pagina.append(Spacer(1, 12))

    pagina.append(Image(ruta_imagen, width=520, height=156))
    pagina.append(Spacer(1, 12))
    pagina.append(Paragraph(
        f"Conclusión: el mejor escenario es {mejor['nombre']}, con una espera total promedio de "
        f"{mejor['espera_total']:.1f} minutos por cliente (los tiempos están en minutos).",
        estilos["Normal"]))
    doc.build(pagina)


# ---------- Programa principal ----------
def main():
    d = pedir_datos()   # entrada de datos

    escenarios = [
        ("A (actual: 1 taquilla)", 1, 3),
        ("B (2 taquillas)", 2, 3),
        ("C (2 taquillas, 2 en dulcería)", 2, 2),
    ]

    print("Simulando...\n")
    resultados = []   # simulación
    for nombre, num_taquillas, num_dulceria in escenarios:
        resultados.append(correr_escenario(d, nombre, num_taquillas, num_dulceria))

    mejor = mostrar_resultados(resultados)

    carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados")   # salida
    os.makedirs(carpeta, exist_ok=True)
    ruta_imagen = os.path.join(carpeta, "graficas.png")
    ruta_pdf = os.path.join(carpeta, "dashboard_cine_universal.pdf")
    hacer_graficas(resultados, ruta_imagen)
    hacer_pdf(resultados, mejor, d, ruta_imagen, ruta_pdf)
    print("Dashboard guardado en:", ruta_pdf)


main()