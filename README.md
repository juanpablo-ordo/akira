# AKIRA 0.5.8 en desarrollo

Aplicación Windows de análisis y ejecución BTCUSDm y XAUUSDm con interfaz Studio. Esta revisión continúa como **engineering preview**, con requisitos y pruebas pendientes en [control de desarrollo](docs/control-desarrollo-2026-12-08.md) y [puerta de liberación](docs/release-gate.md).

La conexión a MT5 distingue demo y real. Las solicitudes monetarias requieren autorización local y atraviesan validaciones de cuenta, riesgo, propuesta y bróker. La aplicación puede enviar y gestionar operaciones cuando se autoriza; conectarse o iniciar una prueba de interfaz no concede esa autorización.

Incluye perfiles por símbolo, estrategias y runners por temporalidad, supervisión de protección, investigación, chat local, voz, informes y personalización procedural. La presencia de una función en código no acredita su validación física ni el cumplimiento integral de las grabaciones.

## Ejecutar desde fuente

Usar Python 3.12 en Windows y un entorno virtual propio. Instalar `requirements.txt` y ejecutar `python app.py`. Para conversación se necesita un servidor y GGUF compatible configurados en IA y voz, o los componentes incluidos en un instalador construido mediante el workflow.

El instalador prepara Whisper small para reconocimiento local y usa los dispositivos Qt seleccionados; desde fuente, sin componentes, conserva reconocimiento Windows como alternativa. La voz local detecta las voces WinRT de Windows, incluidas las que no enumera System.Speech, y usa la seleccionada por idioma. Azure neuronal es opcional y requiere configuración explícita. Audio físico, naturalidad e interrupciones siguen pendientes de aceptación.

## Pruebas

`python -m unittest discover -s tests -v` ejecuta regresiones offline, incluyendo adaptadores ficticios de bróker. `python -m compileall -q akira app.py tests tools` comprueba sintaxis.

Con dependencias y fuentes instaladas, `python app.py --self-check --capture-ui ui-validation` comprueba construcción de las páginas y captura la interfaz. No comprueba micrófono, calidad audible, operaciones reales ni rentabilidad.

## Construcción y actualización

Push valida fuente e interfaz. Para construir una candidata Windows se ejecuta manualmente `AKIRA clean-room candidate Windows` con `build_installer=true` o se incluye `[build-candidate]` en el commit; conserva la misma revisión para los controles de fuente, EXE e instalación. Los componentes se reutilizan mediante caché y se verifican por SHA256 antes de incluirse.

La configuración nueva exige un único `AKIRA-0.5.8-Setup.exe`, sin archivos BIN externos. El instalador descarga automáticamente Gemma, Qwen y Whisper, comprueba sus SHA256 y reutiliza los modelos válidos al actualizar o reparar. La primera instalación necesita Internet y unos 4.4 GB de modelos. Se comprueban arranque, conversación y reconocimiento desde el directorio instalado, reutilización y reparación de un modelo dañado. Consultar la ejecución y el commit exactos: tener estas pruebas configuradas no acredita que hayan aprobado. Publicación estable firmada y rollback integral siguen abiertos.

## Resultados

Los bocetos contienen datos simulados. Los indicadores históricos, porcentajes de acierto y pruebas offline no certifican ganancias. Los cambios de estrategias requieren evaluación fuera de muestra y demo con costes y drawdown documentados antes de su promoción.
