<!-- Encabezado en HTML: GitHub Pages no interpreta Markdown dentro de un <div>, y así se ve igual en los dos sitios. -->
<div align="center">
  <h1>Sistemas multiagente</h1>
  <h3><em>Diseñar y evaluar equipos de agentes con modelos abiertos en Python</em></h3>
  <p>por <strong>Hernán Díaz Rodríguez, PhD</strong> · Profesor en la Universidad de Oviedo</p>
  <p>
    <a href="https://creativecommons.org/licenses/by-nc/4.0/deed.es"><img src="https://img.shields.io/badge/Licencia-CC%20BY--NC%204.0-lightgrey.svg" alt="Licencia: CC BY-NC 4.0"></a>
    <img src="https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white" alt="Python">
    <img src="https://img.shields.io/badge/Colab-GPU%20T4%20gratuita-orange?logo=googlecolab" alt="Colab">
  </p>
  <p>
    <a href="https://www.amazon.es/dp/B0HVR3KJ9Q"><img src="https://img.shields.io/badge/Amazon-Tapa%20blanda-FF9900?logo=amazon&logoColor=white" alt="Tapa blanda en Amazon"></a>
    <a href="https://www.amazon.es/dp/B0HVR7HGFK"><img src="https://img.shields.io/badge/Amazon-Kindle-FF9900?logo=amazon&logoColor=white" alt="Kindle en Amazon"></a>
  </p>
</div>

---

## El libro

**Sistemas multiagente** responde con experimentos a una pregunta que casi nunca se mide: ¿cuándo merece la pena repartir un trabajo entre varios agentes en lugar de dárselo a uno solo? El escenario es **Ciclos Norte**, una tienda de bicicletas de Oviedo con atención al cliente, taller, alquiler, almacén, compras y programación, cada departamento con sus manuales, sus datos y sus herramientas. Cada capítulo construye un patrón de coordinación y lo compara con la base justa, un agente solo con el mismo modelo: mensajes con tipo y tarjetas de agente, supervisores y jerarquías, roles, votación y debate, enjambres en paralelo, conversaciones en grupo y traspasos, memoria compartida, negociación y subastas, clientes simulados, la disección de los fallos de coordinación y, en el proyecto final, un equipo de software con planificador, programador, probador y revisor.

Cuando el equipo no gana, el libro lo dice y busca por qué. Se cuentan los aciertos, pero también los tokens, las llamadas, el tiempo y los fallos que solo aparecen cuando los agentes se hablan. Todo se programa en Python con **modelos abiertos y gratuitos**, sin claves de API ni servicios de pago: Qwen3-4B-Instruct-2507 en la GPU gratuita de Colab, compartido por todos los agentes de un equipo. Las comparaciones importantes se repiten con tres semillas, y cada cifra del libro sale de un experimento que puedes repetir en el cuaderno del capítulo.

Forma parte de la colección **IA en práctica**: libros prácticos de inteligencia artificial con experimentos propios, un cuaderno y un vídeo en cada capítulo.

> *Prefer English?* The English edition, **Multi-Agent Systems**, is in the [`en/` folder](./en/).

---

## Capítulos

Cada capítulo tiene su cuaderno en Google Colab y su vídeo, con Robotín y el autor. Todos los vídeos están en la [lista de reproducción de YouTube](https://www.youtube.com/playlist?list=PLIIqYJVrsARc).

| Cap. | Título | Cuaderno | Vídeo |
|------|--------|----------|-------|
| 1 | Por qué varios agentes | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/1_Por_que_varios_agentes.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=sAQSPZgI5aU&list=PLIIqYJVrsARc) |
| 2 | Comunicación y protocolos | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/2_Comunicacion_y_protocolos.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=0XGOUTKTSO8&list=PLIIqYJVrsARc) |
| 3 | Supervisores y jerarquías | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/3_Supervisores_y_jerarquias.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=DEucAYJ678g&list=PLIIqYJVrsARc) |
| 4 | Roles y especialización | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/4_Roles_y_especializacion.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=CNVFuMqaWEQ&list=PLIIqYJVrsARc) |
| 5 | Debate y votación | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/5_Debate_y_votacion.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=Whxmx6vFExk&list=PLIIqYJVrsARc) |
| 6 | Enjambres en paralelo | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/6_Enjambres_en_paralelo.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=5r1QvArVwUg&list=PLIIqYJVrsARc) |
| 7 | Conversación en grupo y traspasos | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/7_Conversacion_y_traspasos.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=ayqx8sAUQ4U&list=PLIIqYJVrsARc) |
| 8 | Memoria compartida | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/8_Memoria_compartida.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=uCymCyq_cng&list=PLIIqYJVrsARc) |
| 9 | Consenso y negociación | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/9_Consenso_y_negociacion.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=3JFPqMb-tGo&list=PLIIqYJVrsARc) |
| 10 | Simulaciones con agentes generativos | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/10_Simulaciones_con_agentes.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=gMdWEI_tyUU&list=PLIIqYJVrsARc) |
| 11 | Fallos y evaluación de la coordinación | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/11_Fallos_y_evaluacion.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=h0nK3RZ1QXI&list=PLIIqYJVrsARc) |
| 12 | Proyecto: un equipo de software multiagente | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/cuadernos/12_Equipo_de_software.ipynb) | [![Ver en YouTube](https://img.shields.io/badge/YouTube-Ver%20v%C3%ADdeo-red?logo=youtube)](https://www.youtube.com/watch?v=q6eK9L0XyoU&list=PLIIqYJVrsARc) |

---

## Cómo usar los cuadernos

- Pulsa **Abrir en Colab** y ejecuta las celdas en orden. La primera celda instala las versiones de las bibliotecas con las que se comprobó el libro.
- Activa la GPU gratuita: *Entorno de ejecución → Cambiar tipo de entorno de ejecución → GPU T4*. El modelo ocupa unos 8 GB y la primera vez tarda unos minutos en descargarse. Las partes que no llaman al modelo, como las hormigas del capítulo 6, no necesitan GPU.
- Los cuadernos descargan solos, la primera vez, las carpetas `datos/` y `comun_libro/` de este repositorio.
- Un experimento completo lleva horas; los cuadernos traen ejemplos cortos, y los resultados completos que cita el libro están guardados en `datos/resultados/capitulo_N/`, así que los ejercicios marcados «sin GPU» se hacen con ellos. Las cifras pueden variar un poco con otra GPU u otras versiones de las bibliotecas.

---

## Estructura del repositorio

```
multi-agent-systems/
├── cuadernos/         ← Un cuaderno por capítulo
├── comun_libro/       ← Los módulos comunes: agentes y planificador, herramientas de la tienda, modelo
├── datos/
│   ├── tienda/            ← Catálogo, clientes, pedidos, taller, alquiler, existencias y manuales
│   ├── consultas/         ← Los bancos de casos: consultas, encargos, presupuestos, conversaciones, clientes simulados
│   ├── resenas/           ← Las 200 reseñas del capítulo 6
│   ├── campanas/          ← Los folletos del capítulo 8
│   ├── compras/           ← Las compras a proveedores del capítulo 9
│   ├── ciclos_norte/      ← El programa de la tienda en el que trabaja el equipo de software
│   ├── tareas/            ← Las tareas del capítulo 12, con sus pruebas ocultas
│   ├── trazas/            ← Trazas guardadas que analiza el capítulo 11
│   └── resultados/        ← Los resultados de los experimentos del libro
├── cuaderno/N/        ← Los enlaces del libro a cada cuaderno en Colab
└── video/N/           ← Los enlaces del libro a cada vídeo
```

---

## Datos

Ciclos Norte, sus clientes y todos sus datos son inventados. Cada banco de casos tiene su respuesta comprobable, calculada con un programa a partir de los manuales y las fichas, de modo que los aciertos se cuentan sin que nadie juzgue a mano.

| Carpeta | Contenido |
|---------|-----------|
| `tienda/` | Los datos de los departamentos y sus manuales: ventas, atención al cliente, taller, alquiler, empresas y condiciones generales |
| `consultas/` | 61 consultas de clientes con su respuesta exacta, los encargos para el supervisor, los presupuestos del taller, las conversaciones de dos mensajes y los clientes simulados |
| `resenas/` | 200 reseñas etiquetadas (capítulo 6) |
| `campanas/` | Los folletos con las ofertas que hay que preparar (capítulo 8) |
| `compras/` | Las compras a proveedores, con su precio máximo |
| `ciclos_norte/` y `tareas/` | El programa de gestión de la tienda, con sus pruebas, y las tareas con pruebas ocultas (capítulo 12) |
| `trazas/` | Trazas guardadas que analiza el capítulo 11: el equipo del capítulo 1, con las etiquetas de sus fallos, y los debates del capítulo 5 |
| `resultados/` | Las ejecuciones del libro con sus trazas, capítulo a capítulo |

---

<!-- serie:inicio -->
## La serie

Este libro forma parte del itinerario **Aplicaciones con LLM** de la colección **IA en práctica**. Cada libro se puede leer por separado, pero este es el orden recomendado, del primer programa con un modelo de lenguaje a los equipos de agentes.

| N.º | Libro | Código | Amazon |
|---|---|---|---|
| 5 | Ingeniería de aplicaciones con modelos de lenguaje | [llm-engineering](https://github.com/HernanDiaz/llm-engineering) | [Tapa blanda](https://www.amazon.es/dp/B0HMXCBCTN) · [Kindle](https://www.amazon.es/dp/B0HMXG3NXM) |
| 6 | Herramientas, MCP y skills | [ai-tools-mcp-skills](https://github.com/HernanDiaz/ai-tools-mcp-skills) | [Tapa blanda](https://www.amazon.es/dp/B0HPDMVMHN) · [Kindle](https://www.amazon.es/dp/B0HPB8LGLC) |
| 7 | Agentes I: fundamentos | [ai-agents-foundations](https://github.com/HernanDiaz/ai-agents-foundations) | [Tapa blanda](https://www.amazon.es/dp/B0HNJPT51T) · [Kindle](https://www.amazon.es/dp/B0HNHBBPXW) |
| 8 | Agentes II: trabajar con agentes en proyectos reales | [ai-agents-real-projects](https://github.com/HernanDiaz/ai-agents-real-projects) | [Tapa blanda](https://www.amazon.es/dp/B0HR1DYMHW) · [Kindle](https://www.amazon.es/dp/B0HQZQT9XL) |
| 9 | **Sistemas multiagente** (este libro) | [multi-agent-systems](https://github.com/HernanDiaz/multi-agent-systems) | [Tapa blanda](https://www.amazon.es/dp/B0HVR3KJ9Q) · [Kindle](https://www.amazon.es/dp/B0HVR7HGFK) |

¿Te ha servido el libro? Una reseña sincera en Amazon, aunque sea de dos líneas, ayuda mucho a que lo encuentren otros lectores: [escribir una reseña](https://www.amazon.es/review/create-review/?asin=B0HVR7HGFK).

---

<!-- serie:fin -->

## El autor

**Hernán Díaz Rodríguez** es profesor del Departamento de Ciencias de la Computación e Inteligencia Artificial de la **Universidad de Oviedo**, donde se doctoró en Informática. Trabajó cinco años como ingeniero de software en el **CERN**.

[LinkedIn](https://www.linkedin.com/in/hernandiazrodriguez) · [Correo](mailto:hernan.diaz.rodriguez@gmail.com) · [Página de autor en Amazon](https://www.amazon.es/Hernan-Diaz-Rodriguez/e/B0GD8JQ9JB)

---

## Licencia

Este material se distribuye bajo la licencia [Creative Commons Reconocimiento-NoComercial 4.0 Internacional (CC BY-NC 4.0)](https://creativecommons.org/licenses/by-nc/4.0/deed.es): se puede usar y adaptar para docencia y estudio citando al autor, pero no con fines comerciales.

El modelo que usan los cuadernos, Qwen3-4B-Instruct-2507, se distribuye con licencia Apache 2.0.

## Cómo citar

```bibtex
@book{diazrodriguez2026multiagente,
  author    = {Hern{\'a}n D{\'\i}az Rodr{\'\i}guez},
  title     = {Sistemas multiagente. Dise{\~n}ar y evaluar equipos de agentes con modelos abiertos en Python},
  year      = {2026},
  publisher = {Publicaci{\'o}n independiente},
  url       = {https://github.com/HernanDiaz/multi-agent-systems}
}
```
