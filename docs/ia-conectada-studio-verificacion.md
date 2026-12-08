# IA conectada y pantallas Studio

Control del 8 de diciembre de 2026, Guatemala. Código del paquete: `94039dd00816d82d6a40606d0e8236652ab1d10a`. Los commits de documentación posteriores no modifican sus bytes.

## Instalador

[Descargar la candidata y SHA256.txt](https://github.com/juanpablo-ordo/akira/actions/runs/48184297730/artifacts/16227868295). El ZIP de GitHub contiene `AKIRA-0.5.8-Setup.exe` y su comprobación SHA256. El instalador es un EXE único de 3,384,935,517 bytes, con Gemma y Whisper incluidos y sin BIN externos.

SHA256 del EXE: `a32adeae6570c83d4272bc7be4bb1d00e5791380c80ce879315e04f85631371b`.

## Conversación e Internet

El primer mensaje se conserva mientras carga el modelo y se envía al estar disponible. Editar el texto, cambiar de conversación o adjunto, o agotar su vigencia invalida la espera. El contexto se ajusta con la plantilla y el tokenizador del servidor real; conserva más turnos y prioriza la evidencia actual sin alterar el contrato JSON de revisión operativa.

Las preguntas naturales de actualidad sobre BTC, oro y macroeconomía consultan temas públicos fijos. No envían datos de cuenta ni el texto libre de la conversación a esos proveedores. GDELT, CoinDesk, Cointelegraph, Yahoo Finance y fuentes oficiales se usan según el tema. Los proveedores independientes se consultan en paralelo; se validan fecha y enlace, y se distinguen titulares de artículos leídos. Si no existen resultados verificables, la respuesta lo indica. El control de Internet se guarda como preferencia.

[Prueba de fuente con Gemma real](https://github.com/juanpablo-ordo/akira/actions/runs/48183281620): primer turno completado en 12.78 s desde arranque en el runner CPU; respuesta «Mi color es AZUL», siguiente respuesta «Tu color es AZUL» y tercera respuesta con titulares actuales y enlaces. El tiempo corresponde al runner de CI. Los proveedores alternativos resolvieron la consulta de BTC y oro cuando GDELT agotó el plazo y CoinDesk devolvió HTTP 429.

El mismo recorrido aprobó desde el programa instalado: primer turno en 10.7 s desde arranque y tres turnos en 33.7 s, incluido el acceso a titulares actuales. Son mediciones del runner CPU de Windows. [Registro instalado](https://github.com/juanpablo-ordo/akira/actions/runs/48184297730/artifacts/16228703307).

## Interfaz

La navegación agrupa 13 apartados y conserva 15 vistas internas. Operaciones concentra posiciones, pendientes, historial, estrategias y ejecución; Cuenta muestra conexión y cuenta vinculada. Ajustes y Sistema se organizan por categorías. IA y voz separa llamada de dispositivos y motor; Chat conserva sus controles y estados. Informes y Rendimiento usan el mismo informe confirmado por MT5, con histogramas y curva de neto realizado. No se presenta esa curva como patrimonio flotante ni se inventa una tasa de acierto.

Inicio usa cerebro e identidad horizontalmente, actividad con marcadores, acciones e iconos BTC/oro. Mercado incorpora una barra adaptable, leyenda de indicadores, volumen, fechas, precio, resumen y confluencias. Las preferencias incluyen los cinco temas del boceto, paleta, fondos, tipografía y cerebro procedural.

[Capturas Qt](https://github.com/juanpablo-ordo/akira/actions/runs/48184297730/artifacts/16228456857). Las capturas `fixture-*` contienen datos simulados claramente señalados y se producen únicamente en el self-check aislado; el arranque normal no genera esos precios ni operaciones.

## Validación

[Construcción y prueba instalada del mismo artefacto](https://github.com/juanpablo-ordo/akira/actions/runs/48184297730).

- 173 pruebas y sintaxis aprobadas.
- Renderizado Qt, importación nativa MT5/NumPy e interfaz empaquetada aprobados.
- Generación real CPU Qwen/Gemma y voz sintética aprobadas.
- Fuentes actuales BTC/oro aprobadas antes de empaquetar.
- Instalación limpia: 35.83 s; interfaz instalada: 3.28 s; Gemma instalada: 8.2 s.
- Conversación GUI instalada con memoria e Internet: 34.69 s de proceso; resultado `GUI_ASSISTANT_OK` y `CURRENT_HEADLINES`.
- Voz sintética instalada: 13.23 s, sin micrófono ni salida audible.
- Reinstalación con reutilización de modelos: 76.2 s. Reparación de Whisper dañado: 76.86 s. Resultado `INSTALLED_CANDIDATE_OK`.

## Aceptación abierta

Fidelidad visual integral frente a cada boceto; micrófono, salida audible y naturalidad de la llamada; rutas de imágenes y video con modelo visual/proyector; MT5 demo, evaluación fuera de muestra, privacidad integral, migración y rollback. No se certifican ausencia absoluta de errores, cumplimiento total de los videos ni rendimiento financiero.

Las revisiones visuales y de IA se ejecutaron desde fuente sin generar instaladores. El paquete actual se construyó después de esas comprobaciones. La instalación y reparación reutilizan ese mismo EXE; una incidencia de esa etapa no exige reconstruirlo si sus bytes no cambian.
