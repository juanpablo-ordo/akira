# Control de desarrollo del 8 de diciembre de 2026

Base exacta: `8f7ea87ed26625565e3dbdde36c7589d269da63a`, rama `akira-0.5.2-cleanroom`, versión de origen 0.5.7. Esta revisión 0.5.8 continúa en estado engineering preview. No se certifica cumplimiento integral ni se presenta como instalador final.

Este registro conserva evidencias en orden de desarrollo. El resultado vigente del paquete figura en la sección final «Candidata instalada verificada»; las limitaciones y resultados anteriores corresponden a sus respectivos commits.

## Cambios comprobables en código

- Avatar procedural de cerebro siguiendo el concepto adjunto, con Samoyedo seleccionable, geometría determinista, nodos conectados y preferencia persistente. No usa imágenes ni GIF para los gestos.
- Iconos vectoriales de navegación independientes de fuentes emoji; colores vinculados al tema. Métricas de Inicio se reorganizan según ancho sin reconstruir controles.
- La cola de inferencia comprueba cancelación y revisión del modelo antes de admitir una solicitud. Streaming rechaza eventos mal formados y finalización por longitud; texto recibido después de cancelar no se despacha a voz.
- P/L del día según la zona horaria elegida, incluyendo días de 25 horas. Intervalos exactos y rechazo de informe si cambia la cuenta durante la lectura. No cambia la zona horaria de límites de riesgo.
- Aprendizaje usa el terminal MT5 seleccionado, comprueba identidad tras leer datos y excluye deals con volumen cero, negativo o no finito y riesgo original booleano. Las métricas rechazan resultados no finitos.
- Componentes descargados de forma atómica, verificados por SHA256 y reutilizados desde caché por contenido. Fallos de descarga no sustituyen bytes existentes.
- CI diferencia validación de fuente y construcción del instalador. Push ejecuta pruebas e interfaz; empaquetado requiere workflow_dispatch con build_installer o un commit explícito [build-candidate]. Documentación sola no compila. Caché de pip y componentes; ejecuciones de push anteriores cancelables.

## Pruebas

La base pasó 125 casos unittest localmente. La revisión completa pasó 146 casos en 0.916 s y compileall de akira, app.py, tests y tools. Añade regresiones de cola y streaming, rig procedural, calendario y cambio de cuenta, integridad de aprendizaje, reflujo y caché. La suite usa adaptadores ficticios; no opera dinero real.

El commit 3b5119d570e6e66569305f1fb4c2355770619c18 pasó la validación Windows 48031202813: 146 tests, importación nativa de NumPy/MT5 y self-check Qt con las 15 páginas, ambos avatares e Inicio a 900, 1024 y 1440 px. Las capturas están en el artefacto AKIRA-0.5.8-UI-VALIDATION, ID 16155025294. El render automatizado no certifica fidelidad visual ni audio físico.

El primer intento Windows detectó un fallo de arranque heredado: el bucle de etiquetas de estrategia sobrescribía title y entregaba un string a install_shell. Se conservó la referencia del QLabel en brand_title; la ejecución siguiente aprobó. El empaquetado se omitió mientras continúa abierto el cumplimiento integral.

## Bloqueos y trabajo pendiente

- Se recuperaron los tres MP4 completos y se transcribieron localmente en español. Los requisitos verbales se consolidan en requisitos-audio-2026-12-08.md; los pasajes ambiguos requieren cotejo visual. Las transcripciones completas permanecen privadas.
- PySide6 6.8.3 no pudo instalarse en el entorno local; Qt se comprobó en CI Windows. Las capturas no pudieron inspeccionarse aquí; comparación visual humana pendiente.
- Faltan pruebas físicas de micrófono, salida audible, idiomas, latencia y dispositivos. Se añade captura y reproducción Qt por endpoint, con reconocimiento Whisper local incluido en la configuración nueva, para eliminar la dependencia del reconocedor Windows. El enrutamiento está implementado pero no certificado con hardware.
- Qwen y Gemma incluidos superaron generación real por CPU en Windows en el commit 3c90698918f1a31f26de5c7ccde19cfe3beae9c5, run 48066562539: dos slots de Qwen con respuesta ordinaria en 6.48 s y Gemma en 5.11 s. Son tiempos del servidor CI, no del PC del usuario. El ejecutable empaquetado pasó self-check. El instalador se detuvo por compilador Inno antiguo; no cuenta como instalación aprobada.
- Siguen pendientes MT5 demo físico, nuevas pruebas fuera de muestra, instalación de 0.5.8, actualización, reparación, desinstalación y rollback. El commit exacto de cada evidencia debe conservarse.
- La conversación natural completa, todos los controles históricos, la fidelidad visual y las integraciones externas continúan abiertos según la puerta de liberación. WhatsApp no está implementado; móvil está aplazado.
- No se modificaron señales ni parámetros para declarar un mayor acierto. Se exige evaluar neto, drawdown y muestra junto al porcentaje de aciertos; nueve ganancias de 0.10 y una pérdida de 4.78 siguen siendo una pérdida neta.

## Siguiente puerta

Terminar la matriz requisito-código-prueba, comprobar instalador único y componentes instalados, revisar comparación visual y cerrar audio y P0. Conservar cada caso sin evidencia como pendiente. La candidata de empaquetado sirve para comprobar distribución y no acredita aceptación integral.

## Segunda validación de Windows

El commit a688d34c201a98d948028e2f9995a4cb7903204b aprobó 150 pruebas, importación nativa NumPy/MT5 y renderizado de 15 páginas en el run 48065830424. Incorpora controles compactos del chat, modelo activo de solo lectura, detección nominal de dispositivos y acceso directo AKIRA. La selección Qt prueba el micrófono elegido, pero no corrige por sí sola el enrutamiento nativo de System.Speech.

La primera comprobación de versión usaba FileVersion del lanzador y rechazaba incorrectamente el compilador instalado. Se sustituye por compiler-probe.iss, una compilación sin salida que comprueba VER del motor con la función oficial EncodeVer. El servidor confirmó Inno reciente y el probe aprobó. Chocolatey 6.7.1 queda como alternativa si falta Inno. Se guarda la caché verificada antes de construir Inno para reutilizar modelos si falla un paso posterior. El instalador rechaza archivos BIN y exige el único AKIRA-0.5.8-Setup.exe. Su resultado permanece pendiente hasta finalizar la ejecución.

## Audio local y privacidad

Se añade Whisper small Q5_1 y runtime CPU b5907 con URL de revisión fija, SHA256, licencias y avisos. Captura mono PCM de 16 kHz acotada a 14 s, rechazo de silencio y clics breves, RMS y parada cooperativa. WAV, texto y diagnóstico temporales se eliminan al terminar el turno. El modelo se ejecuta en un proceso propio, con límite de 60 s y sin subir audio. Voz Windows puede generar WAV y reproducirlo por el altavoz seleccionado; Azure sigue siendo opt-in. La voz local de salida sigue dependiendo de las voces Windows instaladas: no se presenta como voz neuronal equivalente a ChatGPT.

La prueba local produjo una frase sintética mediante System.Speech y la transcribió correctamente con Whisper, sin micrófono ni salida audible. Hay 159 pruebas offline aprobadas; silencio, clics, fin de turno, cancelación y fallo de decoder tienen regresiones. Se exige repetir la prueba sintética desde el instalador. Captura física, audición, idiomas y latencia siguen abiertos.

El PIN también protege el revelado de importes de Inicio y Cuenta, y configurar uno activa su máscara. El self-check Qt incluye PIN incorrecto y correcto; pendiente de la siguiente CI. No cifra la base de datos ni cubre todos los textos o exportaciones. Se añaden iconos vectoriales de métricas, BTC y oro y disposición precio/gráfico junto a junto, con datos observados.

## Validación visual y distribución

El commit e47e9ea72eda2a82cb402611a3773edf814c8e40 aprobó Windows 48072258212: 159 pruebas, importación MT5/NumPy, 15 páginas Qt, protección del revelado de importes y rechazo del piloto de Inicio sin cuenta autorizada. Capturas reales revisadas de Inicio, Chat y Voz. Se corrigieron fondos blancos de QScrollArea y el icono antiguo; se aplica el símbolo vectorial AKIRA en aplicación, EXE y acceso directo. Inicio muestra control del mismo piloto autorizado y campana con avisos de sesión. No es certificación de equivalencia completa al boceto.

La candidata 1688480cc77766d5f254cd1ab9989e9cac56c74a completó Windows 48068309036: un EXE sin BIN, instalación, self-check del programa instalado y conversación Gemma instalada. Artefacto 16173360773, ZIP de 4,166,120,121 bytes. No contiene los últimos cambios de voz y diseño y no se presenta como su entrega final.

Para incluir reconocimiento sin exceder el límite de un EXE y evitar comprimir de nuevo varios GB en cada cambio, el instalador siguiente descarga los tres modelos mediante HTTPS y SHA256. Se informa antes de instalar: Internet y unos 4.4 GB de modelos en la primera instalación. Cada actualización o reparación reutiliza modelos cuyo hash coincide. El EXE contiene código, recursos y runtimes; no hay BIN externos que el usuario deba gestionar. La CI comprueba instalación limpia, conversación, síntesis/reconocimiento local, reparación sin volver a solicitar modelos válidos y sustitución de un modelo dañado. Resultado de esa candidata todavía pendiente.

La candidata 826cc7167910333e3cb32c10339f589f15ae44fc aprobó Windows 48073742548 completo: 159 pruebas, interfaz Qt, generación Qwen/Gemma, prueba sintética de reconocimiento, EXE y aplicación instalada, reutilización de los tres modelos y reparación de Whisper dañado. EXE de 88,063,209 bytes, SHA256 2b97f87351b824afa2bc468a03969d1e55e0c4698eabbe28371b5fa32f106ff4. El empaquetado Inno pasó de 823.5 s a unos 82 s. Artefacto 16175440269. Esta evidencia corresponde a ese commit y no valida automáticamente cambios posteriores.

## Detección de voces Windows

Se reprodujo una diferencia entre las APIs locales: System.Speech solo enumeraba una voz inglesa y ningún reconocedor; Windows SpeechSynthesis WinRT enumeró ocho voces, incluidas español de España y México. Se integra WinRT para inventario y síntesis a WAV, con System.Speech como alternativa cuando WinRT no ofrece voces. El selector distingue voz local y Azure, filtra por idioma y conserva la selección. La salida sigue por el dispositivo Qt elegido; no se presenta como voz neuronal de ChatGPT.

La síntesis local con Microsoft Sabina produjo PCM mono a 16 kHz y Whisper transcribió correctamente la frase española. No se abrió el micrófono ni se reprodujo sonido. Cancelar un decoder real terminó su proceso en 0.219 s y dejó cero archivos temporales del decoder. Falta audición física, captura, latencia de extremo a extremo y validación instalada de esta última revisión.

## Cierre de trazabilidad de la candidata

Código candidato: b09cc6ffd5b60d84bb83c0a3ae9478b4483007f4, ejecución Windows 48076492222. Son 160 pruebas automatizadas y el renderizado de las 15 páginas, incluidos PIN y autorización del piloto de Inicio. El resultado del paquete instalado se registra por separado al finalizar la ejecución; no trasladar automáticamente la evidencia del commit anterior.

La generación CPU real de esta ejecución respondió con Qwen en 2.50 y 2.33 s y Gemma en 2.73 s; ambos devolvieron conversación ordinaria en español y estado GENERATION_OK. La ruta sintética de voz local devolvió LOCAL_SPEECH_OK sin micrófono ni salida audible. Son mediciones del servidor CI, no del equipo del usuario ni de una estrategia financiera.

Se cotejaron 77 muestras visuales cada cinco segundos de los tres MP4 adjuntos y el audio completo transcrito. El Espacio contiene los enlaces a las tres transcripciones con autorización explícita. El audio transcrito, el muestreo visual, una prueba automática y la aceptación humana son evidencias diferentes.

| Área | Evidencia actual | Cierre pendiente |
| --- | --- | --- |
| IA instalada | Generación real Qwen/Gemma y diagnóstico; cola, JSON y cancelación con regresiones | Conversación extensa y recuperación bajo carga en el PC del usuario |
| Voz | Inventario WinRT español, WAV local y reconocimiento; cancelación real del decoder | Micrófono, salida audible, eco, latencia, naturalidad y conversación física |
| Diseño | Capturas reales revisadas de Inicio, Chat y Voz; fuente, iconos, fondos y cerebro corregidos | Calco completo de todos los módulos, densidad, efectos y animación |
| Trading y riesgo | Gateway y protección con bróker ficticio; marcos, exposición opuesta, límites, rechazos e incertidumbre | Cuenta demo física, contratos y costes del bróker, desconexión y recuperación |
| Estrategias y acierto | Cálculo, replay, calibración y evaluación disponibles; no se alteran para anunciar más ganancias | Muestra fuera de entrenamiento y demo con costes, drawdown y suficiencia estadística |
| Adjuntos | Texto acotado y controles compactos con X | Ruta visual/proyector, herramientas de video y análisis integral de adjuntos |
| Distribución | Instalador único y reparación de modelos verificados en candidata anterior | Registrar evidencia exacta de esta candidata; firma, migración y rollback integral |

No se habilitó el piloto ni se ejecutaron operaciones reales para validar esta revisión. Las brechas de la tabla impiden etiquetarla como versión definitiva sin fallos o equivalente en todo al boceto. El PR permanece borrador. Documentar estos resultados no debe lanzar otra compilación.

## Instalación aislada y diagnóstico acotado

La ejecución 48076492222 aprobó fuente, generación, reconocimiento sintético, binario e Inno, pero se canceló tras más de veinte minutos en la etapa instalada sin resultado ni registros de cada subetapa. Al finalizar quedaban procesos del instalador. No se atribuye la causa a red ni a la aplicación sin evidencia adicional; no cuenta como instalación aprobada. Su EXE de 88,051,480 bytes no llegó a publicarse porque el workflow anterior solo subía el artefacto después de todas las comprobaciones.

La revisión f31f35f0da6b11cb9b0d0d28e97b3f83f0996183 separa los jobs candidate e installation. Conserva EXE y SHA256 antes de instalar, valida el digest al recuperarlo y permite repetir solo installation. Cada arranque tiene nombre, tiempo, salida, error y límite; el instalador conserva log y los diagnósticos se suben incluso al fallar. Se comprueba sintaxis PowerShell localmente. Este cambio de infraestructura requiere su propia validación; no modifica las estrategias ni se presenta como solución de una causa aún desconocida.

## Candidata instalada verificada

El commit f31f35f0da6b11cb9b0d0d28e97b3f83f0996183 aprobó los dos jobs de Windows 48081315564. Son 160 pruebas, 15 páginas Qt, dependencias nativas, generación real Qwen/Gemma, voz sintética, binario e instalador único. El job independiente recuperó y verificó el mismo EXE y aprobó instalación limpia (97.96 s), interfaz instalada (3.62 s), conversación Gemma instalada (9.53 s), voz sintética instalada (14.85 s), reutilización de los tres modelos (135.76 s) y reparación de Whisper deliberadamente dañado (137.67 s). Los tiempos corresponden al servidor CI. El log confirma la creación de Desktop/AKIRA.lnk. No se usaron micrófono, salida audible ni operaciones reales.

- EXE: AKIRA-0.5.8-Setup.exe, 88,056,242 bytes.
- SHA256 del EXE: af98ff9d09d4ee8ff013ef52762a9f2314e1f23af3f9df6945667dc57cfc9116.
- Instalador y SHA256.txt: https://github.com/juanpablo-ordo/akira/actions/runs/48081315564/artifacts/16177722306.
- Registros de instalación: https://github.com/juanpablo-ordo/akira/actions/runs/48081315564/artifacts/16178351868.
- Primera instalación: Internet para unos 4.4 GB de modelos; actualizaciones y reparaciones reutilizan modelos con hash válido.

La aprobación instalada resuelve la incertidumbre de distribución de esta candidata y valida la separación de jobs. No determina la causa del atasco de la ejecución cancelada. Permanecen abiertas la fidelidad integral al boceto, audio físico y naturalidad, rutas audiovisuales de adjuntos, MT5 demo, evaluación fuera de muestra, privacidad integral, migración, rollback y canal estable firmado. No se marca cumplimiento total ni se etiqueta estable.
