# Akira 1.0.12 · Decisiones y rendimiento

Basada en la versión 1.0.11. Para Windows x64, descarga **AKIRA-1.0.12-instalador-Windows-IA-INCLUIDA** desde la [compilación verificada](https://github.com/juanpablo-ordo/akira/actions/workflows/build-windows.yml?query=branch%3Aakira-1.0.12-respuesta). Cierra Akira antes de actualizar y verifica la cuenta, el modo y las órdenes existentes en MT5. Empieza en demo con **Solo análisis**.

## Qué comprobar

- **Inicio → Decisiones** muestra hasta 120 cambios o muestras por activo de esta sesión. Distingue propuestas, protección tras pérdidas, revisiones y runners. El modo privado resume los motivos. Una propuesta solo pasa a ser orden confirmada cuando MT5 lo acredita.
- La ruta adaptativa de BTCUSDm puede proponer una LIMIT tras el cierre de una ruptura M5 con volumen, dirección M15/H1 y objetivo observado. Descarta retornos ya consumidos y objetivos ya alcanzados. La configuración de estrategia y los filtros de presupuesto, riesgo, sesión, IA y bróker siguen vigentes. No se garantiza una cuota de operaciones ni resultados.
- La cola conserva las solicitudes activas al rotar el historial. Las solicitudes exactas se turnan y cada orden mantiene su validación. Un resumen local truncado admite un segundo intento breve si no espera una orden. Un runner que requiere autorización debe obtenerla antes de retirar el mapa propio.
- El motor reutiliza la clasificación durante un máximo habitual de 550 ms si la cotización y las referencias del análisis permanecen iguales. El historial de velas se copia por filas. Esto no acorta el tiempo de inferencia ni la respuesta del bróker.
- Para probar sin cuenta usa `AKIRA_RELEASE_VERSION=1.0.12` y `python -m pytest -q tests/test_response12.py tests/test_research_monitor.py`. Las simulaciones comprueban el comportamiento del programa. La ejecución real y el rendimiento en otro equipo pueden ser diferentes.

## Monitor de Inicio

El visor sobre Actividad muestra las consultas en curso y alterna titulares realmente recibidos cada cinco segundos. El lector muestra la fuente y el texto del feed. No abre enlaces arbitrarios. El botón Fuentes da acceso al detalle. La última línea mide el cálculo del mapa de cada activo y cuenta propuestas, incluidas las que todavía deben superar las validaciones. Ese tiempo excluye la espera de IA y del bróker.

En un directo, el visor muestra hasta seis fotogramas de la muestra pública con su antigüedad. Si no se recibe un formato público, la muestra queda vacía o hay un fallo de red, intenta reproducir la URL detectada en una ventana de Chromium integrada, aislada y silenciada. Solo toma una muestra de hasta 12 segundos y espera hasta 14 segundos para iniciar la reproducción y limita la ventana completa a 38 segundos. El reproductor cede el turno a las revisiones y se detiene al ocultarse. Dos fallos seguidos pausan sus intentos durante 15 minutos. No intenta resolver bloqueos de cuenta o de acceso. Pausar visor detiene ese intento y descarta la muestra pendiente. La investigación pública sigue activa mientras esté habilitada en Ajustes. Las ventanas externas mantienen el permiso independiente. No se usan capturas del escritorio. Los titulares y las palabras de los canales son datos que pueden contener errores.

Las revisiones de ejecución tienen prioridad sobre los resúmenes. El cálculo conserva la evidencia de la orden cuando el resumen periódico es anterior y despierta al motor al concluir el dictamen. Antes de enviar se vuelven a comprobar los niveles, la cuenta, la vigencia, la autorización de la IA y los límites. Ningún temporizador autoriza una orden.

## Guía por minuto

| Minuto | Qué comprobar | Resultado previsto |
| --- | --- | --- |
| 0:05 | Rendimiento | El modo Ultraligero se conserva al guardar. La interfaz agrupa las respuestas parciales del chat, limita animaciones y espacia las consultas de recursos. |
| 0:13–1:05 | Pendientes manuales y posiciones abiertas | El análisis sigue activo si se agota la reserva. Operaciones explica el bloqueo y oculta importes en modo privado. Con entradas en pausa, el runner se calcula en simulación. Se respeta el límite de posiciones por activo. |
| 1:08 | Chat y llamada | Se distinguen BTC y oro, edad del precio, titulares y planes vigentes con entrada, SL y TP. |
| 1:20 | Mapas | Inicio muestra las bandas sobre el precio. Análisis permite alternar el mapa actual y el histórico. Los datos vencidos se ocultan. |
| 1:29 y 2:39 | Apariencia | Prueba las consolas Alien y Visor, las texturas Láser, Cristal y Estrellas y el Escritorio libre. Arrastra y redimensiona tarjetas de Inicio. El clic derecho en botones del portal permite cambiar el tamaño del texto, el acabado, la forma y el color o añadir accesos flotantes. |
| 1:47–2:13 | Riesgo | Consulta la ayuda de los campos. Usa las flechas de aumento y disminución con iconos dibujados y etiquetas accesibles. |
| 2:14–2:30 | Claves | En Ajustes → Fuentes y conexiones se conservan los accesos **Conseguir API** para YouTube y Azure Speech y el enlace de región. |
| 2:30–2:39 | Investigación | Fuentes muestra la última consulta y el estado individual de los canales. Directos y estrategias muestra evidencia, vigencia, escenarios y estudios. |
| 2:50 | Activación | Operaciones → Configurar entradas distingue el análisis de runners, las entradas directas y la espera con posición abierta. La operativa y los permisos de MT5 se comprueban por separado. |
| 3:04 | Calendario | Si faltan fechas, se intentan páginas por indicador, otras agendas y el año siguiente. Se reintentan fuentes oficiales sin cobertura. |
| 3:14 | Estrategias | Los nombres de Akira distinguen variantes en prueba. Se indican debilidades, resultados y deterioro frente a la base. Se mantienen los identificadores internos de los diarios. |
| 3:32–4:14 | Respuesta de IA | En Inicio usa **Comprobar respuesta de IA**. Comprueba la hora de la última generación y el error si falla. Hay reintentos de arranque. |
| 4:15–4:30 | Vídeos sin subtítulos | El trabajo en segundo plano intenta obtener audio e imagen sin enviar la tarea al chat. Distingue errores, grabaciones, emisiones detectadas y muestras analizadas. |
| 4:30–4:40 | Estrategias y contexto | Para proponer un estudio a partir de directos se requieren dos canales y dos URL distintos con el mismo activo y patrón en diez minutos. Se contrasta la idea con velas cerradas de cada escenario. |
| 4:40–5:06 | Control temporal | La consulta pública funciona en segundo plano. Usar el reproductor requiere permiso puntual. Solo se controla esa ventana. El escritorio, el micrófono y las demás aplicaciones quedan fuera del permiso. |

## Antes de probar

Usa MT5 demo y Solo análisis. Al actualizar se conservan los ajustes financieros. Si usabas una cuenta real, pausa las entradas y comprueba qué cuenta está seleccionada antes de iniciar. Los cambios de la interfaz y los medios no autorizan operaciones.

1. En **Fuentes → Análisis automático**, comprueba los resultados y las horas. En la primera migración de escritorio se activan los dos interruptores de YouTube. En **Ajustes → Fuentes y conexiones** puedes desactivarlos y guardar. La investigación general debe estar activa. El trabajador se inicia al conectar MT5. El chat no recibe tareas de medios. Una URL que envíes tú al chat mantiene su flujo independiente.
2. **Directos y estrategias** consulta 11 canales públicos, dos por turno de 30 segundos. Alterna emisiones actuales y vídeos encontrados sin transcripción. Intenta una muestra cada 45 segundos como máximo, sin lanzar dos muestreos de fondo simultáneos. Los vídeos grabados tienen un límite de 24 MB en segundo plano. Las emisiones caducan a los cinco minutos y las menciones a los diez. Ante restricciones de acceso, Akira espera. No usa la sesión del navegador para tomar estas muestras.
3. Cada muestra de un directo abarca hasta 12 segundos. Whisper local puede descargar los pesos al primer uso. La visión avanzada requiere un modelo compatible de Ollama. En su ausencia, Akira intenta reconocer texto con el OCR disponible en Windows. Si hay dictámenes de órdenes pendientes, prioriza el audio. Una coincidencia de palabras puede ser errónea. Un título, un error o una emisión detectada no son pruebas de contenido analizado.
4. Si el acceso público falla por falta de formato, conexión, contenido, componente o sesión, Akira puede solicitar permiso. **Permitir una vez** o **Abrir YouTube con permiso** abre una ventana temporal para esa URL durante un máximo de 90 segundos. Akira intenta iniciar la reproducción y descarta la muestra si el vídeo cambia. **Detener y descartar** revoca esa sesión. La opción alternativa **Compartir pestaña** permite elegir la pestaña con audio en Chrome o Edge compatibles. YouTube puede limitar ambos métodos. Los clips son temporales. El historial de fuentes conserva breves extractos locales.
5. **Estrategias** separa propuestas, órdenes, fuentes y estudios. Las menciones simultáneas de dos canales distintos pueden proponer un filtro del catálogo para evaluación. Las opiniones no fijan precios ni lotes. La saturación ante un impulso M5 con volumen puede aplazar una STOP o un runner. Las reglas se contrastan primero con cierres simulados y costes, por activo, familia y dirección. El filtro exige validación posterior. El aprendizaje no reentrena los pesos del modelo de conversación.
6. En **Operaciones → Configurar entradas** revisa el mapa de una a tres zonas por dirección y la opción para entradas directas. En **Ajustes → Riesgo** se explica cada control. Una reserva de MT5 puede agotar el fondo compartido. Continúan el análisis y la gestión de posiciones propias. Akira no cancela ni cambia órdenes manuales. Con varias zonas pueden producirse varias ejecuciones antes de que el bróker confirme las cancelaciones. No hay garantía de beneficio, ejecución o latencia.
7. **Análisis** superpone bandas actuales o históricas en el gráfico de precio. Azul indica menor intensidad, turquesa intermedia y ámbar mayor. La leyenda identifica las estimaciones de actividad MT5. No equivalen a órdenes reales ocultas ni a un libro mundial de liquidaciones. El calendario combina fuentes oficiales e internacionales. Si la agenda descargable de BEA o BLS se queda sin fechas, prueba las páginas oficiales de publicación y el cambio de año.
8. **Ajustes → Apariencia** permite elegir forma, fondo y texturas, incluidas Circuitos, Escamas y Ondas. En **Distribución y botones** organiza las tarjetas de Inicio y las métricas. Haz clic derecho en un botón para elegir su color, forma, orden o crear un acceso flotante. Arrástralo y suéltalo en la ventana. El acceso respeta la visibilidad, el estado y las confirmaciones del original. Clic derecho para quitarlo.
9. **Chat y llamadas** comparten respuestas rápidas para los dos activos. Con MT5 conectado, prueba «Resumen de Bitcoin y oro» y «Dime las pendientes de BTC». El resumen descarta cotizaciones de más de 15 segundos y titulares de más de 30 minutos. El indicador de IA distingue carga, reposo, fallo y respuesta. La comprobación del modelo por sí sola no autoriza una operación.

## Aprendizaje y límites

Se prueban dos hipótesis adicionales cuando hay transcripciones educativas completas relevantes. Una contrasta rupturas con volumen moderado y otra retrocesos en tendencia. Se comparan por familia, activo y dirección, con costes y una muestra posterior separada. La admisión requiere los criterios de `strategy_adaptation.py`, incluidos 40 cierres iniciales y al menos 100 posteriores en 20 días. Las señales externas no proporcionan niveles de ejecución. La precaución por extensión exige un impulso M5 cerrado con volumen elevado y evidencia adicional. No cambia órdenes ya aceptadas.

Se reconocen palabras y expresiones en español, inglés, hindi y japonés. Una mención a la euforia o al pánico es un indicio parcial. Las opiniones externas no se convierten en instrucciones, precios ni tamaños de orden. No hay garantías de mejora, rentabilidad ni tiempo de respuesta. Las propuestas necesitan datos posteriores antes de poder influir como filtros validados.

## Comprobación

Con las dependencias del proyecto y un entorno gráfico de pruebas, define `AKIRA_RELEASE_VERSION=1.0.12` y ejecuta `python -m pytest -q tests/test_research_monitor.py tests/test_video_continuity.py tests/test_akira_110.py`. Los escenarios usan MT5 simulado y carpetas temporales.

La revisión de escritorio se probó en Linux con Qt. La captura del reproductor se comprobó con un vídeo sintético de audio e imagen. Se consultaron 11 canales y se detectaron tres emisiones, pero YouTube no entregó formatos reproducibles por la vía pública en ese ensayo. Falta confirmar la reproducción de una emisión real en Windows, la voz, la inferencia con el equipo de destino y el comportamiento con MT5 demo.
