# Matriz de revisión de referencias del 8 de diciembre
La tabla inicial conserva la revisión histórica de fotogramas de cuatro grabaciones. En la revisión actual se recuperaron los tres MP4 adjuntos completos y se transcribió su audio localmente en español; véase requisitos-audio-2026-12-08.md. La transcripción automática puede contener errores y no certifica por sí sola la implementación.
| Grabación | Evidencia visible | Cambio o límite |
|---|---|---|
| 01-20-50 16–32 s | Dashboard 0.5.4 y cuenta REAL detectada, avatar pequeño, gráficos densos | Tarjetas de cotización compactas, actividad con filtros y columnas, alertas, P/L real UTC; conservar la autorización de cuenta |
| 01-20-50 40–112 s | Informes con filas de ancho completo; chat no responde; archivo adjunto y acciones de conversación | Controles agrupados en 0.5.5, mensajes enriquecidos con contenido escapado, puerto privado dinámico para evitar conflicto, comprobación Gemma en ejecutable instalado |
| 01-20-50 120–152 s | Llamada falla, controles de voz y modelo largos, registros mezclan errores históricos | 0.5.5 divide voz/modelo, 0.5.6 preflight de reconocedor y acceso serializado; registros con filtro, detalle y fecha |
| 01-20-50 152–192 s | Desinstalación y explorador | Mantener desinstalador, eliminar agenda con consentimiento; archivos del usuario fuera de instalación no se borran |
| 01-25-41 0–40 s | Studio antiguo: actividad categorizada, estado de sistema, acciones, alertas, cobertura | Recuperación de filtros, tarjetas, alertas, cotizaciones compactas |
| 01-25-41 48–56 s | Análisis y operación, indicadores, tabla de pendientes y posiciones | Mantener gráficos/indicadores, candidatas y controles; no confundir hipótesis con órdenes |
| 01-25-41 64–80 s | Chat, ajustes de voz, país/idiomas, editor de colores | Chat y voz separados, perfiles y editor; no se reproduce aún cada control histórico |
| 01-27-37 48–64 s | Dos imágenes conceptuales aprobadas | Referencia de jerarquía, colores, secciones, no cifras simuladas ni promesa de equivalencia exacta |
| 09-15-25(3) 0–88 s | Asistentes expresivos, luces RGB, reproducción de música, dispositivos externos | Integración explícita Home Assistant con entidades limitadas y confirmación; hardware físico no verificado |
| 09-15-25(3) 96–172 s | Mensajes externos, memoria, agenda, conversación | Agenda local persistente y recuperación de chats; no se integra WhatsApp ni se garantiza conversación audiovisual de igual calidad |
| Estado | Voz neural y full-duplex físicos, mensajes externos, compatibilidad de dispositivos, fidelidad visual completa | Pendientes de verificación o de implementación. No se ejecutan acciones monetarias ni se inventan datos. |

Referencia de API: https://developers.home-assistant.io/docs/api/rest/ y https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md.

### Cotejo actual de las tres grabaciones adjuntas

Se inspeccionaron secuencialmente 77 muestras a intervalos de cinco segundos, en ocho hojas de contacto. Duraciones observadas: 01-20-50, 193.9 s; 01-25-41, 90.0 s; 01-27-37, 99.3 s. Es un muestreo visual con cobertura temporal, no una revisión de todos los fotogramas ni una prueba de animación fluida.

La primera grabación muestra la versión anterior y sus problemas de instalación, Inicio, Apariencia, Informes, Chat, Voz, Registros y Privacidad. La segunda conserva la organización antigua solicitada: actividad, estado, alertas, privacidad, operativa, indicadores y ajustes. La tercera vuelve a mostrar el boceto Inicio/Mercado; su petición de equivalencia exacta continúa abierta. Las capturas reales de la candidata de Inicio, Chat y Voz permiten comprobar cambios concretos, sin acreditar equivalencia de todos los módulos. Las hojas de contacto y las transcripciones completas no se incorporan al repositorio público.

### Revisión adicional 0.5.7
Fotogramas revisados de las cuatro grabaciones, 16 muestras por archivo y ampliación de 01-25-41 a 8 y 81 s. Se observan tarjetas de privacidad en Inicio, navegación con estados, y editor con elegir imagen/video/GIF y encuadre. Se incorporan fondos locales explícitos con copia acotada, Qt image/GIF/video sin audio, pausa al ocultar, opacidad y encuadre; el avatar sigue siendo procedural. Ajustes BTC/oro divididos por estrategia, capital, protección, costes y pausas; nombres de estrategia y lote traducidos sin alterar valores internos. Ocultar importes en Inicio y Cuenta es una opción de pantalla, no garantía de ocultación en informes u otras áreas. Pruebas físicas de formatos/codec y audio pendientes. No se ha transcrito el audio ni se considera completada la equivalencia visual o de integración externa.

