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

## Límites de la verificación

No se ha conectado este entorno a Exness demo ni a la cuenta del usuario. No se ha comprobado su micrófono, salida física, credencial Azure, comparación visual completa de cada ajuste, canal de actualización firmado o rentabilidad fuera de muestra. El nuevo código no demuestra mejoras de beneficios. Las pruebas con bróker y audio simulados deben distinguirse de una sesión real.

La revisión local inicial de la base ejecutó 1,891 pruebas: 1,858 aprobaron, 28 fallaron y 5 se omitieron. La mayoría de los fallos fueron por falta de servidor gráfico Tk en Linux; también se detectaron dependencias ausentes, comprobación de manifiesto y dos pruebas de constantes exclusivas de Windows. Ese resultado no certifica la entrega ni se sustituye por una compilación parcial.
