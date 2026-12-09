# Caché HTTP y presupuesto de APIs

## Por qué

En desarrollo se repiten los mismos `make scan`, experimentos y tests contra
The Odds API (cuota por créditos), football-data.org (10 req/min) y
API-Football (100 req/día en free). Sin una capa común, cada módulo tenía su
propia caché —o ninguna— y no había forma de decir "no llames hoy".

`edgebet/utils/http_client.py` es la única puerta HTTP para esas APIs:
caché en disco, modo offline, presupuesto diario y redacción de claves. La
caché vive en `reports/http_cache/` (ignorada por git).

## Modos

| `EDGEBET_HTTP_MODE` | Comportamiento |
|---|---|
| `auto` (default) | Caché si está fresca (TTL); si no, red. Si la red falla, sirve la entrada vieja con warning |
| `offline` | **Nunca** llama a la red; un fallo de caché lanza `OfflineCacheMiss` |
| `refresh` | Fuerza red y reescribe la caché |

Variables:

```bash
EDGEBET_HTTP_TTL=86400        # TTL por defecto en segundos (6 h)
EDGEBET_HTTP_BUDGET=50        # máximo de peticiones de red por día
EDGEBET_HTTP_CACHE_DIR=...    # override del directorio
EDGEBET_OFFLINE=1             # atajo: equivale a EDGEBET_HTTP_MODE=offline
```

Las claves de API (`apiKey`, `key`, `token`, `x-apisports-key` en headers) no
forman parte de la clave de caché ni se escriben en disco: rotar una clave no
invalida la caché y un `logs`/fichero de caché nunca la filtra.

## Uso en desarrollo

```bash
make scan                  # normal: red + caché
make scan-dev              # offline: 0 llamadas; falla claro si falta caché
make api-usage             # peticiones de red y caché de hoy
make api-warmup            # graba caché con un presupuesto acotado (HTTP_BUDGET=20)
```

Flujo recomendado:

1. Un `make scan` al día en modo normal graba la caché de fixtures y cuotas.
2. Todas las repeticiones del día con `make scan-dev` (0 créditos).
3. Los tests nunca tocan red: `tests/test_http_client.py` usa un doble de
   `requests.get` y un directorio temporal.

## Aviso al 80% del presupuesto

Cuando el uso diario alcanza el 80% de `EDGEBET_HTTP_BUDGET`, el cliente emite
un `WARNING` una sola vez al día (no en cada petición):

```
Presupuesto HTTP al 80%: 4/5 peticiones usadas hoy. Quedan 1; usa
EDGEBET_HTTP_MODE=offline o sube EDGEBET_HTTP_BUDGET.
```

Al 100% sigue lanzando `HttpBudgetExceeded` y no toca la red. El aviso es
deliberadamente informativo: sirve para cambiar a `scan-dev` antes de quedarse
sin cuota, no para bloquear el pipeline.

`make api-warmup` es el camino recomendado para grabar la caché: ejecuta un
scan en modo `auto` con `EDGEBET_HTTP_BUDGET` (20 por defecto, override con
`HTTP_BUDGET=...`) y termina mostrando `api-usage`. Después, las repeticiones
del día van con `make scan-dev` sin gastar cuota.

## Qué ahorra

Un scan consulta football-data (una vez por competición) y The Odds API (una
vez por `sport_key`). Con 8 ligas son ~16 peticiones por ejecución. Diez
iteraciones de desarrollo en un día pasan de ~160 peticiones a 16; con
`EDGEBET_HTTP_BUDGET` el límite es duro, no una convención.

## Decisiones

- **No se cachean errores**: un 5xx/404 transitorio no queda congelado 6 h.
  El scan sí recuerda en memoria, dentro del mismo run, que un `sport_key` no
  está disponible para no repetir la llamada.
- **La caché no sustituye a la evidencia**: `EDGEBET_HTTP_MODE=offline` sirve
  para desarrollar, no para producir un scan "fresco". El modo por defecto
  sigue yendo a la red cuando la entrada caduca.
- Inspirado en las guías de proveedores de cuotas: cachear por tipo de dato
  (cuotas pre-match 30–60 s, fixtures 5–10 min, catálogos 1 h) y usar
  endpoints batch en vez de una llamada por evento. El TTL aquí es más
  conservador (6 h) porque el pipeline es pre-match y prioriza cuota sobre
  frescura de segundos.

## Guardarraíl en tests

`tests/conftest.py` fija `EDGEBET_HTTP_MODE=offline` y un directorio de caché
temporal para **todos** los tests. Un test que necesite simular red lo activa
explícitamente (`EDGEBET_HTTP_MODE=auto`) y sustituye `requests.get`. Así una
suite no gasta cuota por accidente ni depende de que el desarrollador se
acuerde de apagar la red.

## Scan sin API y sin partidos

`make scan` detecta si `EDGEBET_HTTP_MODE=offline` y **omite la actualización
de datos**; usa los parquets existentes. Si no hay fixtures en el rango,
`EDGEBET_ALLOW_EMPTY_SCAN=1` (ya activo en `make scan`/`make scan-dev`) hace
que el scan termine con **código 0** y un aviso, en vez de fallar con error 2.

Los fallos de caché en modo offline se registran como `WARNING`, no `ERROR`:
son esperables si falta una respuesta grabada. Para grabar caché, una ejecución
en modo `auto` con presupuesto limitado:

```bash
EDGEBET_HTTP_MODE=auto EDGEBET_HTTP_BUDGET=20 make scan LEAGUES=laliga DAYS=7
```
