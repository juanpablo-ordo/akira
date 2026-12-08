# Control de desarrollo del 8 de diciembre de 2026

Base exacta: `8f7ea87ed26625565e3dbdde36c7589d269da63a`, rama `akira-0.5.2-cleanroom`, versión de origen 0.5.7. Esta revisión 0.5.8 continúa en estado engineering preview. No se certifica cumplimiento integral ni se presenta como instalador final.

## Cambios comprobables en código

- Avatar procedural de cerebro siguiendo el concepto adjunto, con Samoyedo seleccionable, geometría determinista, nodos conectados y preferencia persistente. No usa imágenes ni GIF para los gestos.
- Iconos vectoriales de navegación independientes de fuentes emoji; colores vinculados al tema. Métricas de Inicio se reorganizan según ancho sin reconstruir controles.
- La cola de inferencia comprueba cancelación y revisión del modelo antes de admitir una solicitud. Streaming rechaza eventos mal formados y finalización por longitud; texto recibido después de cancelar no se despacha a voz.
- P/L del día según la zona horaria elegida, incluyendo días de 25 horas. Intervalos exactos y rechazo de informe si cambia la cuenta durante la lectura. No cambia la zona horaria de límites de riesgo.
- Aprendizaje usa el terminal MT5 seleccionado, comprueba identidad tras leer datos y excluye deals con volumen cero, negativo o no finito y riesgo original booleano. Las métricas rechazan resultados no finitos.
- Componentes descargados de forma atómica, verificados por SHA256 y reutilizados desde caché por contenido. Fallos de descarga no sustituyen bytes existentes.
- CI diferencia validación de fuente y construcción del instalador. Push ejecuta pruebas e interfaz; empaquetado requiere workflow_dispatch con build_installer. Documentación sola no compila. Caché de pip y componentes; ejecuciones de push anteriores cancelables.

## Pruebas

La base pasó 125 casos unittest localmente. La revisión completa pasó 146 casos en 0.916 s y compileall de akira, app.py, tests y tools. Añade regresiones de cola y streaming, rig procedural, calendario y cambio de cuenta, integridad de aprendizaje, reflujo y caché. La suite usa adaptadores ficticios; no opera dinero real.

El commit 3b5119d570e6e66569305f1fb4c2355770619c18 pasó la validación Windows 48031202813: 146 tests, importación nativa de NumPy/MT5 y self-check Qt con las 15 páginas, ambos avatares e Inicio a 900, 1024 y 1440 px. Las capturas están en el artefacto AKIRA-0.5.8-UI-VALIDATION, ID 16155025294. El render automatizado no certifica fidelidad visual ni audio físico.

El primer intento Windows detectó un fallo de arranque heredado: el bucle de etiquetas de estrategia sobrescribía title y entregaba un string a install_shell. Se conservó la referencia del QLabel en brand_title; la ejecución siguiente aprobó. El empaquetado se omitió mientras continúa abierto el cumplimiento integral.

## Bloqueos y trabajo pendiente

- La descarga autorizada del video 01-20-50 falló por DNS. Los tres MP4 están identificados, pero su audio y revisión completa siguen pendientes. La matriz anterior solo cubre fotogramas. Se necesita la transcripción o acceso audiovisual operativo para cerrar requisitos verbales.
- PySide6 6.8.3 no pudo instalarse en el entorno local; Qt se comprobó en CI Windows. Las capturas no pudieron inspeccionarse aquí; comparación visual humana pendiente.
- Faltan pruebas físicas de micrófono, salida audible, idiomas, latencia y dispositivos. En el modo nativo Windows los IDs de audio seleccionados todavía no gobiernan System.Speech; ese punto sigue abierto.
- No se han ejecutado inferencia con GGUF real, MT5 demo físico, pruebas fuera de muestra nuevas, instalador, actualización, reparación, desinstalación y rollback de 0.5.8.
- La conversación natural completa, todos los controles históricos, la fidelidad visual y las integraciones externas continúan abiertos según la puerta de liberación. WhatsApp no está implementado; móvil está aplazado.
- No se modificaron señales ni parámetros para declarar un mayor acierto. Se exige evaluar neto, drawdown y muestra junto al porcentaje de aciertos; nueve ganancias de 0.10 y una pérdida de 4.78 siguen siendo una pérdida neta.

## Siguiente puerta

Validar fuente y renderizado en Windows, revisar audio de los videos, terminar la matriz requisito–código–prueba y cerrar P0. Solo entonces construir y comprobar una candidata integral. Conservar cada caso sin evidencia como pendiente.
