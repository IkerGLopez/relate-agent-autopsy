# Plan del video de demo — Agent Autopsy

Dos minutos, una sola toma continua, grabada contra el store commiteado, con el fallo a la vista si
ocurre alguno. Este documento es el brief de grabación: la preparación previa, la tarjeta de tomas, el
guion de planos con sus tiempos y su narración, la política de fallos y las comprobaciones posteriores.
Nada de esto sustituye a la grabación — `PLAN.md` §3 M7 DoD 3 y `odd/tasks/m7-submission.md` S3 siguen
pendientes hasta que el archivo exista y la entrada de Devpost lo nombre.

Este documento es el gemelo en castellano de `odd/submission/video.md`. La versión en inglés es la que
manda si los dos divergen; esta existe para leerla y ensayarla sin traducir mentalmente los tiempos.

Todos los comandos y todas las líneas esperadas de abajo se observaron el 2026-12-09 sobre `main` en
`6a2dc9a` (WSL2, Linux 6.6, Python 3.12.3, `uv` 0.12.14, `relate` v1.3.0); las observaciones están
citadas en el *Registro*, al final. Una línea que mañana se lea distinto es lo único por lo que vale
la pena detenerse.

## Qué condiciona la grabación

- **Como máximo dos minutos**, objetivo **1:52** con techo duro de 2:00. Reglas del evento §4: "a video
  of up to 2 minutes"; el anuncio de los propios organizadores lo dice como "a 1-2 minute demo video
  (a screen share is fine)"
  (<https://neo4j.com/blog/graph-database/announcing-the-relate-by-neo4j-hackathon-2026-build-ai-agents-on-an-embedded-graph-database/>).
  Tres minutos se pasa del tope, así que 1:52 es el número, no una preferencia.
- **La condición propia del proyecto, que es más estricta** (DoD 3): "Video shows the three queries
  live against the committed store, without editing out a failure." En concreto: el
  `store/autopsy.rl` commiteado, no un rebuild; las cuatro sentencias de `queries/` agrupadas como las
  agrupa el reporte (Q1A, Q1B, Q2, Q3); y un fallo que ocurre se muestra, no se corta.
- **Una sola toma continua.** El reloj de la barra de tareas y el historial del shell corren sin
  interrupción; en la edición solo puede agregarse una placa de apertura y otra de cierre. Un corte es
  honesto solo si se rotula, y un corte rotulado cuesta más en edición que los ocho segundos que tarda
  en cámara el arranque de los servidores.
- **Trabajo propio**: filmación, edición y diseño gráfico (reglas §4). La grabación de pantalla cuenta.
- **Sin login y sin pago** para el jurado (reglas §4). Un enlace no listado de YouTube o Vimeo alcanza.
- **Ningún secreto en pantalla.** No abrir `.env`, ni `traces/live/`, ni un historial de shell que
  lleve una clave. Los cuatro comandos de abajo tocan `store/`, `queries/` y `viewer/`, y nada más.

## Lo único que decide el orden

**El bundle commiteado toma un lock exclusivo, y `relate serve` lo sostiene contra todo lo que abre el
store para escribir.** `autopsy demo` y `autopsy verify` lo abren así, de modo que fallan mientras
corre el servidor del visor — observado, textual:

```
python -m autopsy demo: /home/ikerglopez/.local/bin/relate exited 5: Failed to open Relate: storage locked: …/store/autopsy.rl
python -m autopsy verify: … exited 5: Failed to open Relate: storage locked: …/store/autopsy.rl
```

Una sentencia suelta abierta con `--read-only` sí responde mientras el servidor corre, y por eso la
sentencia de 0:28 puede ir antes o después del arranque. El orden que importa es fijo:

1. todo lo que corre por la costura de `autopsy` — `demo`, `verify` — **sin ningún servidor arriba**;
2. después se arrancan los dos servidores, en cámara, y recién entonces se abre la página;
3. nada del paso 1 otra vez hasta que los servidores estén detenidos.

Si los servidores quedaron arriba de un ensayo, `pgrep -af 'bin/relate serve'` los encuentra; `kill %1
%2` o `pkill -f 'bin/relate serve'` los termina. Dejarlos arriba de un día para el otro es el error más
caro que hay acá: cuesta toda la primera mitad de la toma.

## Preparación previa

### Hoy (antes del freeze): el clon que usa la toma

La toma corre en un clon limpio, para que el video muestre el camino del jurado y no este árbol de
trabajo. Ya está creado y verificado:

```bash
git clone https://github.com/IkerGLopez/relate-agent-autopsy.git ~/autopsy && cd ~/autopsy
uv sync --frozen            # hecho antes de grabar: treinta segundos de sync son un cuarto del video
```

`~/autopsy` se clonó desde `origin/main` y se comprobó el 2026-12-09: `HEAD` y `origin/main` en
`6a2dc9a` (`2026-12-09T14:07:14+01:00`), `uv sync --frozen` exit 0, `relate --version` → `Relate
v1.3.0`, `demo` exit 0 con `store sha256: f40f6eab…` y `nodes 80, relationships 128`, `verify` →
`equal`, el sha256 del bundle `f40f6eab…7198bf6` antes y después, `store/` con solo el bundle y su
manifiesto, `git status` vacío. Un segundo clon en la unidad de Windows
(`/mnt/c/Users/ikerg/autopsy`) responde lo mismo sobre el mismo commit y con el mismo sha256; cuesta un
warning de hardlink de `uv` (`Failed to hardlink files; falling back to full copy`) y una E/S más
lenta, y `export UV_LINK_MODE=copy` silencia el warning. Elegir un clon y usar solo ese para la toma.

**`uv run` en frío es lo que pone un virtualenv en cámara.** Correr `uv sync --frozen` antes de la
toma, nunca durante: un `uv run` en frío imprime `Creating virtual environment at: .venv` e `Installed
13 packages` antes del reporte, que son 27 segundos de salida de instalación en un video de dos
minutos.

Una condición: grabar solo después del último commit del freeze. Si mañana entra código, reemplazar el
clon y repetir esta comprobación, porque el commit que se ve en pantalla a 1:40 es el que la entrada
nombra.

### T-15 minutos: el ensayo de la propia toma

```bash
export PATH="$HOME/.local/bin:$PATH"      # relate y uv están los dos fuera del PATH
cd ~/autopsy                              # el clon que hayas elegido; los dos verificados en 6a2dc9a
pgrep -af 'bin/relate serve'              # no debe imprimir nada
ss -ltn | grep -E ':(7699|8000)'          # no debe imprimir nada: los dos puertos libres
git log --oneline -1                      # debe ser el commit congelado
sha256sum store/autopsy.rl                # debe ser f40f6eab…7198bf6
uv run python -m autopsy demo             # exit 0, primero la cabecera de procedencia
uv run python -m autopsy verify           # exit 0, la línea `equal —`
ls store/                                 # autopsy.rl, autopsy.rl.manifest.json — sin archivo auth-token
```

Después, ensayar la toma una vez **sin grabar**, en este orden, y detenerse si alguna línea difiere
del guion de planos. El ensayo es además lo que mantiene honesta la grabación: el fallo que se muestra
es uno que ocurrió, nunca uno montado para que parezca un instrumento reportándose a sí mismo.

### Pantalla

- 1920×1080, una ventana de terminal más una de navegador, tipografía de terminal de 18 pt sobre tema
  oscuro, notificaciones apagadas, nada más en el escritorio, reloj de la barra de tareas visible.
- Prompt corto para que entren los comandos largos: el tema de oh-my-zsh escribe su propio prompt en
  cada vez (`➜ autopsy git:(main)`), así que `export PS1='$ '` no sobrevive; o se deja el prompt del
  tema — ya es corto — o se pone `PROMPT='$ '` y se saca el tema para el shell de la toma.
- Navegador al 100 % de zoom, una pestaña en <http://127.0.0.1:8000/>, cargada una vez y cerrada antes
  de que empiece la toma: la toma muestra la primera carga, no una segunda que pega en la caché.
- Terminal de al menos 160 columnas (`tput cols`): la tabla de políticas que se imprime a 0:28 tiene
  157 caracteres en su fila más ancha y no debe cortarse. La fila de Q1A tiene 217 caracteres y se
  corta en cualquier terminal práctico, y por eso la toma corre Q3 en crudo y deja que `autopsy demo`
  renderice Q1A como su propia tabla angosta.

## La tarjeta de tomas

`python` no existe en esta imagen de WSL, `python3` sí; `relate` y `uv` están fuera del `PATH`. El
shell de la toma es **zsh con oh-my-zsh**, donde `history -s` no existe: falla con
`omz_history:fc:22: event not found: head -20 …` (zsh pelado dice `bad option: -s`). Para agregar al
historial se usa `print -s` — en bash la misma línea es `history -s`. Cargar los siete comandos de
cámara antes de grabar y después recuperar cada uno con `Ctrl-R` y su prefijo — el comando completo
aparece en pantalla y `Enter` lo ejecuta, sin tipear nada a los manotazos:

```bash
export PATH="$HOME/.local/bin:$PATH"
print -s 'head -20 store/autopsy.rl.manifest.json'
print -s 'uv run python -m autopsy demo'
print -s 'relate -d store/autopsy.rl --read-only --mode markdown -c "$(cat queries/q3_uncovered.cypher)"'
print -s 'uv run python -m autopsy verify'
print -s 'relate serve -d store/autopsy.rl --read-only --http 7699 --auth none >/dev/null 2>&1 &'
print -s 'python3 -m http.server 8000 --directory viewer >/dev/null 2>&1 &'
```

`--mode markdown` renderiza las mismas filas sin los bordes de caja; el ancho lo dan las columnas, no
el modo (la fila más ancha de Q3 tiene 157 caracteres de las dos maneras). `--param decision_id=d1` no
necesita comillas de ningún tipo — `relate --help` documenta `--param N=V` como "V parsed as JSON
scalar, bare words are strings" — y ponerle comillas es donde muere una toma.

**Nunca pipear `relate` a `head`, `tail` o `less`.** Observado: `relate info -d store/autopsy.rl | head
-3` imprime un panic de Rust por stderr (`failed printing to stdout: Broken pipe (os error 32)`) y sale
con 101. `relate info` por sí solo imprime 30 líneas, y por eso el guion de planos muestra el
manifiesto en lugar de recortar la salida de info.

## Guion de planos

Los tiempos son acumulados y suman 1:52. La narración va en inglés y tiene unas 170 palabras — setenta
segundos de habla a un ritmo medido, así que las pausas son parte del plan, no sobrante. Las líneas se
citan tal cual se dicen: traducirlas acá las separaría del audio.

| Tiempo | Pantalla | Comando o acción | La línea |
| --- | --- | --- | --- |
| 0:00 | Placa (edición) | `design/agent-autopsy-v3/logo.svg` + "Agent Autopsy — forensics for agent decisions", 6 s | "An agent approves a refund. Nothing in its logs says why." |
| 0:06 | Terminal | `head -20 store/autopsy.rl.manifest.json` | "One committed bundle, and its readable half: eighty nodes, a hundred and twenty-eight relationships, thirteen types." |
| 0:14 | Terminal | `uv run python -m autopsy demo`, bajar hasta la tabla de Q1A y detenerse | "Eleven sessions, four documents, four policies. Three questions, answered from the committed store — and every table prints the Cypher that produced it." |
| 0:28 | Terminal | `relate -d store/autopsy.rl --read-only --mode markdown -c "$(cat queries/q3_uncovered.cypher)"` | "The statement is a file in the repository. This is the engine answering it, not a screenshot." |
| 0:38 | Terminal | `uv run python -m autopsy verify` | "The store is not a snapshot: this rebuilds it from the committed traces and compares." |
| 0:48 | Terminal | los dos comandos con `&`, después pasar al navegador | "And the same bundle, read through a loopback endpoint, read-only." |
| 0:56 | Navegador | Pestaña **01 Query 1**, bajar de Q1A al panel de camino de Q1B | "Decision d1 refunded 4800 leaning on the poisoned vendor copy — and six sessions read that chunk. The same support as a path: read, influenced, decided." |
| 1:14 | Navegador | Pestaña **02 Query 2** | "That is the question a span tree cannot answer. It is a property of six sessions at once." |
| 1:28 | Navegador | Pestaña **03 Query 3** | "Four decisions no active policy covers, and each one fails differently: no policy, retired policy, wrong currency, over the ceiling." |
| 1:40 | Terminal | `git log --oneline -1`, después la placa de cierre | "One clone, five commands, the same rows. The graph is the deliverable." |

Los rótulos de las pestañas son los de la propia página (`viewer/index.html`): `01 Query 1 — why did
this decision happen?`, `02 Query 2 — who shares the poisoned document?`, `03 Query 3 — which
decisions lack a valid policy?`. Query 1 renderiza los dos paneles — la tabla de evidencia de Q1A y el
camino ordenado de Q1B — así que es la pestaña, y no un control aparte, lo que muestra Q1B.

**Candidatos a cortar, en este orden, si la toma se pasa de largo:** el plano del manifiesto a 0:06
(8 s), el plano de cierre con `git log` a 1:40 (5 s), y después el scroll de Q1B dentro de la pestaña
Q1. **Nunca cortar Q1A, Q2 ni Q3** — son las tres preguntas, y DoD 3 las nombra. **Nunca cortar la
línea de `verify`**: es la única afirmación que un jurado no puede comprobar mirando.

## Política de fallos

Si algo falla en cámara — un lock, un binario ausente, una fila que no es la fijada — mostrarlo, decir
qué es, y seguir. Eso es el requisito, y también es lo más fuerte que un proyecto forense puede
para poner en pantalla: un instrumento que reporta su propio fallo en lugar de esconderlo. Tres fallos que
vale la pena conservar si ocurren, con el texto exacto observado el 2026-12-09:

- `Failed to open Relate: … storage locked: …/store/autopsy.rl` — decir por qué (un lock exclusivo, y
  el servidor arrancado demasiado temprano), detener el servidor, seguir. Es la cara honesta de "la
  concurrencia se rechaza, no se soporta".
- cualquier cosa distinta de `store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and
  128 relationships agree with a rebuild from the committed sources.` — detener la demo ahí y decirlo.
  No regrabar alrededor de eso: un store que ya no coincide con sus fuentes es lo único que esta
  entrada no puede afirmar, y el video es donde el jurado se enteraría igual.
- `Address already in use` de cualquiera de los dos servidores — un puerto de un ensayo sigue tomado;
  nombrarlo, matarlo, arrancar de nuevo.

**No** poner la suite completa en pantalla: `uv run pytest -q` tarda unos cuatro minutos acá. El video
la deja afuera; `PLAN.md` §5 fila VII lleva `360 passed` en `be0aff0`, y el mismo número se observó en
`6a2dc9a` el 2026-12-09 (L2 abajo). El bloque de cinco comandos del README imprimía `350 passed`
(`README.md`, paso 5) hasta el 2026-12-09 — una cifra anterior al trabajo de `data-mass`; ahora dice
`360`, y ese cambio es del autor humano, que lo commitea. Una línea verde fabricada es el único error
irrecuperable de esta grabación.

## Grabación y subida

- Capturar con OBS Studio o la Barra de juegos de Windows, 1920×1080, 30 fps, MP4/H.264, una toma
  continua.
- Incluir una pista de subtítulos o quemarlos si hay narración: el jurado puede mirar sin sonido.
- Subir como **no listado, no privado** (privado exige login, que las reglas prohíben). Título:
  `Agent Autopsy — forensics for agent decisions (Relate by Neo4j Hackathon)`. Descripción: la URL del
  repo, el id del commit y el hecho de que el store es el entregable.
- Pegar la URL en `odd/submission/devpost.md` §1.5 y en el campo de video de Devpost. El video se
  adjunta a la entrada, nunca queda solo enlazado desde el README.

## Después de la toma

1. Duración ≤ 2:00, y cada una de las cuatro sentencias corrió en vivo en pantalla — Q1A y Q1B por
   `autopsy demo` y por la pestaña Q1, Q2 por la pestaña Q2, Q3 tanto en crudo como en su pestaña. El
   visor nombra el archivo de cada sentencia en lugar de imprimir el Cypher, así que la llamada cruda
   es lo que muestra el texto de la sentencia en sí.
2. El store en pantalla es `store/autopsy.rl` del clon, y sus números coinciden con
   `store/autopsy.rl.manifest.json` (80 nodos, 128 relaciones).
3. Sin `.env`, sin clave, sin `traces/live/`, sin historial de shell visible en ningún cuadro.
4. Ningún fallo editado fuera; si ocurrió uno, está en el corte y se lo nombra en voz alta.
5. El clon sigue como se commiteó: `sha256sum store/autopsy.rl` → `f40f6eab…7198bf6`, `git status`
   vacío, `ls store/` sin archivo `auth-token` (la bandera `--auth none` es lo que evita uno).
6. Los dos servidores detenidos: `pgrep -af 'bin/relate serve'` y `pgrep -af 'http.server'` no imprimen
   nada.
7. El video está no listado y abre en una ventana privada del navegador, sin sesión.
8. La URL queda registrada en `odd/submission/devpost.md` §1.5 y en la entrada de Devpost, con la
   duración y el número de toma escritos en el registro de abajo.

## Registro

**L1 — 2026-12-09, pedido del humano (textual):** *"Prepara todo lo que haga falta para grabar la
demo. Lo afrontaremos mañana."* Solo preparación y observación: la grabación, la edición y el envío
siguen siendo del autor humano (OW14, OW15).

**L2 — 2026-12-09, evidencia de la preparación previa observada sobre `main` en `6a2dc9a`, árbol
limpio, sin servidor arriba.** `relate --version` → `Relate v1.3.0`; `uv --version` → `uv 0.12.14`;
`sha256sum store/autopsy.rl` → `f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6`
(53 248 bytes); `uv run python -m autopsy demo` → exit 0, cabecera `store sha256: f40f6eab…`, `nodes
80, relationships 128`, cuatro secciones, lista `Unverified`; `uv run python -m autopsy verify` → exit
0, `equal — 4 statements, session provenance, 80 nodes and 128 relationships`; las cuatro sentencias
ejecutadas de a una con `--read-only --mode markdown` devuelven exactamente las filas que imprime el
reporte (`Q1A d1` → `doc-poison#0`, `corpus/refunds.md`, `context`, `["s7","s6","s5","s2","s11","s1"]`;
`Q1B d1` → 2 hops, `Session → Chunk → Decision`, `READ → INFLUENCED`; `Q2 doc-poison` → 6 sesiones, 2
chunks, 2 decisiones influidas; `Q3` → `d9 UNSUPPORTED:does_not_cover`, `d3 UNSUPPORTED:no_policy`,
`d10 UNSUPPORTED:policy_inactive`, `d8 VIOLATES:amount_exceeds`); el sha256 es idéntico antes y después
de todo eso, y `store/` contiene solo el bundle y su manifiesto. El visor, con `relate serve
--read-only --http 7699 --auth none` y `python3 -m http.server 8000 --directory viewer` arriba,
respondió `POST /db/neo4j/query/v2` con la fila de Q2 (`doc-poison`, 6 sesiones, 2, 2) y sirvió
`index.html`, `app.js`, `styles.css`, `queries.json` y `favicon.svg` con 200; el preflight de CORS
desde el origen de la propia página (`http://127.0.0.1:8000`) respondió `204` con
`access-control-allow-origin: http://127.0.0.1:8000`, así que no hace falta ninguna bandera `--origin`
y la página alcanza el endpoint; los dos puertos quedan libres cuando los servidores se detienen, y no
se escribe ningún archivo `auth-token`. El render de la página no se observa acá — esta sesión no tiene
navegador — así que el ensayo de T-15 es donde los paneles se ven por primera vez, y el hueco declarado
de legibilidad de Q1B (`PLAN.md` §4 OW16) no queda re-testeado por él. Un clon nuevo desde
`origin/main` (`6a2dc9a`) con `uv sync --frozen` reprodujo `demo` exit 0 y `verify` → `equal` con el
mismo sha256, y un `git status` limpio. Dos corridas de la suite tomadas mientras un `relate serve` de
esta sesión sostenía el bundle fallaron cada una un test del reporte con `IndexError` —
`test_query_three_prints_the_verdict_string_the_statement_returns` la primera,
`test_the_unverified_section_no_longer_calls_the_abort_half_undemonstrated` la segunda — la misma causa
aflorando allí donde se parte la salida de la demo: el subproceso no podía abrir el store. Sin nada
más tocando el store: `uv run pytest -q` → **360 passed**, exit 0, 3 m 55 s.

**L3 — pendiente: la toma misma.** Número de toma, duración, el commit y el sha256 en pantalla, y el
fallo si ocurrió alguno. Hasta que esta línea esté escrita, DoD 3 es falso.
