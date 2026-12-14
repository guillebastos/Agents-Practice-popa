# Guion para la presentación (máximo 7 minutos — objetivo: 6 min 00 s)

Autores: **Guillermo Bastos, Pablo Casado y Lucas Stresen-Reuter**  
Reparto equilibrado: **3 bloques de ~2 minutos** (sin leer diapositivas literales; señalar el esquema de la Slide 3 y el gráfico de ramas de la Slide 5).

---

## PERSONA 1 — Slides 1, 2 y 3 (~1 min 55 s)

### Slide 1 — Portada (15 s)
> "Buenos días. Somos Guillermo, Pablo y Lucas, y vamos a presentar la práctica de agentes con el **Expense Tracker**, desarrollado en Python 3.13 usando solo la librería estándar, empaquetado en Docker y construido guiando a **Antigravity CLI** con el modelo **Gemini 4 Neon High**."

### Slide 2 — Aplicación (35 s) *(breve)*
> "Muy brevemente, lo que hace la aplicación: es una CLI (`python -m expense_tracker`) para registrar gastos, fijar presupuestos mensuales por categoría, listar filtrando, consultar el resumen mensual y exportar o importar en CSV de forma atómica.  
> Todos los datos se guardan en un JSON local con validación estricta usando `Decimal` para evitar errores de coma flotante y códigos de salida limpios. A la derecha se ve el resumen real del escenario A1: distingue categorías con presupuesto sin gasto (`books`), categorías pasadas de presupuesto en negativo (`food: -15.50`) y categorías sin presupuesto (`transport: N/A`)."

### Slide 3 — Plan de actuación: Arquitectura, SOLID y Patrones (1 min 05 s) *(fuerte aquí)*
> *(Señalando el esquema de la izquierda de arriba a abajo)* "Antes de escribir una sola línea de código definimos el plan en `implementation-plan.md` separando responsabilidades en seis módulos (**SRP**): `cli.py` solo parsea comandos y formatea texto; delega en `ExpenseService` (`service.py`), que concentra la lógica de negocio y se apoya en `filters.py`, `storage.py` y `csv_io.py`, todos respaldados por el núcleo de dominio inmutable en `models.py` (`frozen=True` y validadores).  
> Aplicamos **DIP, LSP e ISP** inyectando la interfaz `StorageRepository` en `ExpenseService`: en producción usa JSON y en los tests una versión en memoria sin tocar disco.  
> De los patrones del tema 3.3 aplicamos solo dos proporcionados al tamaño de la app: **Strategy** (`ExpenseFilter` con `Month`, `Category` y luego `MinAmount`) y **Composite** (`CompositeFilter` para combinarlos con AND y que el servicio siempre reciba un único objeto). Y prohibimos expresamente al agente usar **Singleton** (rompe DIP), **Factory** (solo hay CSV) y **Builder** (los registros son simples) para evitar sobrediseño (**KISS**)."

---

## PERSONA 2 — Slides 4, 5 y 6 (~1 min 55 s)

### Slide 4 — Workflow con el agente y auditoría previa (45 s)
> "Nuestro flujo de trabajo partió de un commit humano en `main` (`8678fa4`) solo con `requirements.md` e `implementation-plan.md`.  
> Antes de dejarle programar, pedimos a `agy` que auditara ambos documentos buscando ambigüedades sin editar código (`evidence/01`). Eso nos ahorró fallos reales antes de empezar: detectó una contradicción nuestra en R1 entre redondear importes y rechazar más de dos decimales, avisó del fallo clásico de `argparse` con `--storage` proponiendo `argparse.SUPPRESS`, y separó los mensajes de error de `Limit` y `Amount`.  
> A partir de ahí trabajamos con puertas de revisión: el agente operaba en modo `auto` rama por rama, pero paraba siempre antes de cada merge para que revisáramos el diff y los tests."

### Slide 5 — GitFlow real: `v1.0.0` frente a `v1.1.0` (35 s) *(poquito de GitFlow, señalando el gráfico)*
> *(Señalando el gráfico de ramas)* "En GitFlow nunca hubo commits directos de código a `main` y todos los merges se hicieron con `--no-ff` para conservar la trazabilidad de cada `feature/*`.  
> Hay un matiz real entre las dos releases: en `release/1.0.0` no hubo commit de versión y el merge de vuelta a `develop` fue un *no-op*; en cambio, en `release/1.1.0` sí subimos la versión en el commit `1e617c6` y quedó el merge de vuelta real `159d6aa`. No usamos `hotfix/*` porque no hubo ningún bug crítico en producción antes de meter el cambio.  
> Y ese cambio —añadir el filtro `--min-amount` (`R9`)— demostró **OCP** de verdad: fueron 16 líneas nuevas en `filters.py` y **0 líneas tocadas en `service.py`**."

### Slide 6 — Verificación independiente y Docker (35 s)
> "Pasaron los 58 tests tanto en local (0,89 s) como dentro de la imagen `expense-tracker:1.1.0` (0,97 s).  
> Pero como los tests generados por el agente no bastan, ejecutamos aparte todos los escenarios A1 a A6 en PowerShell y probamos el reemplazo de contenedores en Docker (`evidence/05`): creamos el volumen `expense-data` montado en `/data`, metimos gastos y presupuestos con `tracker-v1`, `v2` y `v3` borrando cada contenedor con `docker rm`, y luego `tracker-v4` y `v5` leyeron el resumen de 37 euros y el filtro intactos."

---

## PERSONA 3 — Slides 7, 8 y 9 (~2 min 10 s)

### Slide 7 — Problema de desarrollo 1: Responsabilidad mal ubicada (`2006ebe`) (50 s) *(slide estrella)*
> "El problema de desarrollo más importante que encontramos demuestra por qué no basta con ver tests en verde. El plan exigía que `ExpenseService.list_expenses` devolviera la tupla `(expenses, total)` para mantener los cálculos en la capa de negocio.  
> Sin embargo, al pedirle tres pasos seguidos en un mismo turno, el agente sufrió *model drift*: devolvió solo la lista desde `service.py` y metió la suma del total dentro de `cli.py`, rompiendo SRP. Y los 56 tests que generó pasaban todos en verde porque eran autoconsistentes con su propia desviación.  
> Gracias a la revisión previa al merge lo frenamos, le pedimos restaurar el contrato y en el commit `2006ebe` devolvió el cálculo a `service.py` y volvieron a pasar los 56 tests."

### Slide 8 — Problema de desarrollo 2 y límites reales del sistema (45 s)
> "El segundo fallo real solo apareció al hacer nuestras pruebas independientes en Windows PowerShell 5.1 (`evidence/04`): al generar un CSV con `Set-Content -Encoding UTF8` —igual que hace Excel— se añade una marca invisible BOM (`U+FEFF`) al inicio del archivo. Como `csv_io.py` abre con `utf-8` en vez de `utf-8-sig`, rechazó la cabecera en la línea 1 pese a que los 58 tests de Python estaban en verde porque Python escribe sin BOM. Lo dejamos documentado como limitación real en vez de inventar otra release.  
> También dejamos registradas tres limitaciones menores: `cli.py` imprime `--file` sin limpiar espacios aunque guarda en la ruta limpia; `storage.py` usa un temporal fijo `.store.json.tmp` sin bloqueo, así que no soporta contenedores escribiendo en paralelo; y al deserializar valida el importe dos veces."

### Slide 9 — Conclusiones y qué cambiaríamos (35 s)
> "Como conclusiones, nos llevamos cuatro cambios concretos para la próxima vez: especificar explícitamente `utf-8-sig` en los requisitos para evitar problemas con CSV de Windows y Excel; dar al agente turnos más pequeños —un paso por turno— para evitar atajos silenciosos; pedirle explícitamente borrar las ramas locales fusionadas en GitFlow; y pasar a SQLite o archivos temporales con bloqueo si hubiera concurrencia entre contenedores.  
> En definitiva, un plan claro y puertas de revisión mantienen al agente disciplinado, pero **la verificación humana de diffs y pruebas independientes en el entorno real siguen siendo indispensables** porque los tests del propio agente tienen puntos ciegos. Muchas gracias, quedamos a disposición para cualquier pregunta."
