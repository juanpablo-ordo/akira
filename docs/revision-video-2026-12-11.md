# Revisión del video del 11 de diciembre

Se revisó el audio completo de la grabación de 406.5 segundos y 27 muestras visuales secuenciales. Las marcas siguientes identifican peticiones, sin publicar el video ni los datos de la cuenta del usuario.

La base es `akira-1-clasica`, revisión `81d485e`, que conserva el escritorio, el actor MT5 y la gestión de la 0.5.1 e incorpora módulos de Studio 0.5.9. Esta revisión corrige omisiones de esa integración. No inicia otro programa de trading.

| Intervalo | Petición | Implementación y comprobación |
| --- | --- | --- |
| 00:00–00:25 | Mantener el escritorio de 0.5.1 y sustituir el cerebro anterior por el avatar de Studio | Un solo escritorio clásico y avatar procedural Samoyedo compartido entre paneles y llamada. Conserva gestos y preferencias. Regresión `test_fused_desktop.py`. |
| 00:25–01:54 | Fusionar servicios, fuentes y estrategias; eliminar Laboratorio y la segunda aplicación | El punto de entrada separado y el botón ya estaban eliminados. Se mantiene un único actor autorizado para MT5 y el mismo sistema de configuración, investigación y control de órdenes. |
| 01:54–02:31 | Precio, indicadores y niveles de operación juntos | Análisis abre precio, volumen, RSI Wilder, histograma MACD y ATR en un gráfico con paneles alineados y zoom común. Las vistas individuales siguen disponibles. Se grafican entrada, SL y TP de órdenes, posiciones y propuestas identificadas. Las curvas de medias publicadas por el motor se conservan; antes el renderer las ignoraba. |
| 02:31–03:22 | Apartados claros y respuestas generales investigadas, sin programar una respuesta para una pregunta concreta | Se conserva la navegación clásica. El asistente anterior ya incorpora investigación general, seguimiento de tema y fuentes. Esta revisión no añade respuestas especiales para un videojuego ni afirma haber verificado todos los temas con el modelo instalado. |
| 03:22–04:27 | Un solo motor autónomo, runners, break even y cierres | Continúan las propuestas integradas, la revisión IA, los límites monetarios, la preparación FOMC y la protección neta con confirmación MT5. Se añade cierre manual de la seleccionada o de las posiciones propias, con confirmación, identidad de cuenta, revisión de configuración y huella exacta del ticket. Un rechazo, cambio de volumen o resultado incierto no autoriza reenviar el cierre original. |
| 04:27–05:11 | Llamada de Studio y ajustes funcionales | La voz neuronal utiliza el chat y el historial clásicos. Se corrigen detección automática de idioma, elección de voz, dispositivos nominales, cambio de idioma durante la sesión, silencio, cancelación y terminación tras fallo de reconocimiento. La interfaz muestra las voces y los idiomas compatibles con el proveedor. Los dispositivos locales se conservan al guardar rutas neuronales. Azure sigue requiriendo clave y región del usuario. |
| 05:11–06:05 | Simultaneidad, rendimiento y orden | Se cachean las series de indicadores; solo se recalculan cuando cambian los datos. Los gráficos compactos respetan su tamaño en lugar de quedar recortados por el mínimo del renderer interno. El historial gráfico incluye hasta 240 velas por marco, suficiente para las medias largas publicadas. Los estudios rechazan la mezcla de lecturas de cuentas diferentes. |
| 06:05–06:46 | Aprendizaje, revisión semanal y preparación del lunes | Se conserva el aprendizaje estadístico con cierres conciliados y el plan previo a la reapertura. Investigar noticias o guardar gestos no equivale a reentrenar los pesos de Gemma. La preparación usa las fuentes y eventos disponibles, sin atribuirle operaciones ni rentabilidad que no se hayan observado. |

## Compilación y evidencia

La compilación anterior `48740340425` falló al instalar Azure Speech: el SHA-256 fijado tenía 65 caracteres. Se descargaron los paquetes Windows de Azure Speech 1.53.1 y Azure Core 1.41.0 y se calcularon sus huellas. Se corrigió la huella de Speech conservando `--require-hashes` y todos los controles de compilación.

Las regresiones nuevas verifican gráficos simultáneos, igualdad con las fórmulas del motor, marcadores SL/TP, voz neuronal con proveedores simulados, selección de dispositivos y cierre sobre un bróker simulado. Los resultados Windows y el instalador corresponden únicamente a la ejecución de CI del commit que contiene este documento.

La ejecución Windows `48786079625` aprobó 1,903 pruebas y 278 subcasos, y se detuvo después en la lectura de subtítulos con Gemma real. El historial podía agotar el presupuesto antes de incorporar la fuente. Se reserva espacio para la evidencia, se mantienen partes del diálogo reciente y se explica al modelo que puede leer los subtítulos recibidos sin afirmar haber visto fotogramas. La regresión usa documentos y contenidos diferentes del caso que falló; no incorpora una respuesta especial para una pregunta. La siguiente ejecución debe volver a comprobar el modelo real y el instalador. El modelo descargado se conserva en caché solo tras verificar su huella; una restauración sigue pasando por la comprobación de integridad.

La repetición local en Linux con el mismo GGUF verificado aprobó los ocho casos de recuperación, conversación y lectura de subtítulos. El modelo devolvió el dato presente en la fuente. Con dos CPU disponibles, el consumo máximo conjunto fue 3,702.7 MiB, la demora p95 de interfaz 6.65 ms y el ciclo p95 del motor simulado 19.3 ms. Son medidas del entorno de prueba, con bróker simulado y transcripción sintética; no son mediciones del equipo del usuario ni de Exness.

La prueba local ampliada completó veinte turnos consecutivos con el modelo real, sin reiniciarlo entre respuestas: 3,700.4 MiB máximos, interfaz p95 6.78 ms y motor simulado p95 16.5 ms. La revisión neuronal de dos órdenes sintéticas devolvió dictámenes REJECT vinculados a sus datos exactos, sin solicitudes al bróker. Estos resultados verifican la ruta neuronal y la simultaneidad, no la calidad de una estrategia ni su rentabilidad.

La ejecución Windows `48793725086` aprobó 1,905 pruebas y se detuvo en una prueba de presupuesto temporal. La prueba llamaba directamente a una función interna dos veces, reutilizando el plazo del primer turno y comparándolo con un plazo nuevo de 150 segundos. Se aislaron los turnos y se controlaron los dos relojes de la prueba. Ahora comprueba exactamente 150 segundos y 146.375 segundos después de un avance simulado de 3.625 segundos, en ambos perfiles. No se cambió el presupuesto ni el código de producción, ni se eliminaron comprobaciones de compilación.

La ejecución Windows `48797350427` aprobó 1,905 pruebas y 280 subcasos, lectura pública desde fuente y ejecutable, recuperación, veinte turnos reales, revisión exacta de órdenes, llamada automatizada y perfiles de recursos. En los veinte turnos Windows, la memoria máxima fue 3,682.7 MiB, interfaz p95 30.0 ms y motor simulado p95 25.8 ms. La instalación limpia se detuvo después en la medida de bienvenida compacta: el mismo ejecutable había aprobado esa medida antes de instalarse.

Se complementa la espera fija del verificador con una espera acotada hasta que los controles estén mapeados, legibles, dentro de los mismos límites y con geometría estable. No se cambian las condiciones de aceptación ni los controles de producción. Una regresión comprueba un mapeo retrasado y rechaza un recorte persistente; el informe conserva los estados de mapeo y el diagnóstico de la interfaz instalada.

La comprobación rápida Windows `48813516788`, revisión `30c503c`, aprobó las escalas 1.0, 1.5 y 2.0 desde carpetas nuevas, 15 pruebas y 5 subcasos, la construcción del ejecutable y tres comprobaciones desde una copia instalada con perfiles nuevos. No descarga modelos ni envía órdenes. Esa comprobación permite detectar problemas de dibujo antes de repetir las fases largas. La compilación completa del instalador todavía debe comprobar la revisión que incorpora este cambio.

## Límites de la verificación

### Contraste complementario y versión 1.0.2

Se recuperó el video original y se inspeccionaron de nuevo once fotogramas repartidos en sus 406.5 segundos y el fotograma 00:56 a resolución completa. Ese fotograma confirma el avatar Samoyedo de Studio como referencia. Se reutiliza la transcripción completa anterior; esta revisión visual no afirma una nueva escucha del audio ni una comparación de todos los fotogramas.

El contraste encontró una omisión funcional: la integración anterior no exponía intensidad, velocidad ni la biblioteca de gestos de Studio. Se añaden esos controles en Ajustes y un diálogo de la misma aplicación para crear, reproducir y borrar variaciones con confirmación. Las vistas comparten una biblioteca y un movimiento, evitando escrituras que pierdan las variaciones de otra vista. El avatar de llamada hereda las preferencias del escritorio. La reproducción manual funciona con gestos autónomos desactivados; un fallo al borrar conserva la biblioteca previa. El aviso de reparación también usa el renderer de Studio y las vistas destruidas se retiran de la lista antes de actualizar su apariencia.

También se corrigen la rama permitida del publicador y la validación de procedencia: la versión actual se publica desde `akira-1-clasica`, no desde la rama antigua de 0.3. La firma Authenticode, Ed25519, la revisión exacta y la comprobación del instalador permanecen obligatorias. Este cambio no crea un certificado ni activa por sí solo el canal.

| Petición del video | Estado y alcance comprobable |
| --- | --- |
| Una aplicación con diseño de 0.5.1 | Un escritorio, navegación clásica y un actor MT5. Las ventanas de llamada, estudios y gestos son diálogos de ese escritorio. |
| Avatar de Studio en la interfaz clásica | Mismo renderer Samoyedo de la referencia 00:56. Biblioteca compartida, controles de intensidad, velocidad, FPS y variaciones. Comprobación Qt con datos sintéticos. |
| Gráficos e indicadores juntos y niveles de operación | Vista Completo con precio, volumen, RSI, histograma MACD y ATR; entrada, SL y TP. Sus fórmulas y valores se contrastan con el motor. |
| Fuentes y estudios de Studio integrados | Adaptadores de fuentes y estudios dentro del actor y del escritorio clásicos. Una fuente no configurada o sin cobertura conserva ese estado; no se presenta como dato leído. |
| Respuestas generales investigadas, detalladas y con fuentes | Modelo y lector de fuentes integrados; presupuesto reservado para evidencia. Las pruebas anteriores incluyeron generación real y lectura de subtítulos suministrados. No garantizan exactitud en todas las preguntas. |
| Autonomía, runners, break even y cierres | Circuitos implementados y comprobados con FakeMT5. La operativa requiere cuenta, configuración y límites válidos. No se ha ejecutado esta revisión en Exness demo. |
| Prepararse para eventos y para el lunes | Preparación previa a reapertura, contexto fechado y ventanas FOMC conocidas. La cobertura declarada no es un calendario económico completo ni una previsión del resultado. |
| Ajustes y llamada de Studio | Controles de idioma, voz, dispositivos y cancelación; biblioteca de gestos completada en esta revisión. Azure requiere credenciales; el audio físico del usuario sigue sin probarse. |
| Rendimiento y simultaneidad | Series gráficas cacheadas y pruebas anteriores con modelo real, dos CPU y mercado simulado. No son mediciones de los equipos físicos del usuario. |
| Aprendizaje autónomo desde internet | Investigación, memoria y estadísticas de resultados disponibles. Reentrenamiento automático de pesos no implementado. |
| Mejorar rentabilidad y corregir todas las pérdidas | No demostrado. Los casos técnicos y simulados no establecen rentabilidad ni explican pérdidas para las que falten ticks o costes. |
| Actualizador activo | Código y procedencia de la rama actual corregidos. Certificado e identidad de firma pendientes; el canal no se declara activo. |

Las nuevas pruebas cubren biblioteca compartida, preferencias de llamada, persistencia, reproducción manual sin autonomía y fallo de borrado. El comprobador nativo abre el diálogo de gestos del paquete. El resultado Windows de 1.0.2 debe consultarse en la ejecución del commit correspondiente; no se hereda como aprobado el instalador anterior 1.0.1.

No se ha conectado este entorno a Exness demo ni a la cuenta del usuario. No se ha comprobado su micrófono, salida física, credencial Azure, comparación visual completa de cada ajuste, canal de actualización firmado o rentabilidad fuera de muestra. El nuevo código no demuestra mejoras de beneficios. Las pruebas con bróker y audio simulados deben distinguirse de una sesión real.

La revisión local inicial de la base ejecutó 1,891 pruebas: 1,858 aprobaron, 28 fallaron y 5 se omitieron. La mayoría de los fallos fueron por falta de servidor gráfico Tk en Linux; también se detectaron dependencias ausentes, comprobación de manifiesto y dos pruebas de constantes exclusivas de Windows. Ese resultado no certifica la entrega ni se sustituye por una compilación parcial.
