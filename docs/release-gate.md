# Puerta de liberación AKIRA 0.5.2 Cleanroom
Fecha de auditoría: 2026-12-06. Referencia: AKIRA_Especificacion_Tecnica_Integral(1).pdf (24 páginas), pp. 21–22, y AKIRA-plan-de-implementacion.pdf (20 páginas). La nueva versión se reconstruyó desde cero por instrucción posterior; móvil excluido. No ejecutar dinero real en certificación.
 
Estado de partida: 54aa1855 compiló e instaló; 5b5c1af pasó sintaxis, unitarios, UI source y empaquetado pero falló generación Qwen (run 47696976232). No hay aprobación de la revisión final. Todos los casos sin evidencia específica se mantienen abiertos; que exista código no equivale a PASS.

| Caso | Cobertura de código / brecha | Evidencia exigida |
|---|---|---|
| T01 | Perfiles y workers separados | 4 combinaciones UI/MT5 simulado |
| T02 | Workers separados, cola IA compartida y slots opcionales | Mercado cerrado y fallo IA concurrente |
| T03 | Perfiles persistentes | Reinicio y cambios independientes |
| T04 | Sizing con tope y diagnóstico; límites reales adicionales | $25/$38/$51.05, salida registrada |
| T05 | order_calc_profit, costes estimados y cuantización; USD únicamente | Contratos reales en demo y pruebas no USD (brecha) |
| T06 | Gateway y reserva serializada | Dos envíos simulados concurrentes, exposición |
| T07 | Ranking y registros; UI diagnóstico parcial | Cero candidatos y datos obsoletos |
| T08 | Revisiones y aplicación sin reinicio | Cambios durante análisis y tiempo de propagación |
| T09 | M15/M30/H1/H4 distintos; un marco por símbolo | Activación combinada de marcos pendiente |
| T10 | Historial broker y cooldown | Reinicio, mercado cerrado, vela efectiva |
| T11 | Esquema y recuperación; fallo Qwen confirmado | Nueva generación real, revisión y timeout |
| T12 | TTL y fuentes degradadas | Caída aislada; datos externos reales |
| T13 | Comandos chat limitados, confirmación | Rutas simuladas de ambigüedad y envío |
| T14 | Consultas y cancelación desde UI; comandos de voz incompletos | Chat y voz por misma API |
| T15 | Journal y conciliación | Aceptación, rechazo, timeout y reinicio simulados |
| T16 | Bandeja y lock de instancia | Restauración Windows |
| T17 | Cierre; advertencia completa de exposición pendiente de verificar | Cierre de procesos con exposición |
| T18 | Llamada por turnos; falta full-duplex | Audio físico, latencia, interrupción |
| T19 | Idioma manual ES/EN/ZH; auto detección y localización incompletas | Conversación multilingüe y UI |
| T20 | Nodos ligados a estados; RMS/FPS incompletos | Medir audio, latencia y animación |
| T21 | Journal, protección; recuperación no certificada | Desconexión, suspensión y reinicio |
| T22 | Informes, personalidad, chats; PIN/DPAPI, audio y startup incompletos | Privacidad, emergencia y estadísticas |
| T23 | Instalador anterior smoke aprobado; firma y rollback multislice pendientes | Paquete nuevo, actualización, migración y rollback |

## Otros requisitos previos sin cierre
- Noticias de texto completo y transcripciones autorizadas; calendario global; chat general con búsqueda web y citas.
- Control autorizado de aplicaciones de Windows y librerías; no ejecución libre de comandos externos.
- Lectura de PDF e imágenes; adjuntos textuales limitados.
- Diseño/controles antiguos: traducciones de toda UI, región/zona horaria, multimonitor, PIN/privacidad, FPS/audio y migración.
- Protección y exposición por símbolo con límites diarios individuales; concurrencia de marcos; no sustituir autorización por automatismo.
- Validación física CPU/GPU, VRAM y voz. Rentabilidad fuera de muestra y demo: sin métricas suficientes no emitir certificado de rendimiento.
- Release permanente firmado y actualizador compatible con EXE/BIN, recuperación y manifiesto de cada archivo.
 
## Criterio
No etiquetar estable ni presentar aprobación total hasta que el commit exacto supere todas las pruebas críticas aplicables, se entreguen evidencias reproducibles y se documenten excepciones. La comprobación automatizada nunca necesita una operación real. No confundir compilación, corrección funcional y evidencia de rentabilidad.

## Correcciones de esta auditoría
Se añade clasificación conservadora de rechazos definitivos sin ticket/deal, deduplicación persistente por propuesta y preservación del riesgo original para conciliaciones. Límites diarios y de exposición independientes de BTC/XAU, opt-in y subordinados al global; conservan máximo de una posición u orden por símbolo. Nuevos tests sintéticos T03/T15, pendientes de CI. No resuelven todas las brechas anteriores.

## Ampliación de requisitos capturados
Se añade protección SL monotónica de posiciones propias no afectadas por solicitudes inciertas; se omiten tickets/símbolos ambiguos y no se amplía TP ni se cierra parcialmente durante incertidumbre. Se agregan PDF de texto y subtítulos locales con extracción acotada, temas, FPS, PIN de apertura (no cifrado), redacción estructurada parcial, inicio Windows opt-in y apertura de tres aplicaciones permitidas. No se afirma lectura visual, control libre de apps ni protección integral de privacidad. Pendiente prueba física y CI del commit.

Se añade formato firmado files para instalador EXE/BIN con nombres, hashes, secuencia y verificación antes de iniciar; no concatenar archivos Inno. El canal firmado y rollback aún no están publicados. Búsqueda explícita `investiga:`/`busca en internet:` por Wikipedia y GDELT, devuelve extractos enciclopédicos y titulares con enlaces, no artículos completos. Comandos de voz reconocidos se despachan en GUI con las mismas confirmaciones; llamada sigue por turnos. Telemetría NVIDIA y RAM, no temperatura CPU. Contexto de adjuntos permite pasajes más largos. CI pendiente.

M15/M30/H1/H4 adicionales seleccionables por símbolo; snapshots independientes y dedup por marco, análisis secuencial por símbolo (no cuatro órdenes simultáneas), se conserva marco de origen de propuestas y protección. Riesgo runner porcentual y objetivo mínimo neto como filtro (no fuerza TP ni lote). Conciliación periódica de incertidumbre, manteniendo autorización y límites; requiere pruebas MT5 simuladas y físicas. No se implementó máximo configurable de varias posiciones, ni se garantiza que el objetivo sea alcanzado.

Audio: detección Azure AtStart por turno entre ES/EN/ZH, selección por ID de entrada/salida, listado Qt de dispositivos y prueba local de RMS durante 3 segundos (micrófono predeterminado; no grabación ni subida). No es full-duplex, no AEC, no RMS durante llamada. La selección de ID depende del driver y requiere comprobación en Windows real. Se conserva bloqueo de entradas tras conciliación hasta autorización explícita. Referencia https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-identification

Credenciales externas en vault DPAPI del usuario Windows con entrada explícita, cifrado local y respaldo cifrado; no guardar claves MT5 ni introducirlas en prompts. Filtros de informes por símbolo, redacción estructurada en exportación y registro de diagnósticos automáticos. No protege todo texto libre ni acredita comparación histórica de versiones. Referencia https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata

Modo simultáneo Azure experimental opt-in con auriculares, reconocimiento continuo independiente de síntesis, interrupción por habla parcial, invalidación de respuestas si llega otro turno y confirmación GUI de comandos de voz. No hay AEC ni cancelación avanzada de ruido, no streaming incremental del LLM ni latencia física acreditada; idioma fijo en simultáneo, AUTO en modo por turnos. Pruebas unitarias de cancelación, falta validar micrófono y SDK con credenciales reales.

Límites opt-in de posiciones potenciales (incluidas pendientes) y pendientes por símbolo; sólo layering en hedging, misma dirección, distintas temporalidades, propiedad comprobada, sin mezclar órdenes externas. Se mantiene riesgo agregado por símbolo dentro de riesgo monetario cuando max_positions>1; exposición usa peor entre pérdida desde entrada y patrimonio actual. Rachas por posición cerrada íntegra en 30 días, pausa anclada a cierre, no por parcial; historial incompleto bloquea si no permite determinar racha. Protección con mínimo de velas completas, pivotes confirmados opcionales, pendientes convertidas a runner opt-in, validación de propiedad de posición. Botón de emergencia pausa entradas, no cancela pendientes ni cierra posiciones. No se modificaron topes REAL. CI y pruebas físicas pendientes.

Compatibilidad monetaria: autorización ligada a moneda detectada, conversión a USD con bid/ask reciente de par Forex directo/inverso del propio MT5; pérdidas con extremo alto, ganancias y patrimonio con extremo bajo. Margen se conserva en moneda nativa, informes financieros nativos. USD permanece unidad de configuración. No se admiten monedas sin par verificable (p.ej. cuentas cent sin conversión), entrenamiento monetario y replay con costes siguen USD; si falta FX, nuevas entradas y cambios dinámicos de SL se bloquean, SL/TP ya colocados siguen en broker. Tasas son estimaciones actuales, no conversión histórica ni garantías. Prueba real pendiente.

Financiación opt-in basada en swap del contrato para modos sin swap, puntos, divisa base/margen/depósito; usa el mayor entre presupuesto manual y estimación conservadora, no anticipa créditos positivos. Modos no soportados bloquean la estimación automática, usuario puede elegir presupuesto manual. Referencia https://www.mql5.com/es/docs/constants/environment_state/marketinfoconstants. Diagnósticos legibles con importes, comprobación adicional de spread en ejecución. CI y MT5 real pendientes.

Cerebro: diagnósticos separados de cola/generación/HTTP/JSON, epoch de instancia invalida resultados anteriores, dos timeouts o desconexiones consecutivas activan recuperación cuando no hay solicitudes activas, máximo tres reinicios por 15 min y perfil reducido CPU/1 slot del mismo motor/modelo. 4GB NVIDIA: contexto 2048 y un slot en auto. Protección permite objetivo neto en R opcional, no fuerza TP; continuación alcista/bajista con impulso y volumen confirmado y objetivo en nivel HTF observado. Sin garantía de rendimiento, ni pruebas físicas de VRAM.

Distribución de presupuesto en layering: cada entrada como máximo riesgo del símbolo dividido por máximo de posiciones potenciales, además del remanente agregado y topes diarios/globales. Se añaden pruebas offline de gateway completo con bróker falso para pendientes compatibles, direcciones opuestas, temporalidad duplicada, netting, rechazo definitivo, resultado incierto e identidad real/moneda. Estas pruebas no son operaciones MT5 reales ni prueba de rentabilidad.

Emergencia: pausa atómica independiente del lock del bróker y token de cancelación del piloto por sesión, comprobación antes de iniciar y justo antes de enviar. Una solicitud ya en curso no puede deshacerse. Retirada masiva explícita sólo de pendientes propias verificadas, interrumpe ante incertidumbre, no cierra posiciones. Si reinicia con journal no conciliado y se autoriza la identidad, modo PROTECTION_ONLY permite proteger posiciones no afectadas, sin autorizar nuevas entradas. Pruebas de gateway falso ampliadas.

Las revisiones manuales capturan token de entrada: una pausa lo invalida permanentemente para esa solicitud aunque se reanude el sistema. Se prueba con gateway ficticio; no se puede retirar una solicitud ya enviada al broker. Cancelación masiva informa interrupción explícita.

Protección neta reforzada: se calcula el resultado de SL con order_calc_profit al precio adverso por deslizamiento, FX conservador, costes presupuestados, comisión/fee de entrada observados y swap; objetivo monetario o R se valida después de cuantizar. No acercar el stop a menos de 0.25 ATR y distancia mínima de bróker; nunca retroceder. Verifica ticket, volumen, geometría y cotización actual antes de modificar. Si falta dato, no modifica SL/TP existentes. Pruebas sintéticas compra/venta, distancia, monotonía y cálculo ausente. No garantiza el precio de ejecución real.

Autorización por sesión mediante token revocable independiente de pausa: revisión manual o automática en cola queda inválida tras nueva autorización, desautorización, cambio de cuenta o resultado desconocido. Nueva autorización explícita crea otro token; comprobación antes de reservar y enviar. Prueba de gateway ficticio: misma cuenta reautorizada invalida una revisión anterior. No interrumpe una llamada al bróker ya iniciada.

Preenvío reforzado: vuelve a consultar exposición, cotización, historial diario, conversión FX, patrimonio y margen tras order_check; recalcula riesgo/recompensa del volumen reservado, nunca aumenta el lote ni modifica SL/TP para pasar. Invalida si cambia composición de exposición o cierre perdedor, o si cotización cruza el pendiente. Se comprueba nuevamente cotización tras journal. La ventana entre lectura y envío al servidor externo no puede eliminarse; límites no garantizan el fill. Pruebas fake broker de cambio de exposición, precio y margen durante order_check.

Mutaciones SLTP, cancelación y parcial: respuesta DONE válida para SLTP/REMOVE sin ticket nuevo; rechazo definitivo registrado como resuelto, timeout o respuesta desconocida mantiene incertidumbre y revoca entradas. Prueba integrada offline de posición BTC confirmada protegida durante incertidumbre XAU, rechazo SL definitivo y SL desconocido. No es prueba de un bróker real.

Protección y conciliación con temporizador propio de 5 s y executor independiente del lector de mercado/IA/informes; pueden operar sin snapshot UI y consultan velas originales en MT5 si cache falta, caduca o pertenece a otra cuenta. Se mantiene un lock de llamadas MT5 único, por lo que una llamada al broker bloqueada puede demorar ambos trabajadores; SL/TP ya registrados siguen en el broker. Prueba offline sin snapshot incluida.

## Consolidación de asistentes, investigación y escritorio
Se incorpora inferencia local SSE para conversación (no revisión de órdenes), síntesis por frases durante generación con interrupción por voz, RMS de audio sintetizado y prueba local de micrófono, recuperación opt-in de chats anteriores, selección de GGUF visual y proyector externo, imágenes locales reducidas y muestras de video por FFmpeg externo (primer minuto, sin audio). Lectura de extractos de páginas oficiales HTTPS permitidas y enlaces, resúmenes RSS, timestamp de consulta conservador y búsqueda YouTube con operador OR correcto. No se atribuye lectura de videos sin subtítulos autorizados. Gráfico zoom por rueda y niveles de operaciones, ventana de gráfico independiente y selección de monitor, preferencias regionales y zona horaria visual, importación validada de perfiles Cleanroom sin permisos/credenciales, respaldo local y comparación descriptiva de periodos disjuntos equivalentes. Instalación de wheel local explícito en venv independiente. Privacidad de tickets en tablas sin alterar identidad interna. Sin AEC avanzado, sin reentrenamiento de pesos GGUF, sin traducción integral, sin rollback ejecutable firmado ni publicación estable. Requiere CI y pruebas físicas. Referencias: https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md ; https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-speech-synthesis ; https://developers.google.com/youtube/data/reference/rest/v3/captions/download ; https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html

Piloto continuo: compara todas las temporalidades habilitadas antes de solicitar revisión neuronal, orden global por puntuación heurística y ajuste estadístico opcional. Conserva los filtros, autorización y gateway; máximo tres revisiones por ciclo y seis intentos por marco/vela, dos intentos por error transitorio de IA, no repite geometría rechazada y vuelve a evaluar cotizaciones cada ciclo si aún no hay candidata. Registra ranking con entrada/SL/TP y temporalidad. Pruebas offline de prioridad, fallback, deduplicación y pausa durante revisión. No es predicción de rentabilidad ni análisis tick a tick.

Actividad observable: eventos emitidos durante análisis real por temporalidad, fuentes vigentes, ranking, revisión neuronal, validación gateway y respuesta del bróker; no simula pensamiento ni confunde candidatas con envíos. Estado de consultas externas actualizado por transición. Vista previa de ambos instrumentos con snapshot reciente, entradas/SL/TP y ranking heurístico sin gateway, revisión IA o autorización operativa. Pruebas de orden de eventos y modo solo lectura. La interfaz requiere CI y prueba física.

## 0.5.3 Studio
Rediseño de shell con navegación lateral para 13 apartados, Inicio con métricas de snapshot y actividad real, Mercado con controles de vista y gráfica de temporalidad independiente de estrategia. Todos los controles anteriores conservados, páginas desplazables, panel Apariencia con temas originales, colores, fuentes locales, brillo, FPS, fondo animado y presets persistentes. Cinco texturas SVG propias empaquetadas con PyInstaller. Cerebro molecular vectorial en tiempo real con malla, ojos/boca expresivos, respiración, interpolación, órbitas, mezcla acotada de gestos y reacción RMS disponible. Generación contextual procedural autónoma de cuatro variaciones por estado, biblioteca JSON validada/deduplicada y limitada a 96, reutilización y edición de preferencias; no ejecuta código generado ni llama al modelo financiero. No es generación arbitraria de animaciones por LLM, ni reproducción de GIF. Se conserva AppId y raíz de datos para migración Cleanroom. Tests puros y smoke de render de los 13 apartados en CI; no equivale a certificación de fidelidad píxel a píxel, GPU/voz física ni estabilidad de trading.

## 0.5.4 Studio usability and connectivity
Five user recordings sampled: old chat, tabs and compact dashboard versus raw JSON, small typography and native MT5 import error. Restored Rajdhani/OFL and original icon from previous blobs; 14 pages with separate Chat, IA y voz and BTC/oro settings, human-readable records, source table, explanatory cards, independent HTTPS status and MT5 executable selection. Fixed undefined slots in Gemma launch; Gemma bundled as required. Native voice preflight, explicit errors and test. Procedural samoyed portrait replaces brain silhouette; no GIF. In-app uninstaller, original icon and consent for known local data deletion. NumPy 2.2.6/MT5 5.0.6231 pinned and mandatory native import in source, packaged and installed self-check. Physical tests with broker and audio still required. Not pixel-exact certification. No automatic financial authorization.

## 0.5.5 Studio: video follow-up
Four new recordings sampled visually: MT5 REAL detected in 0.5.4, chat returns a local-model error, voice call error, previous 0.3 dashboard uses compact cards, and reference video shows conversational assistant and external device control. Changes: mandatory bundled model startup even with previous preload disabled, readiness based on actual owned server health rather than stored alias, preserved failed input, status in chat/footer, bounded startup window, bundled CPU executable fallback, explicit non-thinking chat template, real ordinary chat CPU smoke per bundled model. Compact horizontal controls, voice panel split, chart buttons for temporalities/indicators, header aligned, status footer, actual UI screenshots captured by CI. No claim of physical audio fix or exact pixel parity; external smart-home control is not implemented. No real trades sent.

## 0.5.6 video review
See docs/video-review-2026-12-08.md. Actual activity table/filter, alert strip, compact price sparklines, broker daily net UTC and period cards, audit table/detail, escaped chat messages, dynamic owned loopback port, packaged installed Gemma conversation check, native speech preflight and lock. Local agenda and opt-in Home Assistant light/media actions with DPAPI token and user-confirmation; no external WhatsApp integration. No physical device, mic or real-account execution verification. Screenshots from actual program not mockups.

## 0.5.7 video review follow-up
Local image/video/GIF application background with explicit file selection, bounded hashed copy, silent video, fit/opacity and density settings, procedural avatar unchanged. Separate semantic cards within each symbol settings page and human readable option labels, dashboard/account amount mask, explicit data cleanup. Tests for file name/size bounds and mask. Real physical audio, broker, codec and complete video parity not certified.
