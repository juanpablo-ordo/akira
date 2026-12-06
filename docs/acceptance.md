# AKIRA 0.5.2 reconstrucción limpia — trazabilidad
Fuente: AKIRA_Especificacion_Tecnica_Integral.pdf (30/11/2026), 23 casos T01–T23 y capturas de Gustavo. No hay acreditación de producto completo.
| Casos | Estado |
|---|---|
| T01–T08 perfiles, riesgo, aislamiento, configuración | Núcleo de simulación, persistencia de perfiles y UI; falta reserva persistente y actor operativo |
| T09–T10 runners y cooldown | Hipótesis momentum inicial, marcos configurables, replay básico; falta estrategias propias, calibración y persistencia de cooldown |
| T11–T12 IA y fuentes | Contrato de revisión inicial, adaptador local conversacional y fuentes públicas; falta supervisión/reinicio del modelo y conexión al motor |
| T13–T15 chat/llamada/MT5 | Lectura MT5 de cuenta, posiciones y pendientes; pausa explícita; no existe envío ni modificación de órdenes |
| T16–T17 bandeja/cierre | UI y opción de ocultar; falta prueba física e instancia única |
| T18–T20 voz/idiomas/ondas | SAPI y dictado por idioma instalado, sin voz neuronal, streaming, detección automática ni animación |
| T21–T22 continuidad, informes y emergencia | Configuración atómica, eventos, exportación PDF/XLSX, pausa; falta reconciliación tras reinicio |
| T23 instalador/actualización | CI Windows candidato; verificador Ed25519 y huella sin descarga/instalación ni vínculo con canal anterior |
| Tester: R:R y campos 100 | Validación de núcleo; sin ejecución real |
| Tester: breakeven y trailing | Función pura y pruebas; sin gestión de órdenes reales |
| Tester: caché | Revisión y descarte de resultados del mercado al cambiar perfil; falta pruebas de carreras operativas |
| Tester: IA bloqueada, órdenes huérfanas, GTX1650 | Pendiente modelo incluido, supervisor, broker y hardware |
| Indicadores y mapas | Velas MT5, EMA 21/50, tabla de indicadores y profundidad Bybit; stream liquidaciones observado desde conexión; falta overlay de todas las series, mapa histórico y estimación modelada |
| Rentabilidad | Replay causal simplificado en unidades de precio, no USD; falta backtest real con fills, costes, walk-forward y comparación |
No publicar estable ni activar dinero real. Móvil excluido. No copiar módulos o recursos antiguos. Las credenciales de firma y el origen del canal requieren integración independiente y pruebas.

## Iteración adicional
Gateway demo USD con autorización explícita, revisión IA ligada a propuesta, cálculo broker, check y envío único; rechaza cuenta real, exposición existente y estados inciertos. No es ejecución autónoma ni gestión de posiciones reales. Supervisor de llama.cpp propio mediante selección de ejecutable y GGUF; watchdog de salud, no incluye modelo ni prueba de GPU. Nuevas hipótesis de limit/stop por estructura sin validación de rentabilidad. Pendientes: automatización completa, conciliación persistente, trailing real, voz neuronal incluida, mapas completos, publicación estable y pruebas físicas de demo.

## Piloto y protección demo
Piloto opt-in por vela cerrada, sin aprobación inventada, salida de revisión vencida y una exposición global. Gestión de SL propia con procedencia de cuenta/orden, preserva TP y evita retrocesos. Mapa de eventos observados Bybit por tiempo y precio, no liquidaciones futuras. Estudio temporal básico de R:R, sin habilitación automática de parámetros. Pruebas físicas de MT5/voz/GPU a cargo del usuario; no hay acreditación de dinero real. Restan instalación de modelos, voz neuronal y canal firmado; el piloto no sustituye gestión y conciliación completas.

## Componentes incluidos en CI
Qwen2.5-1.5B-Instruct Q4_K_M y llama.cpp b10896 CPU/Vulkan con hashes de proveedor. El instalador candidato los incorpora si el paso de descarga pasa. Selector de capas GPU manual. Voz neuronal Azure opcional con clave de entorno, selección ES/EN/ZH, no streaming ni reconocimiento neuronal; no se incluye credencial. No se ha acreditado equivalencia de calidad a video. Canal estable y real siguen deshabilitados.

Consulta del canal firmado estable con el mismo formato de manifiesto y la variable pública AKIRA_RELEASE_TRUST_JSON si está configurada; no publicación, descarga ni reemplazo automático. Se conserva identidad de instalación separada. 

## Continuidad y canal
Riesgo de exposición MT5 agregado con bloqueo por símbolo, retiro de pendientes propias vencidas, llamada continua por turnos con consentimiento de micrófono, descarga del manifiesto firmado y verificación SHA256 por parte y total. No ejecutar instalador legacy desde Cleanroom. Datos de contexto de llamada tomados al iniciar; voz no full-duplex. Sigue restringido a demo y sin validación de rentabilidad.

Gráfico de precio con EMA, SMA, Bollinger, VWAP, soporte/resistencia y panel seleccionable RSI, MACD, ATR, ADX, volumen; series causales. Límite global configurable e invalidación de propuestas por revisión. No certifica calidad de estrategia.

## Calidad y simulación avanzada
Ranking heurístico multitemporalidad con H1/H4 reales de MT5, coste spread, régimen, impulso, barrido, rechazo de cotización vencida y conflicto de tendencia. No es una probabilidad de éxito. Replay OHLC de pendientes y runners, stop prioritario en ambigüedad, estrés de spread y deslizamiento; no replica exactamente el ranking operativo ni acredita rentabilidad. Cuenta demo únicamente.

Protección de pérdida diaria UTC basada en deals MT5 (comisión, swap, fee incluidos en deals BUY/SELL; no cargos separados), límite diario persistido, saldo de riesgo restante y espera M15 tras cierre perdedor por símbolo. No garantiza pérdida máxima; sigue operando únicamente en demo.

## Investigación conectada al motor (05/12)
Fuentes oficiales Fed/BLS, GDELT por instrumento, OKX open interest/funding/premium/depth exclusivamente BTC, FRED real yield/dólar, CoinGlass model1 y YouTube metadatos opcionales con credenciales. Pool separado, TTL, datos vencidos excluidos de evidencia, estado de fallo, no sustituir por cero. Revisión de IA incluye evidencia externa; pausa de entradas tras comunicado macro oficial reciente reconocido por reglas. No equivale a cobertura de toda Internet, transcripción de videos, calendario económico futuro completo ni señal direccional validada. Cerebro vectorial nuevo ligado a estados de llamada, sin reutilizar avatar. Las API con clave deben configurarse; ejecución demo y sin garantía de rendimiento.

Registro determinista de comandos escritos: estado, pausa, habilitar/deshabilitar instrumento, actualizar fuentes, preparar orden demo con confirmación. No ejecuta instrucciones externas ni texto generado. Pool MT5 separado del chat/llamada y de investigación; revisión JSON con vinculación local de ID y vencimiento, sin aprobación falsa. Contexto de voz se actualiza por turno; comandos de voz operativos aún no integrados.

Calendario BLS ICS oficial con zona horaria explícita y ventanas ±15 min para eventos seleccionados; noticias macro y profundidad Bybit. Ciclos de revisión por símbolo y máximo 2 intentos por vela/revisión ante fallo IA; protección separada. Ajustes/voz con scroll, colores del cerebro configurables y persistidos. No certifica calendario mundial ni operación de cuenta real.

Conciliación persistente de intenciones de envío y modificaciones, por cuenta y evidencia de órdenes/deals del broker. No rearmar si resultado incierto no es demostrable; no reenviar al reiniciar. Protección usa perfil original de entrada y recupera velas de su marco cuando cambia configuración; cancela pendientes propias caducadas o invalidadas por perfil. Cuenta real permanece deshabilitada.

Reconocimiento neuronal opcional mediante Azure Speech SDK, transcripción parcial, voz configurable y cancelación explícita. Alternativa Windows sin clave. Consentimiento de micrófono y envío externo; no escucha full-duplex ni clonación de voces. Conversación local persistente con reset e invalidación de respuestas atrasadas. La API requiere credenciales y prueba física. Referencia técnica https://learn.microsoft.com/azure/ai-services/speech-service/how-to-recognize-speech?pivots=programming-language-python

Instancia única por usuario; preparación de actualización únicamente con manifiesto firmado posterior y product=AKIRA.CleanRoom.Preview, doble verificación SHA256 y certificado Authenticode, respaldo SQLite/config/chat, bloqueo si MT5 tiene exposición o autorización operativa. Arranque del instalador con confirmación; no publicación ni prueba de rollback binario, no hay manifiesto Cleanroom estable confirmado en esta iteración.

## Cuenta MT5 dual
Se reemplaza la restricción anterior: DEMO/REAL USD detectadas desde trade_mode, identidad login/server/mode, confirmación explícita por cuenta y piloto, rechazo al cambiar cuenta, protección de capital real adicional 1% por entrada, 2% exposición, 3% pérdida diaria + exposición, margen proyectado 300%; prevalece límite monetario menor. Son topes estimados no garantía de pérdida máxima. No ejecuta dinero real durante desarrollo, requiere autorización local. Journal conserva códigos internos anteriores para continuidad. Otras divisas no habilitadas.

## Paridad esencial con 0.5.1 (primera recuperación)
Recreación de Inicio, métricas y acciones rápidas, Cuenta MT5 con tablas confirmadas, perfil por activo con estrategia adaptativa/pendientes/runner y lotaje fijo/automático/tope, porcentaje de patrimonio adicional, diagnóstico y reparación del modelo, selector CPU/contexto/GPU y detección NVIDIA. Qwen 1.5B sigue incluido; selección GGUF externa permite otro modelo. No se ha acreditado paridad completa con Gemma 4 E2B ni con todo el catálogo de controles antiguo.

Diagnóstico neuronal con generación real y latencia; contexto JSON reducido sin cortar texto JSON a mitad; respuesta truncada no autoriza operación. Gemma 4 E2B opcional se descarga desde referencia de proveedor fijada en 0.5.1 y se verifica tamaño/SHA256; no se empaqueta ni se verifica disponibilidad real de descarga en CI. Terminal de registros nuevo. No se acredita superioridad del modelo o paridad total.

Hipótesis específicas por horizonte M15/M30/H1/H4, filtro de modo de orden en ranking y núcleo, catálogo, detalle de candidata y revisión sin envío, registro de ideas y retiro explícito de pendientes propias seleccionadas con identidad y conciliación. No constituye validación de rentabilidad.

Biblioteca local de chats con archivo, papelera, restauración, borrado explícito y memoria manual. Personalidades conversacionales, lectura limitada de TXT/CSV/JSON/DOCX sin ejecución. Inferencia serializada con espera acotada, métricas y bloqueo de redirects. La llamada se detiene al ocultar la ventana; no micrófono en bandeja. No acredita análisis completo de documentos extensos.

Informes MT5 por 1/7/30/90 días, flujos de deals con comisión/swap/fee, separados de otros movimientos, exportación Excel detallada y PDF resumen. Drawdown de flujos realizados, no flotante ni win rate por posición. Watchdog adicional ante tres fallos HTTP de generación largos aunque health responda. No acredita rentabilidad futura.

Laboratorio rolling walk-forward de hasta 1500 velas MT5, selección sobre bloques previos, ventanas de evaluación no solapadas, estrés 1.5x y umbral de muestra explícito; no modifica parámetros de cuenta. Precarga del modelo incluida al iniciar como opción persistente. Los costes de replay son aproximaciones, no beneficios demostrados.

Experiencia atribuida a posiciones cerradas mediante órdenes confirmadas, volumen reconciliado, costos de deals y riesgo original, separada por cuenta/modo, activo, marco y estrategia. Excluye posiciones abiertas, mixtas y sin riesgo verificable. División cronológica 70/30 y muestra mínima 30/15; estadísticas descriptivas, no entrenamiento neuronal ni despliegue automático. Corrección de deslizamiento points en laboratorio.

Runners: cierre parcial opt-in con lote mínimo y remanente válido, únicamente tras protección de beneficio estimado, posición propia sin mezclas y confirmación de vela. Intento único persistido, conciliación por deal/comment; si incierto no reenviar. Extensión única de TP opt-in, 0–1.5 ATR, tendencia confirmada y SL ya protegido. Ambos desactivados por defecto para evitar cambios no autorizados de gestión. No acreditación MT5 real de estos caminos ni rendimiento.

Gemma 4 E2B incluido en el workflow junto con Qwen mediante archivo fijado y verificación SHA256; respaldo de fuente por mirror con mismo hash, licencia Apache 2.0 y atribución. Instalador por segmentos BIN y hash individual. Selección AUTO de modelo basada en RAM/hardware, no comparación empírica de calidad; opción manual y precarga. Falta verificar nueva compilación, generación Gemma en hardware real y canal de actualización para paquete multislice.

Experiencia MT5 se actualiza automáticamente cada 30 minutos por cuenta, caduca tras una hora y entra como evidencia descriptiva en revisiones. Filtro negativo opcional (desactivado por defecto) únicamente con muestras 30/15 y ambos intervalos negativos; no aumenta riesgo ni reentrena pesos. Cola única de inferencia con prioridad de revisión, aging de chat, tiempo acotado, máximo seis esperas. Rechazo explícito de IA no se reintenta como fallo; se evalúa la siguiente candidata. Validación de referencias visibles y evidencia técnica. No es inferencia simultánea ni prueba de mejora.

Motor adaptativo: features causales registradas al enviar, modelo logístico regularizado por activo/marco con entrenamiento/calibración/test cronológicos y purga de posiciones solapadas. Mínimo 180 observaciones con features, clases suficientes, Brier mejor que baseline y ECE <= .15; sin muestra, sin probabilidad. Ordenamiento opcional acotado, sin cambiar Entry/SL/TP; guardia de volatilidad reduce techo monetario, jamás aumenta. Ambos opt-in; no reentrena LLM ni prueba ventaja futura.

Replay histórico de cotizaciones bid/ask MT5 (1/3/7 días, hasta 1.5M ticks), entradas/SL/TP causales y gaps, comisión y financiación estimadas, sin inventar fills. Correlaciones de retornos diarios comunes BTC/XAU/dólar/SP500 y cambios yield real FRED, sin forward-fill; uso de investigación, no predicción causal. La simulación no replica profundidad, margen, IA, trailing ni rollover histórico exacto.

Cerebro: opción 1/2 slots llama.cpp, contexto total multiplicado por slots, cola acotada y autenticación aleatoria del proceso propio; alias verificado con /v1/models, rechazo de puerto ocupado. Benchmark aislado Gemma/Qwen con seis casos sintéticos, latencia y formato JSON, sin operar ni ajustar riesgo. No demuestra superioridad financiera; modo paralelo requiere validación de memoria y throughput en PC real.

Cálculo neto de riesgo y recompensa con order_calc_profit sobre entrada y salida adversas, comisión y financiación presupuestada por instrumento/días; exposición añade costes y slip de stops pendientes. Valores manuales, no tarifa automática del broker ni garantía de pérdidas máximas; financiación real se contabiliza después en deals. Entrenamiento estadístico se separa del lock MT5. Costes guardados e invalidación de propuestas por revisión.

Integración: corrige colisión de nombre train, contexto de revisión compacto que conserva señales técnicas, calibración, experiencia y fuentes prioritarias; correlaciones actualizadas cada hora e incorporadas como evidencia contextual por símbolo, no señal. Ranking combina calibración y cotas descriptivas acotadas. CI añade generación CPU real Qwen con dos solicitudes y Gemma con una, JSON válido como requisito antes de empaquetar. Resultado aún no confirmado.

Fallo confirmado run 47696976232: generación Qwen retornó contenido no interpretable por json.loads; bloqueo antes de instalador. Se añade schema explícito en inferencia, una sola solicitud de usuario con contexto y pregunta, parser estricto de objeto JSON (fence único permitido, claves duplicadas y NaN rechazados), diagnóstico de generación y repetición de smoke real. La corrección requiere nueva evidencia de CI, no se declara aprobada.
