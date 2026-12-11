"""El modelo que comparten todos los agentes del libro.

Se carga una sola vez. Cada agente es una conversación distinta con el mismo modelo,
y las conversaciones que esperan respuesta a la vez se generan juntas, en un lote:
la GPU tarda casi lo mismo en responder a ocho que a una.
"""
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODELO_GPU = "Qwen/Qwen3-4B-Instruct-2507"  # con la GPU T4 gratuita de Colab
MODELO_CPU = "Qwen/Qwen3-1.7B"              # sin GPU: más pequeño y peor agente


class Modelo:
    """Un modelo de lenguaje con su tokenizador y un contador de lo que gasta."""

    def __init__(self, nombre=None, lote_maximo=8, tokens_por_lote=24_000):
        gpu = torch.cuda.is_available()
        self.nombre = nombre or (MODELO_GPU if gpu else MODELO_CPU)
        self.tok = AutoTokenizer.from_pretrained(self.nombre)
        self.tok.padding_side = "left"   # en un lote, los textos se alinean a la derecha
        self.red = AutoModelForCausalLM.from_pretrained(
            self.nombre, dtype=torch.float16 if gpu else torch.float32)
        self.red.to("cuda" if gpu else "cpu").eval()
        self.lote_maximo = lote_maximo
        self.tokens_por_lote = tokens_por_lote  # memoria de la GPU para un lote
        self.reiniciar_cuenta()
        print(f"Modelo {self.nombre} en {'cuda' if gpu else 'cpu'}")

    def reiniciar_cuenta(self):
        self.llamadas, self.tokens_entrada, self.tokens_salida = 0, 0, 0
        self.segundos = 0.0

    def plantilla(self, mensajes, herramientas=None):
        """La conversación como texto, en la plantilla de chat del modelo."""
        return self.tok.apply_chat_template(mensajes, tools=herramientas or None,
                                            tokenize=False, add_generation_prompt=True)

    def contar(self, texto):
        return len(self.tok(texto)["input_ids"])

    def generar(self, textos, max_tokens=600, temperatura=0.0, semilla=None):
        """Una respuesta para cada texto, como (texto, tokens de entrada, tokens de
        salida). Los textos se ordenan por longitud y se generan en lotes de, como
        mucho, lote_maximo textos y tokens_por_lote tokens. Con temperatura 0 la
        decodificación es voraz."""
        largos = [self.contar(t) + max_tokens for t in textos]
        orden = sorted(range(len(textos)), key=lambda i: largos[i])
        respuestas = [None] * len(textos)
        lote = []
        for i in orden + [None]:
            # Un lote ocupa en la GPU lo que su texto más largo por el número de
            # textos: se cierra antes de pasarse de tokens_por_lote.
            if lote and (i is None or len(lote) == self.lote_maximo
                         or largos[i] * (len(lote) + 1) > self.tokens_por_lote):
                hechas = self._lote([textos[j] for j in lote], max_tokens,
                                    temperatura, semilla)
                for j, r in zip(lote, hechas):
                    respuestas[j] = r
                lote = []
            if i is not None:
                lote.append(i)
        return respuestas

    def _lote(self, textos, max_tokens, temperatura, semilla):
        inicio = time.time()
        entrada = self.tok(textos, return_tensors="pt", padding=True).to(self.red.device)
        opciones = dict(do_sample=False, temperature=None, top_p=None, top_k=None)
        if temperatura > 0:
            if semilla is not None:
                torch.manual_seed(semilla)
            opciones = dict(do_sample=True, temperature=temperatura, top_p=0.8, top_k=20)
        with torch.no_grad():
            salida = self.red.generate(**entrada, max_new_tokens=max_tokens,
                                       pad_token_id=self.tok.eos_token_id, **opciones)
        largo = entrada["input_ids"].shape[1]
        nuevos = salida[:, largo:].cpu()
        respuestas = []
        for fila, mascara in zip(nuevos, entrada["attention_mask"].cpu()):
            fin = (fila == self.tok.eos_token_id).nonzero()
            n = int(fin[0]) + 1 if len(fin) else len(fila)
            texto = self.tok.decode(fila[:n], skip_special_tokens=True).strip()
            respuestas.append((texto, int(mascara.sum()), n))
            self.tokens_entrada += int(mascara.sum())
            self.tokens_salida += n
        self.llamadas += len(textos)
        del entrada, salida
        if torch.cuda.is_available():
            torch.cuda.empty_cache()  # cada lote tiene otra longitud: sin esto la
            #                           memoria reservada crece hasta llenar la GPU
        self.segundos += time.time() - inicio
        return respuestas

    def cuenta(self):
        """Lo gastado desde la última vez que se reinició la cuenta."""
        return {"llamadas": self.llamadas, "tokens_entrada": self.tokens_entrada,
                "tokens_salida": self.tokens_salida,
                "segundos": round(self.segundos, 1)}
