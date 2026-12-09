# AKIRA 0.5.8 · Verificación de la candidata de Windows

El proyecto conserva el nombre Akira 052. Esta candidata de la rama de desarrollo lleva la versión 0.5.8. El código de la aplicación coincide con la revisión visual y de IA `4a268ffe37914922dc83f5af69ab3b03f155b99c`. La ejecución de empaquetado añadió la identificación del origen en el archivo de comprobación y publicó las capturas del programa instalado.

## Instalador

[Descargar el instalador de Windows](https://github.com/juanpablo-ordo/akira/actions/runs/48231564414/artifacts/16250717042). El ZIP contiene `AKIRA-0.5.8-Setup.exe` y `SHA256.txt`. El EXE de 3,384,956,135 bytes incorpora Gemma y Whisper. Qwen queda disponible como opción para una instalación separada.

| Identificación | Resultado |
| --- | --- |
| Revisión del paquete | `5c68950cd848444e2ab0608ca6c9c572095298d2` |
| SHA256 del EXE | `39a5b9d5aa84daa1d09ead2630c40c836a6849f49faa9b01a7cda10ee6b0875b` |
| Construcción y prueba instalada | [Ejecución de Windows](https://github.com/juanpablo-ordo/akira/actions/runs/48231564414) |

## IA e Internet

Gemma responde desde el equipo y el chat consulta fuentes web para actualidad de Bitcoin, oro y macroeconomía. El primer mensaje se conserva mientras carga el modelo. Los cambios de conversación, texto o adjunto invalidan la espera anterior. La plantilla y el tokenizador del servidor regulan el historial que cabe en cada turno. Las consultas automáticas usan temas públicos predefinidos. Los titulares llevan fecha y enlace. La ausencia de resultados vigentes se indica en la respuesta.

Desde el ejecutable instalado, el primer mensaje obtuvo respuesta en 11.73 s en el equipo de pruebas. En el segundo turno la IA recordó el color indicado por el usuario. El tercero recuperó titulares recientes de Bitcoin y sus enlaces. El recorrido duró 34.95 s. El tiempo corresponde a este equipo de Windows. [Capturas de Inicio y Chat con Gemma activa](https://github.com/juanpablo-ordo/akira/actions/runs/48231564414/artifacts/16251420619) · [Registro de instalación](https://github.com/juanpablo-ordo/akira/actions/runs/48231564414/artifacts/16250743493).

## Interfaz, riesgo y resultados

La navegación presenta 13 apartados y conserva 15 vistas internas. El cerebro procedural de Inicio, IA y voz y Apariencia combina una superficie iluminada reutilizable, filamentos, expresiones y movimiento de boca ligado al nivel de voz. La prueba de Qt comprueba que cambia la imagen de la boca y que se reutiliza la misma capa al hablar. Inicio distingue lectura de MT5, análisis, respuesta, llamada, carga, disponibilidad y reparación. Las preferencias controlan los colores, gestos, movimiento y brillo.

Mercado dibuja velas cerradas, leyenda de indicadores, volumen, fechas y precio. El panel muestra tendencia y confluencias con los datos disponibles. En Fuentes, la suscripción a Bybit y la recepción de eventos tienen estados distintos. La cuenta privada oculta también el volumen y el importe en el historial de Operaciones.

Rendimiento separa los flujos netos de la cuenta de las estadísticas de AKIRA. El panel de cierres muestra número de posiciones reconciliadas, porcentaje de cierres con resultado neto positivo y factor de beneficio en unidades de riesgo inicial. El cálculo usa las cuentas en USD que admite el módulo de historial. La muestra corresponde a las entradas identificadas en el diario y a los cierres completos del historial de MT5. Sin observaciones disponibles muestra un guion. El factor necesita pérdidas observadas para calcular su denominador.

La prueba de riesgo reproduce importes mínimos de 38 y 51.05 USD con un límite de 25 USD, rechaza ambos y conserva el límite. Se han comprobado además la separación de perfiles BTC/XAU, propuestas caducadas, reservas concurrentes y la protección de posiciones con un bróker de prueba. [Pruebas de riesgo](https://github.com/juanpablo-ordo/akira/blob/5c68950cd848444e2ab0608ca6c9c572095298d2/tests/test_core.py).

[Capturas de los apartados](https://github.com/juanpablo-ordo/akira/actions/runs/48231564414/artifacts/16249658061). Las imágenes con el prefijo `fixture-` están rotuladas como datos simulados. Las dos capturas de la prueba instalada proceden de la conversación con el modelo y las fuentes reales. La prueba usa un perfil temporal y mantiene la cuenta de trading desconectada.

## Verificación y aceptación pendiente

| Prueba | Resultado |
| --- | --- |
| Pruebas automáticas y sintaxis | 175 aprobadas en Windows |
| Qt, importación de MT5/NumPy, verificación del ejecutable empaquetado | Aprobadas |
| Generación real CPU y fuentes actuales de BTC y oro | Aprobadas |
| Instalación limpia y arranque del programa instalado | Aprobados |
| Conversación de tres turnos, memoria y titulares actuales | Aprobados con el modelo incluido |
| Síntesis y reconocimiento con audio de prueba | Aprobados |
| Reinstalación con reutilización de modelos y reparación de Whisper dañado | Aprobadas con el mismo EXE |

La fidelidad visual completa sigue abierta. Persisten diferencias de tipografía, proporciones y controles frente a los bocetos. En Operaciones quedan por implementar los controles manuales de cierre de posiciones seleccionadas y cierre de todas. También quedan por comprobar la llamada con micrófono y salida audibles, el procesamiento de adjuntos con modelo visual, la privacidad en todas las vistas y exportaciones, el ciclo de órdenes en MT5 demo y la migración con vuelta a la versión anterior. El empaquetado encontró vacía la configuración de confianza del canal de publicación. El EXE carece del archivo público que necesita para activar las actualizaciones automáticas firmadas. Un aumento del acierto o de la rentabilidad requiere resultados fuera de muestra comparables después de costes.

La candidata anterior ya había validado la conversación con fuentes en línea antes de los cambios de diseño y rendimiento. [Registro anterior](https://github.com/juanpablo-ordo/akira/actions/runs/48184297730).

Las dos revisiones desde código se probaron antes de generar el EXE. Para repetir instalación, conversación o reparación se reutiliza ese mismo archivo. Un cambio de documentación conserva el paquete. [Prueba visual](https://github.com/juanpablo-ordo/akira/actions/runs/48230119170) · [Prueba visual y de IA desde código](https://github.com/juanpablo-ordo/akira/actions/runs/48230758364).
