"""Los ejercicios del capítulo 7 que necesitan el modelo: turnos fijos con atención la
última (ejercicio 4), traspasos con la orden también en el encargo (ejercicio 5), una
nota de traspaso sin «datos comprobados» (ejercicio 6) y un moderador que conoce lo
que atiende cada departamento (ejercicio 7). Guarda las cifras en
resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_7/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"
ATENCION_ULTIMA = ["ventas", "taller", "alquiler", "empresas", "atencion"]
AMBITOS = " Lo que atiende cada departamento: " + "; ".join(
    f"{departamento}, {que}" for departamento, que in pc.AMBITOS.items()) + "."
RECORDAR = ("\n\nAntes de contestar, piensa si este mensaje es de tu departamento."
            + pc.TRASPASO + AMBITOS)


def nota_corta(buzon, desde):
    """La herramienta de traspaso con una nota sin «datos comprobados»: quien la
    escribe solo puede decir quién es el cliente y qué queda pendiente."""
    @pc.equipo.herramienta(
        "Traspasa el caso a otro departamento con una nota de traspaso. Quien lo "
        "recibe no ve la conversación: solo tu nota y el último mensaje del cliente.",
        departamento=f"Uno de: {', '.join(pc.RUEDA)}",
        cliente="Quién es el cliente: nombre o empresa, y sus números de pedido",
        pendiente="Lo que pide el cliente y queda por resolver")
    def transferir(departamento, cliente, pendiente):
        buzon["transferido"] = departamento if departamento in pc.RUEDA else desde
        buzon["nota"] = f"Cliente: {cliente}\nPendiente: {pendiente}"
        return {"transferido": True}
    return transferir


def moderador_nota_corta(caso, traza):
    """El moderador con la conversación, salvo que al cambiar de departamento el
    nuevo recibe solo la nota corta y el último mensaje."""
    historia, notas = [], {"inutiles": 0, "quien": []}
    for turno in caso["turnos"]:
        elige = pc.equipo.Agente(
            "moderador",
            f"Moderas el chat de atención de Ciclos Norte, una tienda de bicicletas. "
            f"Los departamentos son: {', '.join(pc.RUEDA)}. Lee la conversación y el "
            f"nuevo mensaje del cliente y responde solo con el nombre del departamento "
            f"que debe contestarlo.", max_pasos=1)
        encargo = pc.con_historia(historia, turno["mensaje"])
        nombre = yield from elige.trabajar(encargo, traza)
        departamento = next((d for d in pc.RUEDA if d in (nombre or "").lower()),
                            "atencion")
        anterior = notas["quien"][-1] if notas["quien"] else departamento
        if departamento != anterior:
            buzon = {}
            agente = pc.especialista(anterior, "", [nota_corta(buzon, anterior)])
            yield from agente.trabajar(
                f"{encargo}\n\nEste nuevo mensaje no lo contestas tú: lo atenderá "
                f"{pc.tienda.NOMBRES[departamento]}. Tu única tarea ahora es traspasarle "
                f"el caso con la herramienta transferir, con una nota que le sirva para "
                f"contestarlo.", traza)
            encargo = (f"Nota de traspaso de tu compañero:\n"
                       f"{buzon.get('nota', '(sin nota)')}\n\n"
                       f"Mensaje del cliente: «{turno['mensaje']}»")
        notas["quien"].append(departamento)
        texto = yield from pc.atender(pc.especialista(departamento), encargo, traza, notas)
        historia += [("Cliente", turno["mensaje"]),
                     (pc.tienda.NOMBRES[departamento], texto)]
    return texto, notas


PRUEBAS = {
    "turnos fijos · atención la última":
        (lambda c, t: pc.rueda(c, t, orden=ATENCION_ULTIMA), (1,)),
    "traspaso con la conversación · orden en el encargo":
        (lambda c, t: pc.traspasos(c, t, "conversacion", recordar=RECORDAR), (1,)),
    "moderador con nota corta": (moderador_nota_corta, (1, 2, 3)),
    "moderador con ámbitos":
        (lambda c, t: pc.moderador(c, t, extra=AMBITOS), (1, 2, 3)),
}


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    casos = pc.tienda.consultas("conversaciones.json")
    resultados = (json.loads(ARCHIVO.read_text(encoding="utf-8"))
                  if ARCHIVO.exists() else {})
    for nombre, (forma, semillas) in PRUEBAS.items():
        for semilla in semillas:
            clave = f"{nombre} · semilla {semilla}"
            if clave in resultados:
                continue
            filas = pc.probar(modelo, nombre, casos, semilla, {nombre: forma})
            resultados[clave] = {"resumen": pc.resumen(filas), "filas": filas}
            ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                               encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos["resumen"]
        print(f"{clave:58s} {r['aciertos']}/{r['casos']}  departamento "
              f"{r['departamento_bien']}  inútiles {r['inutiles']}  repreguntas "
              f"{r['repreguntas']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
